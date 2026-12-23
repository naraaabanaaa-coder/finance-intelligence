"""Endpoint transaksi keuangan.

Ini jalur paling dasar aplikasi: mencatat transaksi lewat formulir manual.
Jalur ini harus tetap bekerja walau semua fitur AI mati.

Urutan status transaksi:

    draft -> confirmed -> saved

Hanya ``saved`` yang dihitung di dashboard, analisis, dan prediksi. Karena itu
``POST /transactions`` tanpa ``confirm: true`` hanya menghasilkan ``draft``.
"""

from __future__ import annotations

import dataclasses
import json
from datetime import UTC, date, datetime
from typing import Annotated, NoReturn
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import (
    APIRouter,
    File,
    Header,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from starlette.concurrency import run_in_threadpool

from app.ai.base import AIClient
from app.api.deps import AIClientDep, CurrentUser, SessionDep
from app.core.config import Settings, get_settings
from app.models import Clarification, Transaction
from app.schemas.clarification import (
    CLARIFICATION_FIELD_LABELS_ID,
    DRAFT_STATUS_LABELS_ID,
    ClarificationAnswerRequest,
    ClarificationAnswerResponse,
    ClarificationListResponse,
    ClarificationOptionSchema,
    ClarificationResponse,
    DraftCleanupResponse,
    TransactionFromTextRequest,
    TransactionFromTextResponse,
)
from app.schemas.duplicate import DuplicateMatchSchema, DuplicateWarningSchema
from app.schemas.transaction import (
    PARSE_STATUS_LABELS_ID,
    TRANSACTION_STATUS_LABELS_ID,
    TRANSACTION_TYPE_LABELS_ID,
    ClarificationQuestionSchema,
    ParsedCandidateSchema,
    ParsedCategorySchema,
    TransactionConfirm,
    TransactionCreate,
    TransactionListResponse,
    TransactionParseRequest,
    TransactionParseResponse,
    TransactionRef,
    TransactionResponse,
    TransactionUpdate,
)
from app.schemas.transcription import TranscriptionResponse
from app.services import (
    clarification_service,
    duplicate_service,
    extraction_service,
    stt_service,
    transaction_service,
)
from app.services.clarification_service import ClarificationError
from app.services.extraction_service import ExtractionError
from app.services.transaction_service import TransactionError
from app.stt import buat_stt
from app.stt.base import SpeechToText, STTError
from app.stt.gemini_stt import GeminiSTT

router = APIRouter(prefix="/transactions", tags=["transaksi"])


def _raise_http(exc: TransactionError) -> NoReturn:
    """Ubah TransactionError menjadi jawaban HTTP dengan pesan bahasa Indonesia."""
    raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


def _ip_pemohon(request: Request) -> str | None:
    """Alamat IP pemohon, untuk catatan audit."""
    if request.client is None:
        return None
    return request.client.host


def _ai_tersedia(ai_client: AIClient | None, settings: Settings) -> bool:
    """True kalau ada AI yang bisa dipakai untuk permintaan ini.

    Dua sumber yang mungkin: kunci milik pengguna yang dikirim lewat header,
    atau kunci yang tersimpan di konfigurasi server.
    """
    if ai_client is not None and ai_client.is_enabled():
        return True
    return bool(settings.gemini_api_key.strip())


def _buat_stt_dengan_kunci_pengguna(settings: Settings, ai_client: AIClient | None) -> SpeechToText:
    """Buat penyedia transkripsi, memakai kunci Gemini milik pengguna bila ada.

    Mode suara online (``STT_PROVIDER=gemini``) memakai kunci milik pengguna
    kalau aplikasi ponsel mengirimkannya. Mode lokal (bawaan) tidak pernah
    memakai kunci apa pun — dia jalan offline di komputer sendiri.
    """
    if (
        ai_client is not None
        and ai_client.is_enabled()
        and getattr(ai_client, "provider_id", "") == "gemini"
        and (settings.stt_provider or "").strip().lower() == "gemini"
    ):
        return GeminiSTT(
            api_key=ai_client.api_key,
            model=ai_client.model,
            timeout_seconds=settings.stt_timeout_seconds,
        )

    return buat_stt(settings)


def _to_response(transaksi: Transaction) -> TransactionResponse:
    """Ubah model transaksi menjadi bentuk jawaban."""
    kategori = transaksi.category
    return TransactionResponse(
        id=transaksi.id,
        status=transaksi.status,
        status_label=TRANSACTION_STATUS_LABELS_ID.get(transaksi.status, transaksi.status),
        type=transaksi.type,
        type_label=TRANSACTION_TYPE_LABELS_ID.get(transaksi.type, transaksi.type),
        amount_minor=transaksi.amount_minor,
        currency=transaksi.currency,
        occurred_at=transaksi.occurred_at,
        occurred_at_utc=transaksi.occurred_at_utc,
        timezone=transaksi.timezone,
        description=transaksi.description,
        merchant=transaksi.merchant,
        raw_input=transaksi.raw_input,
        input_method=transaksi.input_method,
        confirmed_at=transaksi.confirmed_at,
        is_counted=transaksi.is_counted,
        account=TransactionRef(id=transaksi.account.id, name=transaksi.account.name),
        category=(
            TransactionRef(id=kategori.id, name=kategori.name) if kategori is not None else None
        ),
        created_at=transaksi.created_at,
        updated_at=transaksi.updated_at,
    )


@router.post(
    "/parse",
    response_model=TransactionParseResponse,
    summary="Ubah teks bebas menjadi kandidat transaksi",
)
def parse_transaction(
    payload: TransactionParseRequest,
    current_user: CurrentUser,
    session: SessionDep,
    ai_client: AIClientDep = None,
) -> TransactionParseResponse:
    """Ubah kalimat bebas menjadi kandidat transaksi yang sudah divalidasi.

    Endpoint ini **tidak menyimpan apa pun** ke database. Yang dikembalikan
    cuma kandidat untuk dikonfirmasi pengguna.

    Kalau AI tidak tersedia (kunci belum diisi, jaringan bermasalah, kuota
    habis), endpoint menjawab dengan kode ``AI_UNAVAILABLE`` dan menawarkan
    input manual. Batas permintaan harian juga ditegakkan di sini.

    Kalau aplikasi ponsel mengirim kunci API miliknya sendiri (header
    ``X-AI-Key``), kunci itu yang dipakai — bukan kunci yang ada di server.
    """
    settings = get_settings()
    teks = payload.text.strip()

    if not teks:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Teks transaksi tidak boleh kosong.",
        )
    if len(teks) > settings.llm_max_text_length:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Teks terlalu panjang. Maksimal {settings.llm_max_text_length} karakter.",
        )

    hari_ini = _tanggal_pengguna(current_user.timezone)

    # Batas harian diperiksa lebih dulu: kalau sudah habis, AI tidak dipanggil
    # sama sekali.
    try:
        extraction_service.periksa_batas_harian(
            session,
            user_id=current_user.id,
            timezone=current_user.timezone,
            today=hari_ini,
        )
    except ExtractionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    # AI bisa datang dari dua sumber: kunci milik pengguna (header) atau kunci
    # yang ada di server. Kalau keduanya tidak ada, fitur AI belum aktif.
    if not _ai_tersedia(ai_client, settings):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Fitur AI belum diaktifkan. Mohon isi kunci API di pengaturan AI "
                "pada aplikasi, sementara transaksi bisa dicatat lewat input manual."
            ),
        )

    # Permintaan yang gagal pun harus terhitung dalam batas harian, jadi
    # pemakaian dicatat lebih dulu, lalu disimpan.
    extraction_service.catat_permintaan_ai(session, user_id=current_user.id)
    session.commit()

    try:
        hasil = extraction_service.parse_text(
            session,
            user_id=current_user.id,
            text=teks,
            timezone=current_user.timezone,
            today=hari_ini,
            client=ai_client,
            pemeriksa_batas=False,
        )
    except ExtractionError as exc:
        session.rollback()
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    kandidat = hasil.candidate
    return TransactionParseResponse(
        status=hasil.status,
        status_label=PARSE_STATUS_LABELS_ID.get(hasil.status, hasil.status),
        message=hasil.message,
        candidate=(
            ParsedCandidateSchema(
                type=kandidat.type,
                type_label=kandidat.type_label or None,
                amount_minor=kandidat.amount_minor,
                amount_text=kandidat.amount_text,
                currency=kandidat.currency,
                category=(
                    ParsedCategorySchema(id=kandidat.category_id, name=kandidat.category_name or "")
                    if kandidat.category_id is not None
                    else None
                ),
                occurred_at=kandidat.occurred_at,
                timezone=current_user.timezone,
                merchant=kandidat.merchant,
                description=kandidat.description,
                confidence=kandidat.confidence,
            )
            if kandidat is not None
            else None
        ),
        questions=[
            ClarificationQuestionSchema(field=pertanyaan.field, question=pertanyaan.question)
            for pertanyaan in hasil.questions
        ],
        parts=[
            _deskripsi_bagian(bagian.candidate, source_text=bagian.source_text)
            for bagian in hasil.parts
            if bagian.candidate is not None or bagian.source_text
        ],
        raw_ai=hasil.raw_ai,
        extracted_at=datetime.now(UTC),
    )


def _tanggal_pengguna(timezone: str) -> date:
    """Tanggal hari ini di zona waktu pengguna."""
    try:
        zona = ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError, KeyError):
        zona = ZoneInfo("Asia/Jakarta")
    return datetime.now(zona).date()


@router.post(
    "",
    response_model=TransactionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Buat transaksi",
)
def create_transaction(
    payload: TransactionCreate,
    request: Request,
    response: Response,
    current_user: CurrentUser,
    session: SessionDep,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> TransactionResponse:
    """Catat transaksi baru.

    Tanpa ``confirm: true`` transaksi berstatus ``draft`` — belum dihitung di
    dashboard, analisis, maupun prediksi. Dengan ``confirm: true`` transaksi
    langsung berstatus ``saved``.

    Header ``Idempotency-Key`` dipakai supaya klik ganda tidak membuat dua
    transaksi. Kunci yang sama dengan isi yang sama mengembalikan transaksi
    yang sama; kunci yang sama dengan isi berbeda ditolak.
    """
    try:
        transaksi, dibuat_baru = transaction_service.create_transaction(
            session,
            user_id=current_user.id,
            timezone_pengguna=current_user.timezone,
            account_id=payload.account_id,
            category_id=payload.category_id,
            tipe=payload.type.value,
            amount_minor=payload.amount_minor,
            currency=payload.currency,
            occurred_at=payload.occurred_at,
            timezone=payload.timezone,
            description=payload.description,
            merchant=payload.merchant,
            raw_input=payload.raw_input,
            input_method=payload.input_method.value,
            confirm=payload.confirm,
            idempotency_key=idempotency_key,
            ip_address=_ip_pemohon(request),
        )
        session.commit()
    except TransactionError as exc:
        session.rollback()
        _raise_http(exc)

    if not dibuat_baru:
        # Permintaan berulang: transaksinya sudah ada, tidak ada yang baru.
        response.status_code = status.HTTP_200_OK

    return _to_response(transaksi)


@router.get("", response_model=TransactionListResponse, summary="Daftar transaksi")
def list_transactions(
    current_user: CurrentUser,
    session: SessionDep,
    tanggal_dari: Annotated[date | None, Query(alias="from", description="Tanggal awal")] = None,
    tanggal_sampai: Annotated[date | None, Query(alias="to", description="Tanggal akhir")] = None,
    tipe: Annotated[
        str | None, Query(alias="type", description="Saring jenis: income atau expense")
    ] = None,
    category_id: Annotated[str | None, Query(max_length=40)] = None,
    account_id: Annotated[str | None, Query(max_length=40)] = None,
    status_transaksi: Annotated[
        str | None, Query(alias="status", description="Saring status")
    ] = None,
    pencarian: Annotated[
        str | None, Query(alias="q", description="Cari keterangan/merchant")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TransactionListResponse:
    """Daftar transaksi milik pengguna, dengan filter dan paginasi."""
    try:
        transaksi, total = transaction_service.list_transactions(
            session,
            user_id=current_user.id,
            tanggal_dari=tanggal_dari,
            tanggal_sampai=tanggal_sampai,
            tipe=tipe,
            category_id=category_id,
            account_id=account_id,
            status=status_transaksi,
            pencarian=pencarian,
            limit=limit,
            offset=offset,
        )
    except TransactionError as exc:
        _raise_http(exc)

    return TransactionListResponse(
        items=[_to_response(item) for item in transaksi],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{transaction_id}",
    response_model=TransactionResponse,
    summary="Detail satu transaksi",
)
def read_transaction(
    transaction_id: str,
    current_user: CurrentUser,
    session: SessionDep,
) -> TransactionResponse:
    """Ambil detail satu transaksi milik pengguna."""
    try:
        transaksi = transaction_service.get_transaction(
            session, user_id=current_user.id, transaction_id=transaction_id
        )
    except TransactionError as exc:
        _raise_http(exc)

    return _to_response(transaksi)


@router.patch("/{transaction_id}", response_model=TransactionResponse, summary="Ubah transaksi")
def update_transaction(
    transaction_id: str,
    payload: TransactionUpdate,
    request: Request,
    current_user: CurrentUser,
    session: SessionDep,
) -> TransactionResponse:
    """Ubah isi transaksi. Status transaksi tidak berubah."""
    try:
        transaksi = transaction_service.update_transaction(
            session,
            user_id=current_user.id,
            transaction_id=transaction_id,
            timezone_pengguna=current_user.timezone,
            account_id=payload.account_id,
            category_id=payload.category_id,
            tipe=payload.type.value if payload.type is not None else None,
            amount_minor=payload.amount_minor,
            occurred_at=payload.occurred_at,
            timezone=payload.timezone,
            description=payload.description,
            merchant=payload.merchant,
            ip_address=_ip_pemohon(request),
        )
        session.commit()
    except TransactionError as exc:
        session.rollback()
        _raise_http(exc)

    return _to_response(transaksi)


@router.post(
    "/{transaction_id}/confirm",
    response_model=TransactionResponse,
    summary="Konfirmasi transaksi",
)
def confirm_transaction(
    transaction_id: str,
    request: Request,
    current_user: CurrentUser,
    session: SessionDep,
    payload: TransactionConfirm | None = None,
) -> TransactionResponse:
    """Konfirmasi transaksi yang masih draft, lalu simpan.

    Tanpa body, transaksi langsung berstatus ``saved`` dan mulai dihitung.
    Dengan body ``{"save": false}``, statusnya ``confirmed`` — sudah
    disetujui pengguna, tapi belum dihitung sampai disimpan.

    Kalau ada transaksi lain yang mirip, jawabannya tetap berhasil — hanya
    ada peringatan duplikat di ``duplicate_warning``. Penolakan otomatis
    sengaja tidak dilakukan: keputusan ada di pengguna.
    """
    simpan = True if payload is None else payload.save

    try:
        transaksi = transaction_service.confirm_transaction(
            session,
            user_id=current_user.id,
            transaction_id=transaction_id,
            save=simpan,
            ip_address=_ip_pemohon(request),
        )
        session.commit()
    except TransactionError as exc:
        session.rollback()
        _raise_http(exc)

    peringatan = duplicate_service.warning_duplikat(
        session,
        user_id=current_user.id,
        amount_minor=transaksi.amount_minor,
        tipe=transaksi.type,
        occurred_at_utc=transaksi.occurred_at_utc,
        exclude_transaction_id=transaksi.id,
    )

    jawaban = _to_response(transaksi)
    jawaban.duplicate_warning = _to_duplicate_warning(peringatan)
    return jawaban


@router.delete(
    "/{transaction_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Hapus transaksi",
)
def delete_transaction(
    transaction_id: str,
    request: Request,
    current_user: CurrentUser,
    session: SessionDep,
) -> None:
    """Hapus transaksi milik pengguna."""
    try:
        transaction_service.delete_transaction(
            session,
            user_id=current_user.id,
            transaction_id=transaction_id,
            ip_address=_ip_pemohon(request),
        )
        session.commit()
    except TransactionError as exc:
        session.rollback()
        _raise_http(exc)


# ---------------------------------------------------------------------------
# Klarifikasi, konfirmasi, dan duplikat
# ---------------------------------------------------------------------------


def _raise_clarification(exc: ClarificationError) -> NoReturn:
    """Ubah ClarificationError menjadi jawaban HTTP dengan pesan Indonesia."""
    raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


def _to_clarification_response(klarifikasi: Clarification) -> ClarificationResponse:
    """Ubah baris klarifikasi menjadi bentuk jawaban."""
    opsi: list[ClarificationOptionSchema] | None = None
    if klarifikasi.options:
        try:
            data = json.loads(klarifikasi.options)
        except (TypeError, ValueError):
            data = []
        if isinstance(data, list):
            opsi = [
                ClarificationOptionSchema(
                    id=str(item.get("id", "")),
                    label=str(item.get("label", "")),
                )
                for item in data
                if isinstance(item, dict)
            ]

    return ClarificationResponse(
        id=klarifikasi.id,
        field=klarifikasi.field,
        field_label=CLARIFICATION_FIELD_LABELS_ID.get(klarifikasi.field, klarifikasi.field),
        question=klarifikasi.question,
        options=opsi,
        answer=klarifikasi.answer,
        answered_at=klarifikasi.answered_at,
        created_at=klarifikasi.created_at,
        is_answered=klarifikasi.is_answered,
    )


def _to_duplicate_warning(
    warning: duplicate_service.DuplicateWarning,
) -> DuplicateWarningSchema:
    """Ubah peringatan duplikat menjadi bentuk jawaban."""
    return DuplicateWarningSchema(
        has_duplicate=warning.has_duplicates,
        message=warning.message or None,
        matches=[
            DuplicateMatchSchema(
                id=item.id,
                occurred_at=item.occurred_at,
                amount_minor=item.amount_minor,
                type=item.type,
                type_label=TRANSACTION_TYPE_LABELS_ID.get(item.type, item.type),
                description=item.description,
                status=item.status,
            )
            for item in warning.transactions
        ],
    )


def _deskripsi_bagian(candidate: object, *, source_text: str | None = None) -> str:
    """Ringkasan satu bagian transaksi, untuk daftar pemecahan."""
    deskripsi = getattr(candidate, "description", None)
    jumlah = getattr(candidate, "amount_text", None)
    if deskripsi and jumlah:
        return f"{deskripsi} — {jumlah}"
    return str(deskripsi or jumlah or source_text or "")


@router.post(
    "/from-text",
    response_model=TransactionFromTextResponse,
    summary="Catat transaksi dari teks bebas",
)
def create_transaction_from_text(
    payload: TransactionFromTextRequest,
    request: Request,
    current_user: CurrentUser,
    session: SessionDep,
    ai_client: AIClientDep = None,
) -> TransactionFromTextResponse:
    """Ubah kalimat bebas menjadi draf transaksi, lalu tanyakan yang ambigu.

    Alurnya:

    - kalau teksnya jelas, draf dibuat dan siap dikonfirmasi;
    - kalau ada yang ambigu (jumlah, jenis, kategori, tanggal), draf dibuat
      berstatus ``needs_clarification`` beserta pertanyaannya;
    - kalau teksnya memuat beberapa transaksi, aplikasi menawarkan memisah
      (balas dengan ``split: true`` untuk memecahnya);
    - kalau ada transaksi yang mirip, peringatan duplikat dikirim — **bukan**
      penolakan.

    Tidak ada yang dihitung di dashboard sampai pengguna mengonfirmasi drafnya.

    Kalau aplikasi ponsel mengirim kunci API miliknya sendiri (header
    ``X-AI-Key``), kunci itu yang dipakai — bukan kunci yang ada di server.
    """
    settings = get_settings()
    teks = payload.text.strip()

    if not teks:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Teks transaksi tidak boleh kosong.",
        )
    if len(teks) > settings.llm_max_text_length:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Teks terlalu panjang. Maksimal {settings.llm_max_text_length} karakter.",
        )

    hari_ini = _tanggal_pengguna(current_user.timezone)

    try:
        extraction_service.periksa_batas_harian(
            session,
            user_id=current_user.id,
            timezone=current_user.timezone,
            today=hari_ini,
        )
    except ExtractionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    if not _ai_tersedia(ai_client, settings):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Fitur AI belum diaktifkan. Mohon isi kunci API di pengaturan AI "
                "pada aplikasi, sementara transaksi bisa dicatat lewat input manual."
            ),
        )

    # Permintaan yang gagal pun harus terhitung dalam batas harian.
    extraction_service.catat_permintaan_ai(session, user_id=current_user.id)
    session.commit()

    try:
        hasil = extraction_service.parse_text(
            session,
            user_id=current_user.id,
            text=teks,
            timezone=current_user.timezone,
            today=hari_ini,
            client=ai_client,
            pemeriksa_batas=False,
        )
    except ExtractionError as exc:
        session.rollback()
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    if hasil.status == extraction_service.STATUS_BUKAN_TRANSAKSI:
        return TransactionFromTextResponse(
            status="not_a_transaction",
            status_label=DRAFT_STATUS_LABELS_ID["not_a_transaction"],
            message=hasil.message,
        )

    # Teks memuat beberapa transaksi: tawarkan memisah dulu.
    if hasil.status == extraction_service.STATUS_PERLU_DIPISAH and not payload.split:
        return TransactionFromTextResponse(
            status="needs_split",
            status_label=DRAFT_STATUS_LABELS_ID["needs_split"],
            message=hasil.message,
            parts=[
                _deskripsi_bagian(bagian.candidate, source_text=bagian.source_text)
                for bagian in hasil.parts
                if bagian.candidate is not None or bagian.source_text
            ],
        )

    bagian_banyak = hasil.status == extraction_service.STATUS_PERLU_DIPISAH
    daftar_bagian = hasil.parts if bagian_banyak else (hasil,)

    # Draf telantar dibersihkan lebih dulu supaya tidak menumpuk.
    try:
        clarification_service.bersihkan_draf_telantar(
            session, user_id=current_user.id, hari_ini=hari_ini
        )
    except ClarificationError as exc:  # pragma: no cover - jaga-jaga
        session.rollback()
        _raise_clarification(exc)

    draf_dibuat: list[clarification_service.HasilDraf] = []
    try:
        for bagian in daftar_bagian:
            if bagian.candidate is None:
                continue
            draf = clarification_service.buat_draf(
                session,
                user_id=current_user.id,
                timezone_pengguna=current_user.timezone,
                kandidat=bagian.candidate,
                pertanyaan=bagian.questions,
                raw_input=bagian.source_text or teks,
                input_method="text",
                account_id=payload.account_id,
                hari_ini=hari_ini,
                ip_address=_ip_pemohon(request),
            )
            draf_dibuat.append(draf)

        # Kalau pengguna sudah yakin dan tidak ada pertanyaan tersisa,
        # transaksinya langsung disimpan.
        if payload.confirm:
            draf_baru: list[clarification_service.HasilDraf] = []
            for draf in draf_dibuat:
                if draf.perlu_klarifikasi:
                    draf_baru.append(draf)
                    continue
                tersimpan = transaction_service.confirm_transaction(
                    session,
                    user_id=current_user.id,
                    transaction_id=draf.transaksi.id,
                    save=True,
                    ip_address=_ip_pemohon(request),
                )
                draf_baru.append(dataclasses.replace(draf, transaksi=tersimpan))
            draf_dibuat = draf_baru
        session.commit()
    except (ClarificationError, TransactionError) as exc:
        session.rollback()
        if isinstance(exc, ClarificationError):
            _raise_clarification(exc)
        _raise_http(exc)

    semua_klarifikasi = tuple(item for draf in draf_dibuat for item in draf.klarifikasi)
    perlu_klarifikasi = any(draf.perlu_klarifikasi for draf in draf_dibuat)
    status_jawab = "needs_clarification" if perlu_klarifikasi else "ready"

    peringatan: DuplicateWarningSchema | None = None
    for draf in draf_dibuat:
        if draf.duplikat is not None and draf.duplikat.has_duplicates:
            peringatan = _to_duplicate_warning(draf.duplikat)
            break

    return TransactionFromTextResponse(
        status=status_jawab,
        status_label=DRAFT_STATUS_LABELS_ID[status_jawab],
        message=(
            "Ada beberapa hal yang perlu dikonfirmasi sebelum transaksi disimpan."
            if perlu_klarifikasi
            else "Transaksi sudah siap. Mohon konfirmasi untuk menyimpan."
        ),
        transaction=_to_response(draf_dibuat[0].transaksi) if draf_dibuat else None,
        transactions=[_to_response(draf.transaksi) for draf in draf_dibuat],
        clarifications=[_to_clarification_response(item) for item in semua_klarifikasi],
        duplicate_warning=peringatan,
        parts=(
            [
                _deskripsi_bagian(bagian.candidate, source_text=bagian.source_text)
                for bagian in hasil.parts
                if bagian.candidate is not None or bagian.source_text
            ]
            if bagian_banyak
            else []
        ),
    )


@router.get(
    "/{transaction_id}/clarifications",
    response_model=ClarificationListResponse,
    summary="Daftar pertanyaan klarifikasi satu transaksi",
)
def list_clarifications(
    transaction_id: str,
    current_user: CurrentUser,
    session: SessionDep,
) -> ClarificationListResponse:
    """Daftar pertanyaan klarifikasi untuk satu transaksi beserta jawabannya."""
    try:
        transaksi = transaction_service.get_transaction(
            session, user_id=current_user.id, transaction_id=transaction_id
        )
        klarifikasi = clarification_service.daftar_klarifikasi(session, transaksi=transaksi)
    except TransactionError as exc:
        _raise_http(exc)

    return ClarificationListResponse(
        items=[_to_clarification_response(item) for item in klarifikasi],
        open_count=sum(1 for item in klarifikasi if not item.is_answered),
    )


@router.post(
    "/{transaction_id}/clarifications/{clarification_id}/answer",
    response_model=ClarificationAnswerResponse,
    summary="Jawab satu pertanyaan klarifikasi",
)
def answer_clarification(
    transaction_id: str,
    clarification_id: str,
    payload: ClarificationAnswerRequest,
    current_user: CurrentUser,
    session: SessionDep,
) -> ClarificationAnswerResponse:
    """Simpan jawaban pengguna untuk satu pertanyaan klarifikasi.

    Setelah semua pertanyaan terjawab, transaksi kembali berstatus ``draft``
    dan bisa disimpan lewat ``POST /transactions/{id}/confirm``.
    """
    try:
        hasil = clarification_service.jawab_satu_klarifikasi(
            session,
            user_id=current_user.id,
            transaction_id=transaction_id,
            clarification_id=clarification_id,
            jawaban=payload.answer,
        )
        session.commit()
    except ClarificationError as exc:
        session.rollback()
        _raise_clarification(exc)

    target = next((item for item in hasil.klarifikasi if item.id == clarification_id), None)
    if target is None:  # pragma: no cover - dijamin oleh service
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pertanyaan klarifikasi tidak ditemukan.",
        )

    tersisa = sum(1 for item in hasil.klarifikasi if not item.is_answered)
    duplikat_ditolak = any(
        item.field == "duplicate" and (item.answer or "").strip().lower() == "tidak"
        for item in hasil.klarifikasi
    )
    if duplikat_ditolak:
        pesan = (
            "Jawaban tersimpan. Transaksi ini ditandai sebagai duplikat dan "
            "tidak akan disimpan; Anda bisa menghapus draf ini."
        )
    elif tersisa == 0:
        pesan = "Jawaban tersimpan. Semua pertanyaan sudah terjawab, transaksi bisa disimpan."
    else:
        pesan = "Jawaban tersimpan. Masih ada pertanyaan yang perlu dijawab."

    return ClarificationAnswerResponse(
        clarification=_to_clarification_response(target),
        transaction=_to_response(hasil.transaksi),
        open_count=tersisa,
        message=pesan,
    )


@router.post(
    "/drafts/cleanup",
    response_model=DraftCleanupResponse,
    summary="Bersihkan draf yang tidak pernah dikonfirmasi",
)
def cleanup_drafts(
    current_user: CurrentUser,
    session: SessionDep,
) -> DraftCleanupResponse:
    """Hapus draf yang sudah lama tidak pernah dikonfirmasi.

    Draf seperti ini tidak pernah dihitung di dashboard, analisis, atau
    prediksi, jadi membersihkannya tidak mengubah angka pengguna.
    """
    try:
        jumlah = clarification_service.bersihkan_draf_telantar(session, user_id=current_user.id)
        session.commit()
    except ClarificationError as exc:
        session.rollback()
        _raise_clarification(exc)

    return DraftCleanupResponse(
        deleted=jumlah,
        message=(
            f"{jumlah} draf yang tidak pernah dikonfirmasi sudah dibersihkan."
            if jumlah
            else "Tidak ada draf telantar yang perlu dibersihkan."
        ),
    )


@router.post(
    "/transcribe",
    response_model=TranscriptionResponse,
    summary="Ubah rekaman suara menjadi teks",
)
async def transcribe_audio(
    file: Annotated[UploadFile, File(description="Berkas audio rekaman suara")],
    current_user: CurrentUser,
    ai_client: AIClientDep = None,
) -> TranscriptionResponse:
    """Terima berkas audio dan kembalikan teksnya.

    Hasil transkripsi **tidak pernah** langsung disimpan sebagai transaksi.
    Teksnya dikembalikan ke pengguna supaya bisa diperiksa dan dikoreksi
    dulu — salah dengar angka ("lima puluh ribu" jadi "lima ribu") harus
    diperbaiki pengguna sebelum jadi transaksi.

    Penyedia suara ditentukan lewat ``STT_PROVIDER``:

    - ``local`` (default): faster-whisper berjalan di komputer sendiri,
      tanpa internet dan tanpa biaya;
    - ``gemini``: mode online yang opsional. Berbeda dengan mode lokal,
      mode ini **mengirim berkas audio ke luar perangkat** ke layanan
      Google, jadi hanya boleh dipakai kalau pengguna menyetujuinya.

    Kalau aplikasi ponsel mengirim kunci API Gemini miliknya sendiri
    (header ``X-AI-Key`` dengan penyedia ``gemini``), kunci itu yang dipakai
    untuk mode suara online — bukan kunci yang ada di server.
    """
    settings = get_settings()
    nama_berkas = file.filename or "rekaman.wav"

    # Periksa ekstensi berkas terlebih dahulu supaya berkas yang tidak didukung
    # tidak ikut dibaca sampai 15 MB ke dalam memori.
    try:
        stt_service.periksa_format(nama_berkas, settings=settings)
    except STTError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    # Baca sedikit lebih besar dari batas, supaya berkas yang lewat batas
    # bisa ditolak dengan pesan yang jelas (bukan diterima diam-diam).
    data = await file.read(settings.stt_max_upload_bytes + 1)

    try:
        stt_service.periksa_ukuran(len(data), settings=settings)
        penyedia = _buat_stt_dengan_kunci_pengguna(settings, ai_client)
        # Transkripsi itu kerja berat di CPU. Dijalankan di thread terpisah
        # supaya server tetap bisa melayani permintaan lain.
        hasil = await run_in_threadpool(
            stt_service.transkripsi,
            data,
            nama_berkas=nama_berkas,
            penyedia=penyedia,
        )
    except STTError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    return TranscriptionResponse(
        text=hasil.text,
        provider=hasil.provider,
        model=hasil.model,
        language=hasil.language,
        duration_seconds=hasil.duration_seconds,
        filename=nama_berkas,
        saved=False,
        message="Mohon periksa dan koreksi teks ini sebelum disimpan sebagai transaksi.",
    )

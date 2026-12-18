"""Endpoint transaksi keuangan.

Ini jalur paling dasar aplikasi: mencatat transaksi lewat formulir manual.
Jalur ini harus tetap bekerja walau semua fitur AI mati.

Urutan status transaksi:

    draft -> confirmed -> saved

Hanya ``saved`` yang dihitung di dashboard, analisis, dan prediksi. Karena itu
``POST /transactions`` tanpa ``confirm: true`` hanya menghasilkan ``draft``.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Query, Request, Response, status

from app.api.deps import CurrentUser, SessionDep
from app.models import Transaction
from app.schemas.transaction import (
    TRANSACTION_STATUS_LABELS_ID,
    TRANSACTION_TYPE_LABELS_ID,
    TransactionConfirm,
    TransactionCreate,
    TransactionListResponse,
    TransactionRef,
    TransactionResponse,
    TransactionUpdate,
)
from app.services import transaction_service
from app.services.transaction_service import TransactionError

router = APIRouter(prefix="/transactions", tags=["transaksi"])


def _raise_http(exc: TransactionError) -> None:
    """Ubah TransactionError menjadi jawaban HTTP dengan pesan bahasa Indonesia."""
    raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


def _ip_pemohon(request: Request) -> str | None:
    """Alamat IP pemohon, untuk catatan audit."""
    if request.client is None:
        return None
    return request.client.host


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

    return _to_response(transaksi)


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

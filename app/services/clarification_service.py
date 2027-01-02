"""Klarifikasi: pertanyaan ke pengguna dan jawabannya.

Modul ini menutup celah terakhir sebelum transaksi tersimpan. Kalau ada
yang ambigu — jumlah, jenis, kategori, atau tanggal — **aplikasi bertanya**,
lalu jawabannya disimpan di tabel ``clarifications``.

Aturan "kapan bertanya" diambil dari ARCHITECTURE.md bagian 7.5:

1. jumlah kosong atau tidak bisa diuraikan;
2. jenis bukan pemasukan/pengeluaran;
3. kategori kosong atau tidak ada di daftar kategori pengguna;
4. tanggal ada tapi tidak bisa diuraikan;
5. jumlah mencurigakan (di luar batas wajar atau jauh di atas kebiasaan);
6. teks memuat lebih dari satu transaksi → tawarkan memisah (diatangani di
   ``app/services/extraction_service.py``);
7. terdeteksi kemungkinan duplikat.

Aturan tambahan yang dijaga modul ini:

- **maksimal satu pertanyaan per bidang**;
- pertanyaan diurutkan dari yang paling penting;
- transaksi berstatus ``needs_clarification`` **tidak pernah** dihitung di
  dashboard, analisis, atau prediksi;
- begitu semua pertanyaan terjawab, transaksi kembali jadi ``draft`` dan
  menunggu konfirmasi pengguna.
"""

from __future__ import annotations

import dataclasses
import json
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.core.errors import ErrorCode
from app.models import Clarification, ClarificationField, Transaction, TransactionStatus
from app.repositories import (
    account_repository,
    category_repository,
    transaction_repository,
)
from app.services import duplicate_service, money_parser, transaction_service
from app.services.duplicate_service import DuplicateWarning
from app.services.money_parser import MoneyParseError

# Berapa hari draf boleh "tinggal" sebelum dibersihkan.
# Draf yang tidak pernah dikonfirmasi tidak pernah dihitung di mana pun,
# jadi membersihkannya tidak mengubah angka pengguna.
HARI_TAHAN_DRAF_DEFAULT = 7

# Berapa kali jumlah transaksi sejenis boleh melebihi rata-rata pengguna
# sebelum dianggap mencurigakan.
FAKTOR_MENYUSUPKAN = 5

# Jumlah transaksi sejenis yang minimal dipakai sebagai pembanding.
MINIMAL_CONTOH_PEMBANDING = 3

# Rentang hari transaksi yang dipakai sebagai pembanding kebiasaan.
RENTANG_PEMBANDING_HARI = 30


class ClarificationError(Exception):
    """Kegagalan aturan klarifikasi, dengan pesan aman untuk pengguna."""

    def __init__(
        self,
        message: str,
        *,
        code: ErrorCode = ErrorCode.VALIDATION_ERROR,
        status_code: int = 422,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code


@dataclass(frozen=True)
class OpsiKlarifikasi:
    """Satu pilihan jawaban yang disiapkan aplikasi."""

    id: str
    label: str


@dataclass(frozen=True)
class PertanyaanKlarifikasi:
    """Satu pertanyaan untuk pengguna.

    ``field`` memakai kosakata yang sama dengan kolom ``clarifications.field``:
    ``amount``, ``type``, ``category``, ``date``, ``account``, ``duplicate``.
    """

    field: str
    question: str
    options: tuple[OpsiKlarifikasi, ...] = dataclasses.field(default_factory=tuple)


@dataclass(frozen=True)
class HasilKlarifikasi:
    """Hasil satu Roclearification + jawaban: transaksi + daftar pertanyaan."""

    transaksi: Transaction
    klarifikasi: tuple[Clarification, ...]


# ---------------------------------------------------------------------------
# Kapan bertanya
# ---------------------------------------------------------------------------


def pertanyaan_untuk(
    *,
    tipe: str | None,
    amount_minor: int | None,
    kategori_terpilih: bool,
    tanggal_ada: bool,
    tanggal_bisa_diuraikan: bool = True,
    jumlah_pembanding: int | None = None,
    duplikat_terdeteksi: bool = False,
    kategori_pilihan: tuple[OpsiKlarifikasi, ...] = (),
) -> tuple[PertanyaanKlarifikasi, ...]:
    """Tentukan pertanyaan klarifikasi yang perlu diajukan.

    Aturan mainannya:

    - satu pertanyaan per bidang (field);
    - urutan: jumlah, jenis, kategori, tanggal, akun, duplikat;
    - jumlah yang "mencurigakan" tetap jadi **pertanyaan**, bukan penolakan;
    - kategori selaluchau ditanyakan dengan pilihan yang bisa dipilih.

    ``amount_minor`` bernilai ``None`` atau ``0`` berarti jumlahnya belum
    diketahui. ``tanggal_bisa_diuraikan`` False berarti teks tanggalnya ada
    tapi tidak bisa dimengerti.
    """
    pertanyaan: list[PertanyaanKlarifikasi] = []
    sudah: set[str] = set()

    def tanya(nama_field: str, teks: str, opsi: tuple[OpsiKlarifikasi, ...] = ()) -> None:
        if nama_field in sudah:
            return
        sudah.add(nama_field)
        pertanyaan.append(PertanyaanKlarifikasi(field=nama_field, question=teks, options=opsi))

    # --- Jumlah ---
    if not amount_minor or amount_minor <= 0:
        tanya(
            ClarificationField.AMOUNT,
            "Berapa jumlah transaksinya?",
        )
    elif (
        jumlah_pembanding
        and jumlah_pembanding > 0
        and amount_minor > (jumlah_pembanding * FAKTOR_MENYUSUPKAN)
    ):
        tanya(
            ClarificationField.AMOUNT,
            "Jumlah ini jauh lebih besar dari transaksi sejenis biasanya. "
            "Mohon periksa kembali jumlahnya.",
        )

    # --- Jenis ---
    if tipe not in {"income", "expense"}:
        tanya(ClarificationField.TYPE, "Ini pemasukan atau pengeluaran?")

    # --- Kategori ---
    if not kategori_terpilih:
        if kategori_pilihan:
            tanya(
                ClarificationField.CATEGORY,
                "Transaksi ini masuk kategori apa?",
                kategori_pilihan,
            )
        else:
            tanya(ClarificationField.CATEGORY, "Mohon pilih kategori transaksi ini.")

    # --- Tanggal ---
    if tanggal_ada and not tanggal_bisa_diuraikan:
        tanya(
            ClarificationField.DATE,
            "Tanggal transaksinya kapan? Mohon tulis seperti 14/03/2025.",
        )

    # --- Duplikat ---
    if duplikat_terdeteksi:
        tanya(
            ClarificationField.DUPLICATE,
            "Ada transaksi yang mirip dengan ini. Apakah ini transaksi yang benar-benar baru?",
        )

    return tuple(pertanyaan)


def pilihan_kategori(
    session: Session, *, user_id: str, tipe: str | None
) -> tuple[OpsiKlarifikasi, ...]:
    """Daftar kategori milik pengguna sebagai pilihan jawaban.

    Kalau jenisnya belum diketahui, semua kategori ditampilkan.
    """
    kategori = category_repository.list_categories(session, user_id=user_id, limit=200)
    pilihan = [
        OpsiKlarifikasi(id=item.id, label=item.name)
        for item in kategori
        if tipe is None or item.kind == tipe
    ]
    return tuple(pilihan)


# ---------------------------------------------------------------------------
# Membuat dan menjawab
# ---------------------------------------------------------------------------


def buat_klarifikasi(
    session: Session,
    *,
    transaksi: Transaction,
    pertanyaan: tuple[PertanyaanKlarifikasi, ...],
) -> tuple[Clarification, ...]:
    """Catat pertanyaan klarifikasi untuk satu transaksi.

    Transaksi yang masih ``draft`` berubah jadi ``needs_clarification`` kalau
    ada pertanyaan yang harus dijawab. Transaksi yang statusnya sudah lain
    tidak diubah.
    """
    if not pertanyaan:
        return ()

    dibuat: list[Clarification] = []
    for item in pertanyaan:
        klarifikasi = Clarification(
            transaction_id=transaksi.id,
            user_id=transaksi.user_id,
            field=item.field,
            question=item.question,
            options=(
                json.dumps(
                    [{"id": opsi.id, "label": opsi.label} for opsi in item.options],
                    ensure_ascii=False,
                )
                if item.options
                else None
            ),
        )
        session.add(klarifikasi)
        dibuat.append(klarifikasi)

    if transaksi.status == TransactionStatus.DRAFT:
        transaksi.status = TransactionStatus.NEEDS_CLARIFICATION

    session.flush()
    return tuple(dibuat)


def daftar_klarifikasi(session: Session, *, transaksi: Transaction) -> tuple[Clarification, ...]:
    """Semua klarifikasi milik satu transaksi, lama ke baru."""
    stmt = (
        select_clarifikasi()
        .where(Clarification.transaction_id == transaksi.id)
        .order_by(Clarification.created_at.asc())
    )
    return tuple(session.scalars(stmt))


def jawab_klarifikasi(
    session: Session,
    *,
    user_id: str,
    transaction_id: str,
    jawaban: dict[str, str],
) -> HasilKlarifikasi:
    """Simpan jawaban pengguna dan terapkan ke transaksinya.

    Jawaban yang diberikan harus cocok dengan pertanyaan yang outstanding.
    Setelah semua pertanyaan terjawab, transaksi kembali berstatus ``draft``
    dan siap dikonfirmasi pengguna.

    Tidak ada jawaban yang membuat transaksi tersimpan sendiri: penyimpanan
    tetap harus lewat ``POST /transactions/{id}/confirm``.
    """
    transaksi = transaction_repository.get_transaction(
        session, user_id=user_id, transaction_id=transaction_id
    )
    if transaksi is None:
        raise ClarificationError(
            "Transaksi tidak ditemukan.",
            code=ErrorCode.NOT_FOUND,
            status_code=404,
        )

    klarifikasi = daftar_klarifikasi(session, transaksi=transaksi)
    belum = [item for item in klarifikasi if not item.is_answered]
    if not belum:
        raise ClarificationError(
            "Transaksi ini tidak punya pertanyaan yang perlu dijawab.",
            code=ErrorCode.CONFLICT,
            status_code=409,
        )

    perubahan: dict[str, Any] = {}
    terjawab = 0
    for item in belum:
        if item.field not in jawaban:
            continue
        nilai = jawaban[item.field]
        nilai_tersimpan = _terapkan_jawaban(
            item.field, nilai, transaksi, perubahan, session, user_id=user_id
        )
        item.answer = nilai_tersimpan
        item.answered_at = datetime.now(UTC)
        terjawab += 1

    if terjawab == 0:
        raise ClarificationError(
            "Tidak ada jawaban yang cocok dengan pertanyaan yang outstanding.",
            code=ErrorCode.VALIDATION_ERROR,
            status_code=422,
        )

    transaksi = _terapkan_perubahan(session, transaksi, perubahan)

    # Kalau semua pertanyaan sudah terjawab dan tidak ditolak sebagai duplikat,
    # transaksi siap dikonfirmasi.
    sisanya = [item for item in klarifikasi if not item.is_answered]

    if (
        not sisanya
        and transaksi.status == TransactionStatus.NEEDS_CLARIFICATION
        and not _duplikat_ditolak(klarifikasi)
    ):
        transaksi = transaction_repository.update_transaction(
            session, transaksi, data={"status": TransactionStatus.DRAFT}
        )

    session.flush()
    return HasilKlarifikasi(transaksi=transaksi, klarifikasi=klarifikasi)


def jawab_satu_klarifikasi(
    session: Session,
    *,
    user_id: str,
    transaction_id: str,
    clarification_id: str,
    jawaban: str,
) -> HasilKlarifikasi:
    """Jawab satu pertanyaan klarifikasi yang tertentu.

    Dipakai endpoint yang menerima satu jawaban per permintaan. Setelah
    semua pertanyaan terjawab, transaksi kembali berstatus ``draft`` dan
    siap dikonfirmasi pengguna.
    """
    transaksi = transaction_repository.get_transaction(
        session, user_id=user_id, transaction_id=transaction_id
    )
    if transaksi is None:
        raise ClarificationError(
            "Transaksi tidak ditemukan.",
            code=ErrorCode.NOT_FOUND,
            status_code=404,
        )

    klarifikasi = daftar_klarifikasi(session, transaksi=transaksi)
    target = next((item for item in klarifikasi if item.id == clarification_id), None)
    if target is None:
        raise ClarificationError(
            "Pertanyaan klarifikasi tidak ditemukan.",
            code=ErrorCode.NOT_FOUND,
            status_code=404,
        )
    if target.is_answered:
        raise ClarificationError(
            "Pertanyaan ini sudah dijawab.",
            code=ErrorCode.CONFLICT,
            status_code=409,
        )

    perubahan: dict[str, Any] = {}
    jawaban_tersimpan = _terapkan_jawaban(
        target.field, jawaban, transaksi, perubahan, session, user_id=user_id
    )
    target.answer = jawaban_tersimpan
    target.answered_at = datetime.now(UTC)

    transaksi = _terapkan_perubahan(session, transaksi, perubahan)

    sisanya = [item for item in klarifikasi if not item.is_answered]
    if (
        not sisanya
        and transaksi.status == TransactionStatus.NEEDS_CLARIFICATION
        and not _duplikat_ditolak(klarifikasi)
    ):
        transaksi = transaction_repository.update_transaction(
            session, transaksi, data={"status": TransactionStatus.DRAFT}
        )

    session.flush()
    return HasilKlarifikasi(transaksi=transaksi, klarifikasi=klarifikasi)


def _terapkan_perubahan(
    session: Session, transaksi: Transaction, perubahan: dict[str, Any]
) -> Transaction:
    """Simpan perubahan isi transaksi hasil jawaban klarifikasi."""
    if not perubahan:
        return transaksi
    return transaction_repository.update_transaction(session, transaksi, data=perubahan)


def _duplikat_ditolak(klarifikasi: tuple[Clarification, ...]) -> bool:
    """True kalau pengguna menjawab 'tidak' pada pertanyaan kemungkinan duplikat."""
    return any(
        item.field == ClarificationField.DUPLICATE
        and (item.answer or "").strip().lower() == "tidak"
        for item in klarifikasi
    )


def _tanggal_pengguna(nama_zona: str) -> date:
    """Tanggal hari ini di zona waktu pengguna."""
    return datetime.now(_zona(nama_zona)).date()


def _terapkan_jawaban(
    nama_field: str,
    nilai: str,
    transaksi: Transaction,
    perubahan: dict[str, Any],
    session: Session,
    *,
    user_id: str,
) -> str:
    """Ubah satu jawaban menjadi perubahan pada transaksi dan kembalikan nilai baku."""
    if nama_field == ClarificationField.AMOUNT:
        try:
            nilai_uang = money_parser.parse_amount(nilai)
        except MoneyParseError as exc:
            raise ClarificationError(exc.message) from exc
        perubahan["amount_minor"] = int(nilai_uang)
        return nilai

    if nama_field == ClarificationField.TYPE:
        tipe = nilai.strip().lower()
        if tipe not in {"income", "expense"}:
            raise ClarificationError(
                "Jenis transaksi harus income (pemasukan) atau expense (pengeluaran)."
            )
        if transaksi.category_id is not None:
            kategori = category_repository.get_category(
                session, user_id=user_id, category_id=transaksi.category_id
            )
            if kategori is not None and kategori.kind != tipe:
                raise ClarificationError(
                    "Kategori yang dipilih jenisnya tidak cocok dengan jenis transaksi. "
                    "Mohon pilih kategori yang cocok."
                )
        perubahan["type"] = tipe
        return tipe

    if nama_field == ClarificationField.CATEGORY:
        kategori = category_repository.get_category(
            session, user_id=user_id, category_id=nilai.strip()
        )
        if kategori is None:
            raise ClarificationError("Kategori tidak ditemukan.")
        tipe_efektif = perubahan.get("type", transaksi.type)
        if tipe_efektif in {"income", "expense"} and kategori.kind != tipe_efektif:
            raise ClarificationError(
                "Kategori yang dipilih jenisnya tidak cocok dengan jenis transaksi."
            )
        perubahan["category_id"] = kategori.id
        return kategori.id

    if nama_field == ClarificationField.DATE:
        from app.services.extraction_service import DateParseError, parse_date_text

        try:
            tanggal = parse_date_text(nilai, today=_tanggal_pengguna(transaksi.timezone))
        except DateParseError as exc:
            raise ClarificationError(
                "Tanggal transaksi tidak bisa dimengerti. "
                "Mohon tuliskan tanggal seperti 14/03/2025."
            ) from exc

        zona = _zona(transaksi.timezone)
        lokal = datetime.combine(tanggal, time.min, tzinfo=zona)
        perubahan["occurred_at"] = lokal.replace(tzinfo=None)
        perubahan["occurred_at_utc"] = lokal.astimezone(UTC).replace(tzinfo=None)
        return nilai

    if nama_field == ClarificationField.ACCOUNT:
        akun = account_repository.get_account(session, user_id=user_id, account_id=nilai.strip())
        if akun is None:
            raise ClarificationError("Akun tidak ditemukan.")
        if akun.is_archived:
            raise ClarificationError("Akun ini sudah diarsipkan, jadi tidak bisa dipakai.")
        perubahan["account_id"] = akun.id
        return akun.id

    if nama_field == ClarificationField.DUPLICATE:
        normal = nilai.strip().lower()
        if normal in {"ya", "yes"}:
            return "ya"
        if normal in {"tidak", "no"}:
            # Transaksi ditandai sebagai duplikat: status tetap
            # needs_clarification sehingga tidak bisa dikonfirmasi secara tidak sengaja.
            return "tidak"
        raise ClarificationError(
            "Jawaban kemungkinan duplikat harus 'ya' (transaksi baru) atau 'tidak' (duplikat)."
        )

    raise ClarificationError(f"Bagian '{nama_field}' tidak dikenal.")


def _zona(nama: str) -> ZoneInfo:
    try:
        return ZoneInfo(nama or "Asia/Jakarta")
    except (ZoneInfoNotFoundError, ValueError, KeyError):
        return ZoneInfo("Asia/Jakarta")


# ---------------------------------------------------------------------------
# Kebersihan draf
# ---------------------------------------------------------------------------


def bersihkan_draf_telantar(
    session: Session,
    *,
    user_id: str,
    hari_tahan: int = HARI_TAHAN_DRAF_DEFAULT,
    hari_ini: date | None = None,
) -> int:
    """Hapus draf yang sudah lama tidak pernah dikonfirmasi.

    Draf seperti ini tidak pernah dihitung di dashboard, analisis, atau
    prediksi — jadi membersihkannya tidak mengubah angka pengguna.

    Mengembalikan jumlah draf yang dihapus.
    """
    if hari_tahan <= 0:
        return 0

    batas = datetime.now(UTC).replace(tzinfo=None) - timedelta(days=hari_tahan)
    draf = transaction_repository.list_stale_drafts(session, user_id=user_id, sebelum=batas)

    for item in draf:
        session.delete(item)

    if draf:
        session.flush()
    return len(draf)


def rata_rata_transaksi_sejenis(
    session: Session,
    *,
    user_id: str,
    tipe: str | None,
    hari_ini: date,
) -> int | None:
    """Rata-rata jumlah transaksi sejenis yang sudah tersimpan (30 hari terakhir).

    Dipakai untuk mendeteksi jumlah yang "jauh di atas kebiasaan pengguna".
    """
    if tipe not in {"income", "expense"}:
        return None

    transaksi = transaction_repository.list_saved_transactions(
        session,
        user_id=user_id,
        tanggal_dari=hari_ini - timedelta(days=RENTANG_PEMBANDING_HARI),
        tanggal_sampai=hari_ini,
    )
    jumlah = [item.amount_minor for item in transaksi if item.type == tipe]
    if len(jumlah) < MINIMAL_CONTOH_PEMBANDING:
        return None
    return sum(jumlah) // len(jumlah)


def select_clarifikasi() -> Select[tuple[Clarification]]:
    """Pemilih standar untuk tabel ``clarifications``."""
    return select(Clarification)


# ---------------------------------------------------------------------------
# Alur draf: teks -> draf -> klarifikasi -> konfirmasi
# ---------------------------------------------------------------------------

# Pemetaan nama field dari validasi ekstraksi ke kolom ``clarifications.field``.
# Dua modul memakai nama yang sedikit berbeda; pemetaan ini jadi satu tempat
# sehingga tidak ada field yang lolos.
PETA_FIELD_KLARIFIKASI: dict[str, str] = {
    "amount": ClarificationField.AMOUNT,
    "amount_minor": ClarificationField.AMOUNT,
    "type": ClarificationField.TYPE,
    "category": ClarificationField.CATEGORY,
    "category_id": ClarificationField.CATEGORY,
    "date": ClarificationField.DATE,
    "occurred_at": ClarificationField.DATE,
    "account": ClarificationField.ACCOUNT,
    "account_id": ClarificationField.ACCOUNT,
    "duplicate": ClarificationField.DUPLICATE,
}


@dataclass(frozen=True)
class HasilDraf:
    """Hasil pembuatan draf transaksi dari teks pengguna."""

    transaksi: Transaction
    klarifikasi: tuple[Clarification, ...] = ()
    duplikat: DuplicateWarning | None = None

    @property
    def perlu_klarifikasi(self) -> bool:
        """True kalau masih ada pertanyaan yang belum dijawab."""
        return any(not item.is_answered for item in self.klarifikasi)


_CASH_HINT_RE = re.compile(
    r"\b(?:kantong\s+cash|kantong\s+tunai|uang\s+tunai|tunai|cash|dompet\s+tunai)\b",
    re.IGNORECASE,
)


def _deteksi_akun_dari_teks(
    session: Session, *, user_id: str, raw_input: str | None
) -> str | None:
    """Cocokkan nama kantong/akun yang disebut eksplisit di kalimat transaksi.

    Contoh: ``"beli kopi 25rb pakai cash"`` -> pilih Kantong Cash.
    """
    if not raw_input or not raw_input.strip():
        return None
    teks = raw_input.strip().lower()
    accounts = account_repository.list_accounts(session, user_id=user_id, limit=100)
    if not accounts:
        return None

    # 1. Cocokkan nama akun lengkap (prioritas nama terpanjang dulu).
    sorted_accounts = sorted(accounts, key=lambda a: len(a.name), reverse=True)
    for acc in sorted_accounts:
        nama = acc.name.strip().lower()
        if len(nama) >= 3 and re.search(rf"\b{re.escape(nama)}\b", teks):
            return acc.id

    # 2. Kata kunci uang tunai / cash -> pilih kantong bertipe 'cash' pertama.
    if _CASH_HINT_RE.search(teks):
        for acc in accounts:
            if acc.type == "cash" or "cash" in acc.name.lower() or "tunai" in acc.name.lower():
                return acc.id

    return None


def _pilih_akun(
    session: Session,
    *,
    user_id: str,
    account_id: str | None,
    raw_input: str | None = None,
) -> str:
    """Tentukan akun yang dipakai draf.

    Kalau teks secara eksplisit menyebut kantong uang (misalnya "pakai cash"),
    kantong itu diprioritaskan. Kalau tidak, pakai pilihan pengguna atau akun
    non-arsip pertama.
    """
    detected_id = _deteksi_akun_dari_teks(session, user_id=user_id, raw_input=raw_input)
    if detected_id is not None:
        return detected_id

    if account_id:
        akun = account_repository.get_account(session, user_id=user_id, account_id=account_id)
        if akun is None:
            raise ClarificationError(
                "Akun tidak ditemukan.",
                code=ErrorCode.NOT_FOUND,
                status_code=404,
            )
        if akun.is_archived:
            raise ClarificationError(
                "Akun ini sudah diarsipkan, jadi tidak bisa dipakai untuk transaksi baru.",
                code=ErrorCode.CONFLICT,
                status_code=409,
            )
        return akun.id

    daftar = account_repository.list_accounts(session, user_id=user_id, limit=1)
    if not daftar:
        raise ClarificationError(
            "Belum ada akun yang bisa dipakai. Mohon buat akun dulu.",
            code=ErrorCode.VALIDATION_ERROR,
            status_code=422,
        )
    return daftar[0].id


def _gabung_pertanyaan(
    pertanyaan_dasar: tuple[PertanyaanKlarifikasi, ...],
    pertanyaan_ekstraksi: tuple[Any, ...],
) -> tuple[PertanyaanKlarifikasi, ...]:
    """Gabungkan pertanyaan dasar dengan pesan dari validasi ekstraksi.

    Aturannya tetap satu sumber: **maksimal satu pertanyaan per bidang**.
    Kalau validasi ekstraksi sudah punya pesan yang lebih informatif untuk
    bidang yang sama (misalnya "jumlahnya tidak bisa diuraikan"), pesan itu
    yang dipakai; pilihan jawaban tetap dari pertanyaan dasar.
    """
    pesan: dict[str, str] = {}
    for item in pertanyaan_ekstraksi:
        field = PETA_FIELD_KLARIFIKASI.get(getattr(item, "field", ""), "")
        if not field:
            continue
        teks = (getattr(item, "question", "") or "").strip()
        if teks:
            pesan.setdefault(field, teks)

    hasil: list[PertanyaanKlarifikasi] = []
    for item in pertanyaan_dasar:
        teks = pesan.get(item.field, item.question)
        hasil.append(PertanyaanKlarifikasi(field=item.field, question=teks, options=item.options))
    return tuple(hasil)


def buat_draf(
    session: Session,
    *,
    user_id: str,
    timezone_pengguna: str,
    kandidat: Any,
    pertanyaan: tuple[Any, ...] = (),
    raw_input: str | None = None,
    input_method: str = "text",
    account_id: str | None = None,
    hari_ini: date | None = None,
    ip_address: str | None = None,
) -> HasilDraf:
    """Buat draf transaksi dari kandidat hasil ekstraksi.

    Draf yang dibuat **tidak pernah** dihitung di dashboard, analisis, atau
    prediksi. Kalau ada yang ambigu, pertanyaannya dibuat dan statusnya jadi
    ``needs_clarification``; kalau semua jelas, statusnya ``draft`` dan tinggal
    menunggu konfirmasi pengguna.

    Peringatan duplikat hanya memberi tahu pengguna — transaksinya tetap
    dibuat, karena keputusan ada di pengguna.
    """
    if hari_ini is None:
        hari_ini = _tanggal_pengguna(timezone_pengguna)

    akun_id = _pilih_akun(
        session, user_id=user_id, account_id=account_id, raw_input=raw_input
    )

    tipe = kandidat.type if kandidat.type in {"income", "expense"} else "unknown"
    amount = kandidat.amount_minor if kandidat.amount_minor and kandidat.amount_minor > 0 else 0
    occurred_at = kandidat.occurred_at or datetime.combine(hari_ini, time.min)

    # Kategori dari kandidat dicek ulang: kalau bukan milik pengguna (atau
    # sudah diarsipkan), kategorinya dianggap belum pasti dan jadi pertanyaan.
    kategori_id = kandidat.category_id
    if kategori_id is not None:
        kategori = category_repository.get_category(
            session, user_id=user_id, category_id=kategori_id
        )
        if kategori is None or kategori.is_archived:
            kategori_id = None

    try:
        _, waktu_utc = transaction_service.hitung_waktu_transaksi(occurred_at, timezone_pengguna)
    except transaction_service.TransactionError as exc:
        raise ClarificationError(exc.message) from exc

    # --- Peringatan duplikat (bukan penolakan) ---
    duplikat = duplicate_service.warning_duplikat(
        session,
        user_id=user_id,
        amount_minor=amount,
        tipe=tipe,
        occurred_at_utc=waktu_utc,
    )

    # --- Pertanyaan klarifikasi ---
    pembanding = rata_rata_transaksi_sejenis(
        session, user_id=user_id, tipe=kandidat.type, hari_ini=hari_ini
    )
    kategori_pilihan = pilihan_kategori(session, user_id=user_id, tipe=kandidat.type)

    pertanyaan_dasar = pertanyaan_untuk(
        tipe=kandidat.type,
        amount_minor=amount,
        kategori_terpilih=kategori_id is not None,
        tanggal_ada=bool(kandidat.date_text),
        tanggal_bisa_diuraikan=(kandidat.occurred_at is not None or not kandidat.date_text),
        jumlah_pembanding=pembanding,
        duplikat_terdeteksi=duplikat.has_duplicates,
        kategori_pilihan=kategori_pilihan,
    )
    daftar_pertanyaan = _gabung_pertanyaan(pertanyaan_dasar, pertanyaan)

    # --- Buat drafnya ---
    try:
        transaksi, _ = transaction_service.create_transaction(
            session,
            user_id=user_id,
            timezone_pengguna=timezone_pengguna,
            account_id=akun_id,
            category_id=kategori_id,
            tipe=tipe,
            amount_minor=amount,
            currency=kandidat.currency or "IDR",
            occurred_at=occurred_at,
            description=kandidat.description,
            merchant=kandidat.merchant,
            raw_input=raw_input,
            input_method=input_method,
            confirm=False,
            status=TransactionStatus.DRAFT,
            izinkan_tidak_lengkap=True,
            ip_address=ip_address,
        )
    except transaction_service.TransactionError as exc:
        raise ClarificationError(exc.message) from exc

    klarifikasi = buat_klarifikasi(session, transaksi=transaksi, pertanyaan=daftar_pertanyaan)

    return HasilDraf(transaksi=transaksi, klarifikasi=klarifikasi, duplikat=duplikat)


__all__ = [
    "FAKTOR_MENYUSUPKAN",
    "HARI_TAHAN_DRAF_DEFAULT",
    "PETA_FIELD_KLARIFIKASI",
    "RENTANG_PEMBANDING_HARI",
    "ClarificationError",
    "HasilDraf",
    "HasilKlarifikasi",
    "OpsiKlarifikasi",
    "PertanyaanKlarifikasi",
    "bersihkan_draf_telantar",
    "buat_draf",
    "buat_klarifikasi",
    "daftar_klarifikasi",
    "jawab_klarifikasi",
    "jawab_satu_klarifikasi",
    "pertanyaan_untuk",
    "pilihan_kategori",
    "rata_rata_transaksi_sejenis",
]

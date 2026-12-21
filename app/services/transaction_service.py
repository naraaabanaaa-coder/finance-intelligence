"""Aturan bisnis untuk transaksi keuangan.

Semua keputusan tentang transaksi ada di sini:

- validasi jumlah, jenis, tanggal, akun, dan kategori;
- alur status ``draft`` -> ``confirmed`` -> ``saved``;
- penanganan ``Idempotency-Key`` supaya klik ganda tidak membuat dua transaksi.

Perhitungan uang TIDAK ada di modul ini. Modul ini hanya memeriksa apakah
nilai yang diberikan masuk akal; penjumlahannya dilakukan modul lain.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ErrorCode
from app.models import AuditAction, Transaction, TransactionStatus, TransactionType
from app.models.base import utcnow
from app.repositories import (
    account_repository,
    audit_log_repository,
    category_repository,
    transaction_repository,
)
from app.services import money_parser

# Batas wajar jumlah transaksi: 1 triliun rupiah (satuan terkecil = 1).
# Sesuai ARCHITECTURE.md bagian 7.4. Di atas ini kemungkinan besar salah ketik.
# Nilainya diambil dari money_parser supaya ada satu sumber kebenaran.
BATAS_JUMLAH_MAKSIMAL = money_parser.BATAS_JUMLAH_MAKSIMAL

# Toleransi tanggal di masa depan. Sesuai ARCHITECTURE.md bagian 7.4, transaksi
# tidak boleh lebih dari 1 hari di masa depan (toleransi beda jam perangkat dan
# zona waktu).
TOLERANSI_MASA_DEPAN = timedelta(days=1)

# Panjang maksimum kunci idempotensi.
BATAS_KUNCI_IDEMPOTENSI = 64

# Zona waktu bawaan: WIB.
ZONA_WAKTU_DEFAULT = "Asia/Jakarta"

# Field yang boleh masuk ke audit_log. Teks bebas (deskripsi, merchant,
# raw_input) sengaja TIDAK dicatat: audit_log bukan tempat data pribadi.
FIELD_AUDIT = ("amount_minor", "type", "status", "account_id", "category_id", "occurred_at")


class TransactionError(Exception):
    """Kegagalan aturan bisnis transaksi, dengan pesan aman untuk pengguna."""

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


def _not_found(pesan: str) -> TransactionError:
    """Data tidak ditemukan (atau milik orang lain).

    Pesannya sama untuk dua keadaan itu, supaya id milik pengguna lain tidak
    bisa ditebak.
    """
    return TransactionError(pesan, code=ErrorCode.NOT_FOUND, status_code=404)


def _konflik(pesan: str) -> TransactionError:
    """Gangguan karena bentrok dengan data yang sudah ada."""
    return TransactionError(pesan, code=ErrorCode.CONFLICT, status_code=409)


# ---------------------------------------------------------------------------
# Pemeriksaan nilai
# ---------------------------------------------------------------------------


def _periksa_jumlah(amount_minor: int) -> None:
    """Pastikan jumlah transaksi masuk akal.

    Dua aturan: harus lebih dari nol, dan tidak melebihi batas wajar.
    """
    if amount_minor <= 0:
        raise TransactionError("Jumlah transaksi harus lebih dari nol.")
    if amount_minor > BATAS_JUMLAH_MAKSIMAL:
        raise TransactionError(
            "Jumlah transaksi melebihi batas wajar (maksimal Rp 1 triliun). "
            "Mohon periksa kembali jumlahnya."
        )


def _zona_waktu(nama: str) -> ZoneInfo:
    """Ambil zona waktu dari namanya.

    Kalau namanya tidak dikenal, TransactionError dengan pesan bahasa Indonesia
    dilempar — bukan error teknis.
    """
    try:
        return ZoneInfo(nama)
    except (ZoneInfoNotFoundError, ValueError, KeyError) as exc:
        raise TransactionError(
            f"Zona waktu '{nama}' tidak dikenal. Mohon gunakan zona waktu yang tersedia."
        ) from exc


def _hitung_waktu(occurred_at: datetime, nama_zona: str) -> tuple[datetime, datetime]:
    """Ubah waktu transaksi menjadi waktu lokal dan waktu UTC.

    Waktu lokal disimpan apa adanya (jam dinding di zona waktu pengguna), dan
    waktu UTC dihitung dari timezone itu supaya perbandingan antar zona waktu
    selalu benar.
    """
    zona = _zona_waktu(nama_zona)

    if occurred_at.tzinfo is None:
        # Klien mengirim waktu lokal tanpa info zona waktu: anggap sudah zona
        # waktu pengguna.
        lokal = occurred_at.replace(tzinfo=zona)
    else:
        lokal = occurred_at.astimezone(zona)

    utc = lokal.astimezone(UTC)

    if utc > utcnow() + TOLERANSI_MASA_DEPAN:
        raise TransactionError(
            "Tanggal transaksi tidak boleh lebih dari 1 hari di masa depan. "
            "Mohon periksa kembali tanggalnya."
        )

    # Disimpan tanpa info zona waktu: isinya sudah pasti jam dinding lokal
    # (kolom ``timezone`` yang menyimpan zona waktunya).
    return lokal.replace(tzinfo=None), utc.replace(tzinfo=None)


def hitung_waktu_transaksi(occurred_at: datetime, nama_zona: str) -> tuple[datetime, datetime]:
    """Ubah waktu transaksi menjadi (waktu lokal, waktu UTC).

    Dibuka sebagai fungsi publik karena modul lain (misalnya
    ``clarification_service``) juga perlu menyimpan waktu transaksi dengan
    aturan yang sama.
    """
    return _hitung_waktu(occurred_at, nama_zona)


def _periksa_akun(session: Session, *, user_id: str, account_id: str) -> None:
    """Pastikan akun milik pengguna dan belum diarsipkan."""
    akun = account_repository.get_account(session, user_id=user_id, account_id=account_id)
    if akun is None:
        raise _not_found("Akun tidak ditemukan.")
    if akun.is_archived:
        raise _konflik("Akun ini sudah diarsipkan, jadi tidak bisa dipakai untuk transaksi baru.")


def _periksa_kategori(
    session: Session, *, user_id: str, category_id: str | None, tipe: str
) -> None:
    """Pastikan kategori milik pengguna dan jenisnya cocok.

    Kategori boleh kosong (transaksi masih draft), tapi kalau diisi harus benar.
    """
    if category_id is None:
        return

    kategori = category_repository.get_category(session, user_id=user_id, category_id=category_id)
    if kategori is None:
        raise _not_found("Kategori tidak ditemukan.")
    if tipe not in TransactionType.ALL:
        # Jenis transaksinya belum diketahui (draf yang masih perlu
        # klarifikasi). Kategorinya sudah dipastikan milik pengguna; kecocokan
        # jenisnya diperiksa lagi saat pengguna menjawab jenis transaksi.
        return
    if kategori.kind != tipe:
        raise TransactionError(
            "Kategori harus cocok dengan jenis transaksi (pemasukan atau pengeluaran)."
        )


# ---------------------------------------------------------------------------
# Idempotensi
# ---------------------------------------------------------------------------


def _sidik_jari(payload: dict[str, Any]) -> str:
    """Buat sidik jari isi permintaan (hash SHA-256).

    Dipakai untuk membandingkan: kunci idempotensi yang sama dengan isi yang
    sama → transaksi yang sama; isi berbeda → ditolak.
    """
    teks = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(teks.encode("utf-8")).hexdigest()


def _rapikan_kunci(kunci: str | None) -> str | None:
    """Bersihkan dan periksa panjang kunci idempotensi."""
    if kunci is None:
        return None
    bersih = kunci.strip()
    if not bersih:
        return None
    if len(bersih) > BATAS_KUNCI_IDEMPOTENSI:
        raise TransactionError(
            f"Kunci idempotensi terlalu panjang (maksimal {BATAS_KUNCI_IDEMPOTENSI} karakter)."
        )
    return bersih


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------


def _catat_audit(
    session: Session,
    *,
    user_id: str,
    transaksi: Transaction,
    action: str,
    sebelum: dict[str, Any] | None = None,
    sesudah: dict[str, Any] | None = None,
    ip_address: str | None = None,
) -> None:
    """Catat perubahan transaksi ke ``audit_log``."""
    perubahan: dict[str, Any] = {}
    for field in FIELD_AUDIT:
        nilai_sebelum = (sebelum or {}).get(field)
        nilai_sesudah = (sesudah or {}).get(field)
        if nilai_sebelum != nilai_sesudah:
            perubahan[field] = {"sebelum": nilai_sebelum, "sesudah": nilai_sesudah}

    audit_log_repository.add_audit_log(
        session,
        user_id=user_id,
        entity="transactions",
        entity_id=transaksi.id,
        action=action,
        changes=perubahan,
        ip_address=ip_address,
    )


def _nilai_audit(transaksi: Transaction) -> dict[str, Any]:
    """Kumpulkan field transaksi yang boleh masuk audit_log."""
    return {field: getattr(transaksi, field) for field in FIELD_AUDIT}


# ---------------------------------------------------------------------------
# Operasi transaksi
# ---------------------------------------------------------------------------


def create_transaction(
    session: Session,
    *,
    user_id: str,
    timezone_pengguna: str = ZONA_WAKTU_DEFAULT,
    account_id: str,
    category_id: str | None,
    tipe: str,
    amount_minor: int,
    currency: str = "IDR",
    occurred_at: datetime,
    timezone: str | None = None,
    description: str | None = None,
    merchant: str | None = None,
    raw_input: str | None = None,
    input_method: str = "manual",
    confirm: bool = False,
    idempotency_key: str | None = None,
    ip_address: str | None = None,
    status: str | None = None,
    izinkan_tidak_lengkap: bool = False,
) -> tuple[Transaction, bool]:
    """Buat transaksi milik pengguna.

    Mengembalikan (transaksi, dibuat_baru). ``dibuat_baru`` False berarti
    permintaan ini adalah pengulangan dengan kunci idempotensi yang sama, jadi
    transaksi yang sudah ada dikembalikan tanpa membuat yang baru.

    ``status`` dipakai untuk transaksi yang perlu klarifikasi
    (``needs_clarification``). ``izinkan_tidak_lengkap`` dipakai untuk draf
    seperti itu: jawabannya belum tahu semua, jadi jumlah boleh 0 dan jenis
    boleh ``unknown``. Draf semacam itu **tidak pernah** dihitung di
    dashboard, analisis, atau prediksi — hanya transaksi ``saved`` yang
    dihitung.
    """
    if not izinkan_tidak_lengkap:
        _periksa_jumlah(amount_minor)

    nama_zona = (timezone or timezone_pengguna or ZONA_WAKTU_DEFAULT).strip()
    waktu_lokal, waktu_utc = _hitung_waktu(occurred_at, nama_zona)

    _periksa_akun(session, user_id=user_id, account_id=account_id)
    _periksa_kategori(session, user_id=user_id, category_id=category_id, tipe=tipe)

    kunci = _rapikan_kunci(idempotency_key)
    sidik_jari = _sidik_jari(
        {
            "account_id": account_id,
            "category_id": category_id,
            "type": tipe,
            "amount_minor": amount_minor,
            "currency": currency,
            "occurred_at_utc": waktu_utc.isoformat(),
            "timezone": nama_zona,
            "description": description,
            "merchant": merchant,
            "raw_input": raw_input,
            "input_method": input_method,
            "confirm": confirm,
        }
    )

    if kunci is not None:
        ada = transaction_repository.get_transaction_by_idempotency_key(
            session, user_id=user_id, idempotency_key=kunci
        )
        if ada is not None:
            if ada.idempotency_fingerprint == sidik_jari:
                # Permintaan yang sama persis: transaksi yang sama, tanpa error.
                return ada, False
            raise _konflik(
                "Kunci idempotensi ini sudah dipakai untuk permintaan dengan isi yang berbeda."
            )

    if status is None:
        status = TransactionStatus.SAVED if confirm else TransactionStatus.DRAFT
    elif status not in TransactionStatus.ALL:
        raise TransactionError("Status transaksi tidak dikenal.")

    try:
        transaksi = transaction_repository.create_transaction(
            session,
            data={
                "user_id": user_id,
                "account_id": account_id,
                "category_id": category_id,
                "type": tipe,
                "amount_minor": amount_minor,
                "currency": currency.upper(),
                "occurred_at": waktu_lokal,
                "occurred_at_utc": waktu_utc,
                "timezone": nama_zona,
                "description": description,
                "merchant": merchant,
                "raw_input": raw_input,
                "input_method": input_method,
                "status": status,
                "confirmed_at": utcnow() if confirm else None,
                "idempotency_key": kunci,
                "idempotency_fingerprint": sidik_jari if kunci is not None else None,
            },
        )
    except IntegrityError as exc:
        session.rollback()
        if kunci is not None:
            ada = transaction_repository.get_transaction_by_idempotency_key(
                session, user_id=user_id, idempotency_key=kunci
            )
            if ada is not None:
                if ada.idempotency_fingerprint == sidik_jari:
                    return ada, False
                raise _konflik(
                    "Kunci idempotensi ini sudah dipakai untuk permintaan dengan isi yang berbeda."
                ) from exc
        raise _konflik("Transaksi ini bentrok dengan data yang sudah ada.") from exc

    _catat_audit(
        session,
        user_id=user_id,
        transaksi=transaksi,
        action=AuditAction.CREATE,
        sesudah=_nilai_audit(transaksi),
        ip_address=ip_address,
    )

    return transaksi, True


def list_transactions(
    session: Session,
    *,
    user_id: str,
    tanggal_dari: date | None = None,
    tanggal_sampai: date | None = None,
    tipe: str | None = None,
    category_id: str | None = None,
    account_id: str | None = None,
    status: str | None = None,
    pencarian: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[Transaction], int]:
    """Daftar transaksi milik pengguna, beserta jumlah totalnya."""
    if tipe is not None and tipe not in TransactionType.ALL:
        raise TransactionError("Jenis transaksi harus 'income' atau 'expense'.")
    if status is not None and status not in TransactionStatus.ALL:
        raise TransactionError("Status transaksi tidak dikenal.")

    transaksi = transaction_repository.list_transactions(
        session,
        user_id=user_id,
        tanggal_dari=tanggal_dari,
        tanggal_sampai=tanggal_sampai,
        tipe=tipe,
        category_id=category_id,
        account_id=account_id,
        status=status,
        pencarian=pencarian,
        limit=limit,
        offset=offset,
    )
    total = transaction_repository.count_transactions(
        session,
        user_id=user_id,
        tanggal_dari=tanggal_dari,
        tanggal_sampai=tanggal_sampai,
        tipe=tipe,
        category_id=category_id,
        account_id=account_id,
        status=status,
        pencarian=pencarian,
    )
    return transaksi, total


def get_transaction(session: Session, *, user_id: str, transaction_id: str) -> Transaction:
    """Ambil satu transaksi milik pengguna."""
    transaksi = transaction_repository.get_transaction(
        session, user_id=user_id, transaction_id=transaction_id
    )
    if transaksi is None:
        raise _not_found("Transaksi tidak ditemukan.")
    return transaksi


def update_transaction(
    session: Session,
    *,
    user_id: str,
    transaction_id: str,
    timezone_pengguna: str = ZONA_WAKTU_DEFAULT,
    account_id: str | None = None,
    category_id: str | None = None,
    tipe: str | None = None,
    amount_minor: int | None = None,
    occurred_at: datetime | None = None,
    timezone: str | None = None,
    description: str | None = None,
    merchant: str | None = None,
    ip_address: str | None = None,
) -> Transaction:
    """Ubah transaksi milik pengguna.

    Status transaksi tidak diubah: transaksi yang masih draft tetap draft,
    transaksi tersimpan tetap tersimpan. Yang berubah hanya isinya, dan
    isinya divalidasi ulang.
    """
    transaksi = get_transaction(session, user_id=user_id, transaction_id=transaction_id)
    sebelum = _nilai_audit(transaksi)

    perubahan: dict[str, Any] = {}

    tipe_baru = tipe if tipe is not None else transaksi.type

    if amount_minor is not None:
        _periksa_jumlah(amount_minor)
        perubahan["amount_minor"] = amount_minor

    if account_id is not None and account_id != transaksi.account_id:
        _periksa_akun(session, user_id=user_id, account_id=account_id)
        perubahan["account_id"] = account_id

    # Kategori yang berlaku setelah perubahan. Kalau kategorinya tidak dikirim,
    # kategori lama yang dipakai — dan jenisnya harus tetap cocok.
    kategori_efektif = category_id if category_id is not None else transaksi.category_id
    if kategori_efektif != transaksi.category_id or (tipe is not None and tipe != transaksi.type):
        _periksa_kategori(session, user_id=user_id, category_id=kategori_efektif, tipe=tipe_baru)
        if kategori_efektif != transaksi.category_id:
            perubahan["category_id"] = kategori_efektif

    if tipe is not None and tipe != transaksi.type:
        perubahan["type"] = tipe

    if occurred_at is not None:
        nama_zona = (timezone or transaksi.timezone or timezone_pengguna).strip()
        waktu_lokal, waktu_utc = _hitung_waktu(occurred_at, nama_zona)
        perubahan["occurred_at"] = waktu_lokal
        perubahan["occurred_at_utc"] = waktu_utc
        perubahan["timezone"] = nama_zona

    if description is not None:
        perubahan["description"] = description
    if merchant is not None:
        perubahan["merchant"] = merchant

    if perubahan:
        transaksi = transaction_repository.update_transaction(session, transaksi, data=perubahan)
        _catat_audit(
            session,
            user_id=user_id,
            transaksi=transaksi,
            action=AuditAction.UPDATE,
            sebelum=sebelum,
            sesudah=_nilai_audit(transaksi),
            ip_address=ip_address,
        )

    return transaksi


def confirm_transaction(
    session: Session,
    *,
    user_id: str,
    transaction_id: str,
    save: bool = True,
    ip_address: str | None = None,
) -> Transaction:
    """Konfirmasi transaksi yang masih draft.

    Dengan ``save=True`` (bawaan) transaksi langsung berstatus ``saved`` dan
    mulai dihitung di dashboard. Dengan ``save=False`` statusnya ``confirmed``
    — sudah disetujui pengguna, tapi belum dihitung sampai disimpan.
    """
    transaksi = get_transaction(session, user_id=user_id, transaction_id=transaction_id)
    sebelum = _nilai_audit(transaksi)

    if transaksi.status == TransactionStatus.SAVED:
        raise _konflik("Transaksi ini sudah tersimpan.")

    if transaksi.status == TransactionStatus.NEEDS_CLARIFICATION:
        raise _konflik("Transaksi ini masih perlu dijawab lebih dulu sebelum bisa disimpan.")

    if any(not item.is_answered for item in transaksi.clarifications):
        # Masih ada pertanyaan klarifikasi yang belum dijawab. Satu transaksi
        # tidak boleh tersimpan tanpa jawaban pengguna.
        raise _konflik("Transaksi ini masih perlu dijawab lebih dulu sebelum bisa disimpan.")

    # Validasi ulang: kalau datanya sudah tidak masuk akal, jangan disimpan.
    _periksa_jumlah(transaksi.amount_minor)
    if transaksi.type not in TransactionType.ALL:
        raise _konflik("Jenis transaksi belum diisi. Mohon jawab pertanyaan klarifikasinya dulu.")
    _periksa_akun(session, user_id=user_id, account_id=transaksi.account_id)
    _periksa_kategori(
        session,
        user_id=user_id,
        category_id=transaksi.category_id,
        tipe=transaksi.type,
    )

    status_baru = TransactionStatus.SAVED if save else TransactionStatus.CONFIRMED

    transaksi = transaction_repository.update_transaction(
        session,
        transaksi,
        data={"status": status_baru, "confirmed_at": utcnow()},
    )

    _catat_audit(
        session,
        user_id=user_id,
        transaksi=transaksi,
        action=AuditAction.UPDATE,
        sebelum=sebelum,
        sesudah=_nilai_audit(transaksi),
        ip_address=ip_address,
    )

    return transaksi


def delete_transaction(
    session: Session,
    *,
    user_id: str,
    transaction_id: str,
    ip_address: str | None = None,
) -> None:
    """Hapus transaksi milik pengguna."""
    transaksi = get_transaction(session, user_id=user_id, transaction_id=transaction_id)

    _catat_audit(
        session,
        user_id=user_id,
        transaksi=transaksi,
        action=AuditAction.DELETE,
        sebelum=_nilai_audit(transaksi),
        ip_address=ip_address,
    )

    transaction_repository.delete_transaction(session, transaksi)

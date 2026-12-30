"""Aturan bisnis untuk akun (wadah uang).

Semua perhitungan uang di sini memakai ``Decimal``, bukan ``float``.
"""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ErrorCode
from app.models import Account
from app.repositories import account_repository
from app.schemas.account import ACCOUNT_TYPE_LABELS_ID, AccountType


class AccountError(Exception):
    """Kegagalan aturan bisnis akun, dengan pesan aman untuk pengguna."""

    def __init__(
        self, message: str, *, code: ErrorCode = ErrorCode.VALIDATION_ERROR, status_code: int = 422
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code


def _not_found() -> AccountError:
    """Akun tidak ditemukan (atau milik orang lain).

    Pesannya sama untuk dua keadaan itu. Kalau berbeda, pengguna lain bisa
    menebak id akun yang ada dengan mencoba-coba.
    """
    return AccountError(
        "Akun tidak ditemukan.",
        code=ErrorCode.NOT_FOUND,
        status_code=404,
    )


def list_accounts(
    session: Session,
    *,
    user_id: str,
    include_archived: bool = False,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[Account], int]:
    """Daftar akun milik pengguna, beserta jumlah totalnya."""
    akun = account_repository.list_accounts(
        session,
        user_id=user_id,
        include_archived=include_archived,
        limit=limit,
        offset=offset,
    )
    total = account_repository.count_accounts(
        session, user_id=user_id, include_archived=include_archived
    )
    return akun, total


def get_account(session: Session, *, user_id: str, account_id: str) -> Account:
    """Ambil satu akun milik pengguna.

    Melempar ``AccountError`` dengan kode NOT_FOUND kalau akun tidak ada ATAU
    milik pengguna lain. Keduanya sengaja disamakan.
    """
    akun = account_repository.get_account(session, user_id=user_id, account_id=account_id)
    if akun is None:
        raise _not_found()
    return akun


def create_account(
    session: Session,
    *,
    user_id: str,
    name: str,
    account_type: str = "cash",
    currency: str = "IDR",
    opening_balance_minor: int = 0,
    icon: str | None = None,
    color: str | None = None,
    description: str | None = None,
) -> Account:
    """Buat akun/kantong baru.

    Nama akun harus unik dalam satu pengguna. Keunikan ini juga dijamin
    database lewat batasan UNIQUE, tapi di sini dicek lebih dulu supaya
    pesannya ramah dan tidak relies on database error.
    """
    nama_bersih = name.strip()
    if not nama_bersih:
        raise AccountError("Nama akun tidak boleh kosong.")

    if (
        account_repository.get_account_by_name(session, user_id=user_id, name=nama_bersih)
        is not None
    ):
        raise AccountError(
            f"Sudah ada akun bernama '{nama_bersih}'. Mohon pakai nama lain.",
            code=ErrorCode.CONFLICT,
            status_code=409,
        )

    icon_bersih = icon.strip() if icon is not None and icon.strip() else None
    color_bersih = color.strip().upper() if color is not None and color.strip() else None
    desc_bersih = description.strip() if description is not None and description.strip() else None

    try:
        return account_repository.create_account(
            session,
            user_id=user_id,
            name=nama_bersih,
            account_type=account_type,
            currency=currency,
            opening_balance_minor=opening_balance_minor,
            icon=icon_bersih,
            color=color_bersih,
            description=desc_bersih,
        )
    except IntegrityError as exc:
        # Jaring pengaman: kalau ada akun lain yang dibuat bersamaan, database
        # yang menolak. Pesannya tetap sama supaya konsisten.
        session.rollback()
        raise AccountError(
            f"Sudah ada akun bernama '{nama_bersih}'. Mohon pakai nama lain.",
            code=ErrorCode.CONFLICT,
            status_code=409,
        ) from exc


def update_account(
    session: Session,
    *,
    user_id: str,
    account_id: str,
    name: str | None = None,
    account_type: str | None = None,
    opening_balance_minor: int | None = None,
    icon: str | None = None,
    update_icon: bool = False,
    color: str | None = None,
    update_color: bool = False,
    description: str | None = None,
    update_description: bool = False,
) -> Account:
    """Ubah akun/kantong milik pengguna."""
    akun = get_account(session, user_id=user_id, account_id=account_id)

    if name is not None:
        nama_bersih = name.strip()
        if not nama_bersih:
            raise AccountError("Nama akun tidak boleh kosong.")

        bentrok = account_repository.get_account_by_name(session, user_id=user_id, name=nama_bersih)
        # Boleh kalau yang bentrok adalah akun itu sendiri (nama tidak diubah).
        if bentrok is not None and bentrok.id != akun.id:
            raise AccountError(
                f"Sudah ada akun bernama '{nama_bersih}'. Mohon pakai nama lain.",
                code=ErrorCode.CONFLICT,
                status_code=409,
            )
        name = nama_bersih

    icon_bersih = icon.strip() if icon is not None and icon.strip() else None
    color_bersih = color.strip().upper() if color is not None and color.strip() else None
    desc_bersih = description.strip() if description is not None and description.strip() else None

    try:
        return account_repository.update_account(
            session,
            akun,
            name=name,
            account_type=account_type,
            opening_balance_minor=opening_balance_minor,
            icon=icon_bersih,
            update_icon=update_icon,
            color=color_bersih,
            update_color=update_color,
            description=desc_bersih,
            update_description=update_description,
        )
    except IntegrityError as exc:
        session.rollback()
        raise AccountError(
            "Perubahan itu bentrok dengan akun lain. Mohon periksa lagi.",
            code=ErrorCode.CONFLICT,
            status_code=409,
        ) from exc


def archive_account(session: Session, *, user_id: str, account_id: str) -> Account:
    """Arsipkan akun milik pengguna.

    Akun yang sudah diarsipkan tidak bisa diarsipkan lagi (tidak apa-apa —
    idempoten), dan transaksinya tetap ada serta tetap terhitung.
    """
    akun = get_account(session, user_id=user_id, account_id=account_id)
    return account_repository.archive_account(session, akun)


def unarchive_account(session: Session, *, user_id: str, account_id: str) -> Account:
    """Kembalikan akun dari arsip."""
    akun = get_account(session, user_id=user_id, account_id=account_id)
    return account_repository.unarchive_account(session, akun)


def calculate_balance(session: Session, *, account: Account) -> int:
    """Hitung saldo akun saat ini.

    Saldo = saldo awal + total pemasukan tersimpan - total pengeluaran tersimpan.

    PENTING: saldo TIDAK disimpan di database. Selalu dihitung ulang, supaya
    tidak pernah tidak sinkron dengan transaksinya.

    Perhitungan memakai ``Decimal`` supaya tidak ada galat pembulatan, lalu
    dikembalikan sebagai bilangan bulat (satuan terkecil mata uang).
    """
    total_pemasukan, total_pengeluaran = account_repository.sum_saved_transactions(
        session, account_id=account.id
    )

    saldo = (
        Decimal(account.opening_balance_minor)
        + Decimal(total_pemasukan)
        - Decimal(total_pengeluaran)
    )
    return int(saldo)


def type_label(account_type: str) -> str:
    """Terjemahkan jenis akun ke bahasa Indonesia."""
    try:
        return ACCOUNT_TYPE_LABELS_ID[AccountType(account_type)]
    except ValueError:
        return "Lain-lain"

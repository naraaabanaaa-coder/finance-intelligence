"""Akses database untuk tabel ``accounts``.

Aturan proyek: hanya lapisan ini yang boleh menyentuh database.
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Account, AccountTransfer, Transaction, TransactionStatus


def list_accounts(
    session: Session,
    *,
    user_id: str,
    include_archived: bool = False,
    limit: int = 50,
    offset: int = 0,
) -> list[Account]:
    """Daftar akun milik satu pengguna.

    Akun yang diarsipkan disembunyikan kecuali ``include_archived=True``.
    """
    stmt = select(Account).where(Account.user_id == user_id)

    if not include_archived:
        stmt = stmt.where(Account.is_archived.is_(False))

    stmt = stmt.order_by(Account.created_at.asc()).limit(limit).offset(offset)
    return list(session.scalars(stmt))


def count_accounts(session: Session, *, user_id: str, include_archived: bool = False) -> int:
    """Hitung jumlah akun milik satu pengguna."""
    stmt = select(func.count()).select_from(Account).where(Account.user_id == user_id)

    if not include_archived:
        stmt = stmt.where(Account.is_archived.is_(False))

    return session.scalar(stmt) or 0


def get_account(session: Session, *, user_id: str, account_id: str) -> Account | None:
    """Ambil satu akun milik pengguna tertentu.

    MEMBATASANNYA HANYA MILIK `user_id` INI ADALAH PEMERIKSAAN KEPEMILIKAN.
    Tanpa filter `user_id`, pengguna A bisa membaca akun pengguna B hanya
    dengan menebak id. Semua akses akun wajib lewat fungsi ini.
    """
    stmt = select(Account).where(Account.id == account_id, Account.user_id == user_id)
    return session.scalars(stmt).first()


def get_account_by_name(session: Session, *, user_id: str, name: str) -> Account | None:
    """Ambil akun berdasarkan nama milik satu pengguna."""
    stmt = select(Account).where(Account.user_id == user_id, Account.name == name)
    return session.scalars(stmt).first()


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
    """Buat akun/kantong baru."""
    account = Account(
        user_id=user_id,
        name=name,
        type=account_type,
        currency=currency.upper(),
        opening_balance_minor=opening_balance_minor,
        icon=icon,
        color=color,
        description=description,
    )
    session.add(account)
    session.flush()
    return account


def update_account(
    session: Session,
    account: Account,
    *,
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
    """Ubah akun/kantong. Kolom opsional yang tidak ditandai tidak diubah."""
    if name is not None:
        account.name = name
    if account_type is not None:
        account.type = account_type
    if opening_balance_minor is not None:
        account.opening_balance_minor = opening_balance_minor
    if update_icon:
        account.icon = icon
    if update_color:
        account.color = color
    if update_description:
        account.description = description
    session.flush()
    return account


def archive_account(session: Session, account: Account) -> Account:
    """Arsipkan akun.

    Akun tidak dihapus, karena transaksi lamanya masih perlu merujuknya.
    Akun yang diarsipkan disembunyikan dari daftar aktif, tapi datanya tetap
    ada dan transaksinya tetap dihitung.
    """
    account.is_archived = True
    session.flush()
    return account


def unarchive_account(session: Session, account: Account) -> Account:
    """Kembalikan akun dari arsip."""
    account.is_archived = False
    session.flush()
    return account


def count_transactions(session: Session, *, account_id: str) -> int:
    """Hitung jumlah transaksi yang merujuk akun ini."""
    stmt = select(func.count()).select_from(Transaction).where(Transaction.account_id == account_id)
    return session.scalar(stmt) or 0


def sum_saved_transactions(session: Session, *, account_id: str) -> tuple[int, int]:
    """Jumlahkan transaksi tersimpan milik akun.

    Mengembalikan (total_pemasukan, total_pengeluaran) dalam satuan terkecil.

    Hanya transaksi berstatus ``saved`` yang dihitung — transaksi yang masih
    draft atau menunggu klarifikasi belum boleh memengaruhi saldo.
    """
    stmt = select(func.coalesce(func.sum(Transaction.amount_minor), 0)).where(
        Transaction.account_id == account_id,
        Transaction.status == TransactionStatus.SAVED,
        Transaction.type == "income",
    )
    total_pemasukan = session.scalar(stmt) or 0

    stmt_expend = select(func.coalesce(func.sum(Transaction.amount_minor), 0)).where(
        Transaction.account_id == account_id,
        Transaction.status == TransactionStatus.SAVED,
        Transaction.type == "expense",
    )
    total_pengeluaran = session.scalar(stmt_expend) or 0

    return int(total_pemasukan), int(total_pengeluaran)


def sum_transfers(session: Session, *, account_id: str) -> tuple[int, int]:
    """Jumlahkan perpindahan antar-kantong untuk akun ini.

    Mengembalikan ``(transfer_masuk, transfer_keluar)`` dalam satuan terkecil.
    """
    stmt_in = select(func.coalesce(func.sum(AccountTransfer.amount_minor), 0)).where(
        AccountTransfer.to_account_id == account_id
    )
    stmt_out = select(func.coalesce(func.sum(AccountTransfer.amount_minor), 0)).where(
        AccountTransfer.from_account_id == account_id
    )
    return int(session.scalar(stmt_in) or 0), int(session.scalar(stmt_out) or 0)

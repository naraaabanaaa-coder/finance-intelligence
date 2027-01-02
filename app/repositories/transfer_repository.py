"""Akses database untuk tabel ``account_transfers``."""

from __future__ import annotations

from datetime import date, datetime, time
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models import AccountTransfer


def _batas_tanggal(tanggal: date, akhir_hari: bool) -> datetime:
    return datetime.combine(tanggal, time.max if akhir_hari else time.min)


def list_transfers(
    session: Session,
    *,
    user_id: str,
    account_id: str | None = None,
    transfer_type: str | None = None,
    tanggal_dari: date | None = None,
    tanggal_sampai: date | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[AccountTransfer]:
    """Daftar transfer antar-kantong milik pengguna, terbaru lebih dulu."""
    stmt = (
        select(AccountTransfer)
        .where(AccountTransfer.user_id == user_id)
        .options(
            selectinload(AccountTransfer.from_account),
            selectinload(AccountTransfer.to_account),
        )
    )
    if account_id is not None:
        stmt = stmt.where(
            or_(
                AccountTransfer.from_account_id == account_id,
                AccountTransfer.to_account_id == account_id,
            )
        )
    if transfer_type is not None:
        stmt = stmt.where(AccountTransfer.transfer_type == transfer_type)
    if tanggal_dari is not None:
        stmt = stmt.where(AccountTransfer.occurred_at >= _batas_tanggal(tanggal_dari, False))
    if tanggal_sampai is not None:
        stmt = stmt.where(AccountTransfer.occurred_at <= _batas_tanggal(tanggal_sampai, True))

    stmt = (
        stmt.order_by(
            AccountTransfer.occurred_at.desc(),
            AccountTransfer.created_at.desc(),
            AccountTransfer.id.desc(),
        )
        .limit(limit)
        .offset(offset)
    )
    return list(session.scalars(stmt))


def count_transfers(
    session: Session,
    *,
    user_id: str,
    account_id: str | None = None,
    transfer_type: str | None = None,
    tanggal_dari: date | None = None,
    tanggal_sampai: date | None = None,
) -> int:
    """Hitung jumlah transfer antar-kantong milik pengguna."""
    stmt = (
        select(func.count())
        .select_from(AccountTransfer)
        .where(AccountTransfer.user_id == user_id)
    )
    if account_id is not None:
        stmt = stmt.where(
            or_(
                AccountTransfer.from_account_id == account_id,
                AccountTransfer.to_account_id == account_id,
            )
        )
    if transfer_type is not None:
        stmt = stmt.where(AccountTransfer.transfer_type == transfer_type)
    if tanggal_dari is not None:
        stmt = stmt.where(AccountTransfer.occurred_at >= _batas_tanggal(tanggal_dari, False))
    if tanggal_sampai is not None:
        stmt = stmt.where(AccountTransfer.occurred_at <= _batas_tanggal(tanggal_sampai, True))

    return session.scalar(stmt) or 0


def get_transfer(
    session: Session, *, user_id: str, transfer_id: str
) -> AccountTransfer | None:
    """Ambil satu transfer milik pengguna (dengan pemeriksaan kepemilikan)."""
    stmt = (
        select(AccountTransfer)
        .where(AccountTransfer.id == transfer_id, AccountTransfer.user_id == user_id)
        .options(
            selectinload(AccountTransfer.from_account),
            selectinload(AccountTransfer.to_account),
        )
    )
    return session.scalars(stmt).first()


def create_transfer(session: Session, *, data: dict[str, Any]) -> AccountTransfer:
    """Buat catatan transfer antar-kantong."""
    transfer = AccountTransfer(**data)
    session.add(transfer)
    session.flush()
    return transfer


def update_transfer(
    session: Session, transfer: AccountTransfer, *, data: dict[str, Any]
) -> AccountTransfer:
    """Ubah catatan transfer antar-kantong."""
    for nama, nilai in data.items():
        setattr(transfer, nama, nilai)
    session.flush()
    return transfer


def delete_transfer(session: Session, transfer: AccountTransfer) -> None:
    """Hapus catatan transfer antar-kantong."""
    session.delete(transfer)
    session.flush()


def sum_transfers_for_account(session: Session, *, account_id: str) -> tuple[int, int]:
    """Kembalikan ``(total_masuk, total_keluar)`` transfer untuk satu kantong."""
    stmt_in = select(func.coalesce(func.sum(AccountTransfer.amount_minor), 0)).where(
        AccountTransfer.to_account_id == account_id
    )
    stmt_out = select(func.coalesce(func.sum(AccountTransfer.amount_minor), 0)).where(
        AccountTransfer.from_account_id == account_id
    )
    return int(session.scalar(stmt_in) or 0), int(session.scalar(stmt_out) or 0)

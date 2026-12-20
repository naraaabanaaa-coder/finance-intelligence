"""Akses database untuk tabel ``transactions``.

Aturan proyek: hanya lapisan ini yang boleh menyentuh database.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import Transaction, TransactionStatus


def _batas_tanggal(tanggal: date, akhir_hari: bool) -> datetime:
    """Ubah tanggal menjadi batas waktu lokal.

    Batas bawah (``from``) berarti 00:00:00, batas atas (``to``) berarti
    23:59:59 — jadi transaksi pada hari ``to`` ikut terhitung.
    """
    return datetime.combine(tanggal, time.max if akhir_hari else time.min)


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
) -> list[Transaction]:
    """Daftar transaksi milik satu pengguna, dengan filter dan paginasi."""
    stmt = select(Transaction).where(Transaction.user_id == user_id)

    if tanggal_dari is not None:
        stmt = stmt.where(Transaction.occurred_at >= _batas_tanggal(tanggal_dari, False))
    if tanggal_sampai is not None:
        stmt = stmt.where(Transaction.occurred_at <= _batas_tanggal(tanggal_sampai, True))
    if tipe is not None:
        stmt = stmt.where(Transaction.type == tipe)
    if category_id is not None:
        stmt = stmt.where(Transaction.category_id == category_id)
    if account_id is not None:
        stmt = stmt.where(Transaction.account_id == account_id)
    if status is not None:
        stmt = stmt.where(Transaction.status == status)

    if pencarian:
        pola = f"%{pencarian.strip()}%"
        stmt = stmt.where(
            or_(
                Transaction.description.like(pola),
                Transaction.merchant.like(pola),
                Transaction.raw_input.like(pola),
            )
        )

    stmt = stmt.order_by(
        Transaction.occurred_at.desc(), Transaction.created_at.desc(), Transaction.id.desc()
    )
    stmt = stmt.limit(limit).offset(offset)
    return list(session.scalars(stmt))


def count_transactions(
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
) -> int:
    """Hitung jumlah transaksi milik pengguna dengan filter yang sama."""
    stmt = select(func.count()).select_from(Transaction).where(Transaction.user_id == user_id)

    if tanggal_dari is not None:
        stmt = stmt.where(Transaction.occurred_at >= _batas_tanggal(tanggal_dari, False))
    if tanggal_sampai is not None:
        stmt = stmt.where(Transaction.occurred_at <= _batas_tanggal(tanggal_sampai, True))
    if tipe is not None:
        stmt = stmt.where(Transaction.type == tipe)
    if category_id is not None:
        stmt = stmt.where(Transaction.category_id == category_id)
    if account_id is not None:
        stmt = stmt.where(Transaction.account_id == account_id)
    if status is not None:
        stmt = stmt.where(Transaction.status == status)

    if pencarian:
        pola = f"%{pencarian.strip()}%"
        stmt = stmt.where(
            or_(
                Transaction.description.like(pola),
                Transaction.merchant.like(pola),
                Transaction.raw_input.like(pola),
            )
        )

    return session.scalar(stmt) or 0


def list_saved_transactions(
    session: Session,
    *,
    user_id: str,
    tanggal_dari: date | None = None,
    tanggal_sampai: date | None = None,
    account_id: str | None = None,
) -> list[Transaction]:
    """Daftar transaksi **tersimpan** milik pengguna dalam rentang tanggal.

    Hanya berstatus ``saved`` yang dikembalikan. Transaksi yang masih draft
    atau menunggu konfirmasi tidak boleh memengaruhi angka dashboard.

    Dipakai oleh dashboard dan analisis supaya angka yang dihitung selalu
    berasal dari transaksi yang benar-benar sudah disimpan pengguna.
    """
    stmt = select(Transaction).where(
        Transaction.user_id == user_id,
        Transaction.status == TransactionStatus.SAVED,
    )

    if tanggal_dari is not None:
        stmt = stmt.where(Transaction.occurred_at >= _batas_tanggal(tanggal_dari, False))
    if tanggal_sampai is not None:
        stmt = stmt.where(Transaction.occurred_at <= _batas_tanggal(tanggal_sampai, True))
    if account_id is not None:
        stmt = stmt.where(Transaction.account_id == account_id)

    stmt = stmt.order_by(Transaction.occurred_at.asc(), Transaction.id.asc())
    return list(session.scalars(stmt))


def list_similar_transactions(
    session: Session,
    *,
    user_id: str,
    amount_minor: int,
    tipe: str,
    occurred_at_utc: datetime,
    rentang: timedelta = timedelta(hours=24),
    exclude_id: str | None = None,
) -> list[Transaction]:
    """Transaksi yang mirip: jumlah sama, jenis sama, waktu dalam rentang.

    Dipakai untuk mendeteksi kemungkinan duplikat. Yang dikembalikan bukan
    penolakan — hanya daftar transaksi yang perlu diperingatkan ke pengguna.

    Hanya transaksi yang benar-benar sudah disimpan yang dibandingkan:
    berstatus ``saved`` atau ``confirmed``. Draf yang belum pernah
    dikonfirmasi bukan transaksi sungguhan, jadi tidak dihitung sebagai
    duplikat.
    """
    stmt = select(Transaction).where(
        Transaction.user_id == user_id,
        Transaction.amount_minor == amount_minor,
        Transaction.type == tipe,
        Transaction.occurred_at_utc >= occurred_at_utc - rentang,
        Transaction.occurred_at_utc <= occurred_at_utc + rentang,
        Transaction.status.in_((TransactionStatus.SAVED, TransactionStatus.CONFIRMED)),
    )

    if exclude_id is not None:
        stmt = stmt.where(Transaction.id != exclude_id)

    stmt = stmt.order_by(Transaction.occurred_at_utc.asc())
    return list(session.scalars(stmt))


def list_stale_drafts(
    session: Session,
    *,
    user_id: str,
    sebelum: datetime,
) -> list[Transaction]:
    """Draf yang sudah lama tidak pernah dikonfirmasi.

    Yang dihitung: transaksi berstatus ``draft`` atau ``needs_clarification``
    yang dibuat sebelum batas waktu ``sebelum``. Transaksi yang sudah
    ``saved`` atau ``confirmed`` tidak pernah ikut — statusnya sudah final.
    """
    stmt = select(Transaction).where(
        Transaction.user_id == user_id,
        Transaction.status.in_((TransactionStatus.DRAFT, TransactionStatus.NEEDS_CLARIFICATION)),
        Transaction.created_at < sebelum,
    )
    stmt = stmt.order_by(Transaction.created_at.asc())
    return list(session.scalars(stmt))


def get_transaction(session: Session, *, user_id: str, transaction_id: str) -> Transaction | None:
    """Ambil satu transaksi milik pengguna tertentu.

    PEMERIKSAAN KEPEMILIKAN: filter ``user_id`` memastikan transaksi yang
    dikembalikan benar-benar milik pengguna yang sedang masuk.
    """
    stmt = select(Transaction).where(
        Transaction.id == transaction_id, Transaction.user_id == user_id
    )
    return session.scalars(stmt).first()


def get_transaction_by_idempotency_key(
    session: Session, *, user_id: str, idempotency_key: str
) -> Transaction | None:
    """Ambil transaksi yang dibuat dengan kunci idempotensi tertentu."""
    stmt = select(Transaction).where(
        Transaction.user_id == user_id, Transaction.idempotency_key == idempotency_key
    )
    return session.scalars(stmt).first()


def create_transaction(session: Session, *, data: dict[str, Any]) -> Transaction:
    """Buat transaksi baru."""
    transaksi = Transaction(**data)
    session.add(transaksi)
    session.flush()
    return transaksi


def update_transaction(
    session: Session, transaksi: Transaction, *, data: dict[str, Any]
) -> Transaction:
    """Ubah transaksi. Hanya kolom yang ada di ``data`` yang berubah."""
    for nama, nilai in data.items():
        setattr(transaksi, nama, nilai)
    session.flush()
    return transaksi


def delete_transaction(session: Session, transaksi: Transaction) -> None:
    """Hapus transaksi dari database."""
    session.delete(transaksi)
    session.flush()

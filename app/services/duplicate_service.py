"""Deteksi duplikat.

Aturan dari ARCHITECTURE.md bagian 4.1 langkah 10: transaksi yang **mirip**
(jumlah sama, jenis sama, waktu dalam rentang dekat) diberi peringatan ke
pengguna — **bukan** ditolak otomatis.

Prinsip proyek: keputusan ada di pengguna. Karena itu modul ini tidak pernah
membatalkan penyimpanan; dia hanya menyiapkan daftar transaksi yang mirip
supaya aplikasi bisa memperingatkan.

Rentang waktu: 24 jam. Transaksi yang disimpan/dikonfirmasi dalam rentang
itu dengan jumlah dan jenis yang sama dianggap mungkin duplikat.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.models import Transaction
from app.repositories import transaction_repository

# Rentang waktu untuk dianggap duplikat.
RENTANG_DUPLIKAT = timedelta(hours=24)


@dataclass(frozen=True)
class DuplicateWarning:
    """Peringatan kemungkinan duplikat, siap ditampilkan ke pengguna."""

    transactions: tuple[Transaction, ...]
    message: str

    @property
    def has_duplicates(self) -> bool:
        """True kalau ada transaksi yang mirip."""
        return bool(self.transactions)


def cari_duplikat(
    session: Session,
    *,
    user_id: str,
    amount_minor: int,
    tipe: str,
    occurred_at_utc: datetime,
    exclude_transaction_id: str | None = None,
) -> tuple[Transaction, ...]:
    """Cari transaksi yang mungkin duplikat.

    Dicocokkan: jumlah sama, jenis sama, dan waktu dalam rentang 24 jam.
    Transaksi yang sedang diperiksa tidak ikut dihitung.
    """
    if amount_minor <= 0 or tipe not in {"income", "expense"}:
        return ()

    hasil = transaction_repository.list_similar_transactions(
        session,
        user_id=user_id,
        amount_minor=amount_minor,
        tipe=tipe,
        occurred_at_utc=occurred_at_utc,
        rentang=RENTANG_DUPLIKAT,
        exclude_id=exclude_transaction_id,
    )
    return tuple(hasil)


def warning_duplikat(
    session: Session,
    *,
    user_id: str,
    amount_minor: int,
    tipe: str,
    occurred_at_utc: datetime,
    exclude_transaction_id: str | None = None,
) -> DuplicateWarning:
    """Siapkan peringatan duplikat untuk satu transaksi.

    Kalau tidak ada yang mirip, warning-nya kosong — bukan error.
    """
    duplikat = cari_duplikat(
        session,
        user_id=user_id,
        amount_minor=amount_minor,
        tipe=tipe,
        occurred_at_utc=occurred_at_utc,
        exclude_transaction_id=exclude_transaction_id,
    )
    if not duplikat:
        return DuplicateWarning(transactions=(), message="")

    return DuplicateWarning(
        transactions=duplikat,
        message=(
            "Ada transaksi yang mirip (jumlah dan jenis sama, dalam 24 jam terakhir). "
            "Mohon periksa dulu — kalau memang transaksi baru, simpan saja."
        ),
    )


__all__ = [
    "RENTANG_DUPLIKAT",
    "DuplicateWarning",
    "cari_duplikat",
    "warning_duplikat",
]

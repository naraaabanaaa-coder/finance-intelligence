"""Tabel ``account_transfers`` — perpindahan uang antar-kantong (termasuk tarik tunai).

PENTING:
Transfer antar-kantong **tidak** disimpan di tabel ``transactions``.
Alasannya: tarik tunai atau pindah saldo antar-kantong bukan pemasukan maupun
pengeluaran, sehingga tidak pernah memengaruhi angka dashboard, analisis,
prediksi, ataupun realisasi budgeting (tidak ada double counting).
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, new_id

if TYPE_CHECKING:
    from app.models.account import Account
    from app.models.user import User


class TransferType:
    """Jenis perpindahan uang antar-kantong."""

    TRANSFER = "transfer"
    CASH_WITHDRAWAL = "cash_withdrawal"
    CASH_DEPOSIT = "cash_deposit"

    ALL = (TRANSFER, CASH_WITHDRAWAL, CASH_DEPOSIT)


class AccountTransfer(Base, TimestampMixin):
    """Satu perpindahan saldo dari satu kantong/akun ke kantong/akun lain."""

    __tablename__ = "account_transfers"
    __table_args__ = (
        Index("ix_account_transfers_user_id_occurred_at", "user_id", "occurred_at"),
        Index("ix_account_transfers_user_id_from_account_id", "user_id", "from_account_id"),
        Index("ix_account_transfers_user_id_to_account_id", "user_id", "to_account_id"),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("tr"))
    user_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_account_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("accounts.id", ondelete="RESTRICT"), nullable=False
    )
    to_account_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("accounts.id", ondelete="RESTRICT"), nullable=False
    )
    # Bilangan bulat dalam satuan terkecil mata uang (> 0).
    amount_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="IDR")
    # transfer, cash_withdrawal, atau cash_deposit
    transfer_type: Mapped[str] = mapped_column(
        String(20), nullable=False, default=TransferType.TRANSFER
    )
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    occurred_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="Asia/Jakarta")
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)

    user: Mapped[User] = relationship(back_populates="transfers")
    from_account: Mapped[Account] = relationship(foreign_keys=[from_account_id])
    to_account: Mapped[Account] = relationship(foreign_keys=[to_account_id])

    def __repr__(self) -> str:
        return (
            f"<AccountTransfer {self.id} {self.transfer_type} "
            f"{self.from_account_id}->{self.to_account_id} {self.amount_minor}>"
        )


__all__ = ["AccountTransfer", "TransferType"]

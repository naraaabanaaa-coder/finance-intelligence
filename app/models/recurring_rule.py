"""Tabel ``recurring_rules`` — transaksi berulang (gaji, sewa, langganan)."""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, Date, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, new_id

if TYPE_CHECKING:
    from app.models.account import Account
    from app.models.category import Category
    from app.models.user import User


class Frequency:
    """Nilai yang sah untuk kolom ``frequency``."""

    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    YEARLY = "yearly"

    ALL = (DAILY, WEEKLY, MONTHLY, YEARLY)


class RecurringRule(Base, TimestampMixin):
    """Pola transaksi yang berulang.

    PENTING: pola boleh diusulkan otomatis oleh kode, tetapi **tidak boleh
    dipakai untuk prediksi sebelum pengguna mengonfirmasi** (``is_confirmed``).
    Kalau polanya salah, prediksi jadi ngawur.
    """

    __tablename__ = "recurring_rules"
    __table_args__ = (Index("ix_recurring_rules_user_id_is_confirmed", "user_id", "is_confirmed"),)

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("rr"))
    user_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    account_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("accounts.id", ondelete="RESTRICT"), nullable=False
    )
    category_id: Mapped[str | None] = mapped_column(
        String(40), ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )
    # income atau expense
    type: Mapped[str] = mapped_column(String(10), nullable=False)
    # Perkiraan jumlah tiap kali terjadi.
    amount_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="IDR")
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # daily, weekly, monthly, atau yearly
    frequency: Mapped[str] = mapped_column(String(20), nullable=False)
    # Contoh: monthly + interval 1 = tiap bulan; monthly + interval 3 = tiap 3 bulan.
    interval: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    # Untuk aturan bulanan (1-31). Kosong kalau tidak berlaku.
    day_of_month: Mapped[int | None] = mapped_column(Integer, nullable=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    # Kosong berarti berlaku selamanya.
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    # Terakhir kali pola ini terlihat di data nyata.
    last_seen_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    # Wajib dikonfirmasi pengguna sebelum dipakai untuk prediksi.
    is_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    user: Mapped[User] = relationship(back_populates="recurring_rules")
    account: Mapped[Account] = relationship(back_populates="recurring_rules")
    category: Mapped[Category | None] = relationship(back_populates="recurring_rules")

    def __repr__(self) -> str:
        return f"<RecurringRule {self.id} {self.frequency} {self.amount_minor}>"

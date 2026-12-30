"""Tabel perencanaan bulanan dan realisasinya (terpisah dari transaksi dashboard)."""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    Date,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, new_id

if TYPE_CHECKING:
    from app.models.account import Account
    from app.models.category import Category
    from app.models.user import User


class MonthlyPlan(Base, TimestampMixin):
    """Rencana keuangan satu bulan milik seorang pengguna.

    Satu pengguna hanya memiliki satu rencana untuk pasangan (year, month).
    Modul ini sengaja terpisah dari tabel ``transactions`` agar rencana dan
    realisasi bulanan tidak bercampur dengan saldo/transaksi dashboard.
    """

    __tablename__ = "monthly_plans"
    __table_args__ = (
        UniqueConstraint("user_id", "year", "month", name="uq_monthly_plans_user_year_month"),
        Index("ix_monthly_plans_user_year_month", "user_id", "year", "month"),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("mp"))
    user_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    month: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str | None] = mapped_column(String(120), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="IDR")

    user: Mapped[User] = relationship(back_populates="monthly_plans")
    items: Mapped[list[MonthlyPlanItem]] = relationship(
        back_populates="plan",
        cascade="all, delete-orphan",
        order_by="MonthlyPlanItem.sort_order, MonthlyPlanItem.created_at",
    )
    realizations: Mapped[list[MonthlyPlanRealization]] = relationship(
        back_populates="plan",
        cascade="all, delete-orphan",
        order_by=(
            "MonthlyPlanRealization.occurred_on.desc(), MonthlyPlanRealization.created_at.desc()"
        ),
    )

    def __repr__(self) -> str:
        return f"<MonthlyPlan {self.id} {self.year}-{self.month:02d}>"


class MonthlyPlanItem(Base, TimestampMixin):
    """Satu pos rencana pemasukan atau pengeluaran dalam rencana bulanan."""

    __tablename__ = "monthly_plan_items"
    __table_args__ = (
        Index("ix_monthly_plan_items_plan_id_type", "plan_id", "type"),
        Index("ix_monthly_plan_items_user_id_account_id", "user_id", "account_id"),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("mpi"))
    plan_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("monthly_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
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
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    # Bilangan bulat dalam satuan terkecil mata uang (> 0).
    planned_amount_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    notes: Mapped[str | None] = mapped_column(String(255), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    plan: Mapped[MonthlyPlan] = relationship(back_populates="items")
    account: Mapped[Account] = relationship()
    category: Mapped[Category | None] = relationship()
    realizations: Mapped[list[MonthlyPlanRealization]] = relationship(back_populates="plan_item")

    def __repr__(self) -> str:
        return f"<MonthlyPlanItem {self.id} {self.type} {self.name} {self.planned_amount_minor}>"


class MonthlyPlanRealization(Base, TimestampMixin):
    """Realisasi uang masuk/keluar yang dicatat di dalam rencana bulanan.

    ``plan_item_id`` boleh kosong untuk mencatat pemasukan/pengeluaran di luar
    rencana awal pada bulan yang sama.
    """

    __tablename__ = "monthly_plan_realizations"
    __table_args__ = (
        Index("ix_monthly_plan_realizations_plan_id_type", "plan_id", "type"),
        Index("ix_monthly_plan_realizations_plan_id_occurred_on", "plan_id", "occurred_on"),
        Index("ix_monthly_plan_realizations_user_id_account_id", "user_id", "account_id"),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("mpr"))
    plan_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("monthly_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    plan_item_id: Mapped[str | None] = mapped_column(
        String(40),
        ForeignKey("monthly_plan_items.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    user_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    account_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("accounts.id", ondelete="RESTRICT"), nullable=False
    )
    # income atau expense
    type: Mapped[str] = mapped_column(String(10), nullable=False)
    # Bilangan bulat dalam satuan terkecil mata uang (> 0).
    amount_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    occurred_on: Mapped[date] = mapped_column(Date, nullable=False)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)

    plan: Mapped[MonthlyPlan] = relationship(back_populates="realizations")
    plan_item: Mapped[MonthlyPlanItem | None] = relationship(back_populates="realizations")
    account: Mapped[Account] = relationship()

    def __repr__(self) -> str:
        return (
            f"<MonthlyPlanRealization {self.id} {self.type} {self.amount_minor} {self.occurred_on}>"
        )

"""Tabel ``users`` — pengguna aplikasi."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, new_id

if TYPE_CHECKING:
    from app.models.account import Account
    from app.models.audit_log import AuditLog
    from app.models.category import Category
    from app.models.forecast import Forecast
    from app.models.monthly_plan import MonthlyPlan
    from app.models.recurring_rule import RecurringRule
    from app.models.refresh_token import RefreshToken
    from app.models.transaction import Transaction
    from app.models.transfer import AccountTransfer


class User(Base, TimestampMixin):
    """Satu orang pengguna aplikasi.

    Data keuangan selalu terikat pada satu pengguna. Setiap permintaan ke API
    wajib memeriksa bahwa data yang diminta memang milik pengguna yang sedang
    masuk — pemeriksaan kepemilikan ini diuji khusus.
    """

    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("u"))
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    # Hanya hash Argon2id. Kata sandi asli TIDAK PERNAH disimpan.
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="Asia/Jakarta")
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="IDR")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    accounts: Mapped[list[Account]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    categories: Mapped[list[Category]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    transactions: Mapped[list[Transaction]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    transfers: Mapped[list[AccountTransfer]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    recurring_rules: Mapped[list[RecurringRule]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    forecasts: Mapped[list[Forecast]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    monthly_plans: Mapped[list[MonthlyPlan]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    audit_logs: Mapped[list[AuditLog]] = relationship(back_populates="user")
    refresh_tokens: Mapped[list[RefreshToken]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<User {self.id} {self.email}>"

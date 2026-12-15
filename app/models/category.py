"""Tabel ``categories`` — kategori pemasukan dan pengeluaran."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, new_id

if TYPE_CHECKING:
    from app.models.recurring_rule import RecurringRule
    from app.models.transaction import Transaction
    from app.models.user import User


class Category(Base, TimestampMixin):
    """Kategori transaksi milik satu pengguna.

    Pengguna baru otomatis mendapat kategori bawaan bahasa Indonesia
    (``is_system=True``). Kategori bawaan tidak bisa dihapus, hanya diarsipkan,
    supaya transaksi lama tidak kehilangan rujukan.
    """

    __tablename__ = "categories"
    __table_args__ = (
        # Nama kategori unik per pengguna per jenis. "Makanan" (pengeluaran)
        # dan "Makanan" (pemasukan) tetap boleh berdampingan.
        UniqueConstraint("user_id", "kind", "name", name="uq_categories_user_id_kind_name"),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("c"))
    user_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(60), nullable=False)
    # income atau expense
    kind: Mapped[str] = mapped_column(String(10), nullable=False)
    # Sub-kategori (opsional). Menunjuk ke kategori lain milik pengguna yang sama.
    parent_id: Mapped[str | None] = mapped_column(
        String(40), ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )
    icon: Mapped[str | None] = mapped_column(String(40), nullable=True)
    color: Mapped[str | None] = mapped_column(String(9), nullable=True)
    is_system: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    user: Mapped[User] = relationship(back_populates="categories")
    transactions: Mapped[list[Transaction]] = relationship(back_populates="category")
    recurring_rules: Mapped[list[RecurringRule]] = relationship(back_populates="category")

    def __repr__(self) -> str:
        return f"<Category {self.id} {self.kind}:{self.name}>"

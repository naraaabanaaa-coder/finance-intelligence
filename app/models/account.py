"""Tabel ``accounts`` — wadah uang (dompet, rekening, uang tunai)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, new_id

if TYPE_CHECKING:
    from app.models.recurring_rule import RecurringRule
    from app.models.transaction import Transaction
    from app.models.user import User


class Account(Base, TimestampMixin):
    """Wadah uang milik pengguna.

    PENTING: saldo **tidak** disimpan sebagai kolom. Saldo selalu dihitung dari
    ``opening_balance_minor`` ditambah seluruh transaksi berstatus ``saved``.
    Alasannya: kalau saldo disimpan dan ada transaksi yang dihapus, saldo bisa
    jadi tidak sinkron. Menghitung ulang selalu benar.
    """

    __tablename__ = "accounts"
    __table_args__ = (
        # Tidak boleh ada dua akun dengan nama sama dalam satu pengguna,
        # supaya pengguna tidak bingung memilih "Dompet" yang mana.
        UniqueConstraint("user_id", "name", name="uq_accounts_user_id_name"),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("a"))
    user_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    # cash, bank, ewallet, credit_card, pocket, other
    type: Mapped[str] = mapped_column(String(20), nullable=False, default="cash")
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="IDR")
    # Metadata tampilan kantong (opsional).
    icon: Mapped[str | None] = mapped_column(String(40), nullable=True)
    color: Mapped[str | None] = mapped_column(String(9), nullable=True)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # Jumlah uang dalam satuan terkecil mata uang. Untuk rupiah, 1 = Rp 1.
    # Bilangan bulat, BUKAN pecahan, supaya tidak ada galat pembulatan.
    opening_balance_minor: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    user: Mapped[User] = relationship(back_populates="accounts")
    transactions: Mapped[list[Transaction]] = relationship(back_populates="account")
    recurring_rules: Mapped[list[RecurringRule]] = relationship(back_populates="account")

    def __repr__(self) -> str:
        return f"<Account {self.id} {self.name}>"

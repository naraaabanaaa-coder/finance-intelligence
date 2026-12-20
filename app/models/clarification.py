"""Tabel ``clarifications`` — pertanyaan dan jawaban saat data ambigu.

Prinsip proyek: aplikasi tidak pernah menebak. Kalau kategori, jenis, jumlah,
atau tanggal ambigu, aplikasi bertanya dulu dan mencatat pertanyaan beserta
jawabannya di sini.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, new_id, utcnow

if TYPE_CHECKING:
    from app.models.transaction import Transaction


class ClarificationField:
    """Bagian transaksi yang bisa ditanyakan."""

    AMOUNT = "amount"
    TYPE = "type"
    CATEGORY = "category"
    DATE = "date"
    ACCOUNT = "account"
    # Bukan bagian data, tapi keputusan pengguna: "ini transaksi baru, bukan
    # duplikat". Dijawab dengan ``ya``/``tidak``.
    DUPLICATE = "duplicate"

    ALL = (AMOUNT, TYPE, CATEGORY, DATE, ACCOUNT, DUPLICATE)


class Clarification(Base):
    """Satu pertanyaan klarifikasi beserta jawabannya."""

    __tablename__ = "clarifications"
    __table_args__ = (Index("ix_clarifications_user_id_answered_at", "user_id", "answered_at"),)

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("cl"))
    transaction_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("transactions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    # amount, type, category, date, atau account
    field: Mapped[str] = mapped_column(String(30), nullable=False)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    # Pilihan jawaban yang disiapkan aplikasi, disimpan sebagai JSON (teks).
    options: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Kosong berarti belum dijawab.
    answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    transaction: Mapped[Transaction] = relationship(back_populates="clarifications")

    @property
    def is_answered(self) -> bool:
        """True kalau pengguna sudah menjawab pertanyaan ini."""
        return self.answer is not None

    def __repr__(self) -> str:
        return f"<Clarification {self.id} {self.field} dijawab={self.is_answered}>"

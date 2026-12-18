"""Tabel ``transactions`` — tabel inti aplikasi."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, new_id, utcnow

if TYPE_CHECKING:
    from app.models.account import Account
    from app.models.category import Category
    from app.models.clarification import Clarification
    from app.models.user import User


class TransactionStatus:
    """Nilai yang sah untuk kolom ``status``.

    Alur: draft -> needs_clarification -> confirmed -> saved.
    Hanya ``saved`` yang dihitung di dashboard, analisis, dan prediksi.
    """

    DRAFT = "draft"
    NEEDS_CLARIFICATION = "needs_clarification"
    CONFIRMED = "confirmed"
    SAVED = "saved"

    ALL = (DRAFT, NEEDS_CLARIFICATION, CONFIRMED, SAVED)


class TransactionType:
    """Nilai yang sah untuk kolom ``type``."""

    INCOME = "income"
    EXPENSE = "expense"

    ALL = (INCOME, EXPENSE)


class InputMethod:
    """Cara transaksi dimasukkan."""

    TEXT = "text"
    VOICE = "voice"
    MANUAL = "manual"

    ALL = (TEXT, VOICE, MANUAL)


class Transaction(Base, TimestampMixin):
    """Satu transaksi keuangan.

    Kolom ``raw_input`` menyimpan teks/transkripsi asli apa adanya. Ini penting:
    kalau nanti ditemukan kesalahan ekstraksi, teks aslinya masih ada sehingga
    bisa diperbaiki tanpa meminta pengguna mengetik ulang.

    Kolom ``ai_extraction`` menyimpan kandidat mentah dari AI. Ini membuktikan
    bahwa angka yang tersimpan berasal dari validasi kode, bukan dari AI.
    """

    __tablename__ = "transactions"
    __table_args__ = (
        Index("ix_transactions_user_id_occurred_at", "user_id", "occurred_at"),
        Index("ix_transactions_user_id_status", "user_id", "status"),
        Index("ix_transactions_user_id_category_id", "user_id", "category_id"),
        # Dipakai untuk mencari kemungkinan duplikat:
        # jumlah sama + tanggal sama + jenis sama dalam rentang waktu dekat.
        Index(
            "ix_transactions_duplicate_lookup",
            "user_id",
            "amount_minor",
            "occurred_at",
            "type",
        ),
        # Idempotensi: satu kunci hanya boleh dipakai satu transaksi per pengguna.
        # Nilai NULL (tanpa Idempotency-Key) tidak mengganggu, karena database
        # menganggap NULL berbeda dari NULL.
        Index(
            "uq_transactions_user_id_idempotency_key",
            "user_id",
            "idempotency_key",
            unique=True,
        ),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("t"))
    user_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    account_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("accounts.id", ondelete="RESTRICT"), nullable=False
    )
    # Boleh kosong selama kategori belum pasti (transaksi masih draft).
    category_id: Mapped[str | None] = mapped_column(
        String(40), ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )
    # income atau expense
    type: Mapped[str] = mapped_column(String(10), nullable=False)
    # Jumlah uang dalam satuan terkecil. Bilangan bulat, harus > 0.
    amount_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="IDR")
    # Kapan transaksi terjadi, dalam waktu lokal pengguna.
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # Versi UTC dari occurred_at, untuk perhitungan lintas zona waktu.
    occurred_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # Zona waktu saat transaksi dicatat.
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="Asia/Jakarta")
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    merchant: Mapped[str | None] = mapped_column(String(120), nullable=True)
    # Teks atau transkripsi asli dari pengguna.
    raw_input: Mapped[str | None] = mapped_column(Text, nullable=True)
    # text, voice, atau manual
    input_method: Mapped[str] = mapped_column(String(10), nullable=False, default="manual")
    # draft, needs_clarification, confirmed, atau saved
    status: Mapped[str] = mapped_column(String(20), nullable=False, default=TransactionStatus.DRAFT)
    # Kandidat mentah dari AI (JSON sebagai teks), untuk penelusuran.
    ai_extraction: Mapped[str | None] = mapped_column(Text, nullable=True)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Kunci idempotensi dari header "Idempotency-Key". Dipakai supaya klik
    # ganda tidak membuat dua transaksi. Kosong kalau permintaan tidak
    # membawa kunci.
    idempotency_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # Sidik jari (hash) isi permintaan saat kunci dibuat. Kalau kunci yang sama
    # dipakai lagi dengan isi berbeda, backend menolak dengan 409.
    idempotency_fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True)

    user: Mapped[User] = relationship(back_populates="transactions")
    account: Mapped[Account] = relationship(back_populates="transactions")
    category: Mapped[Category | None] = relationship(back_populates="transactions")
    clarifications: Mapped[list[Clarification]] = relationship(
        back_populates="transaction", cascade="all, delete-orphan"
    )

    @property
    def is_counted(self) -> bool:
        """True kalau transaksi ini ikut dihitung di dashboard/analisis/prediksi.

        Hanya transaksi berstatus ``saved`` yang dihitung. Ini penegakan prinsip
        "tidak ada transaksi tersimpan tanpa konfirmasi pengguna".
        """
        return self.status == TransactionStatus.SAVED

    def __repr__(self) -> str:
        return f"<Transaction {self.id} {self.type} {self.amount_minor} {self.status}>"


__all__ = ["InputMethod", "Transaction", "TransactionStatus", "TransactionType", "utcnow"]

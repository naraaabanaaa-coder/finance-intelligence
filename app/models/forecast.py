"""Tabel ``forecasts`` — catatan prediksi, untuk mengukur akurasi.

Prediksi keuangan mudah terlihat meyakinkan padahal salah. Dengan menyimpan
prediksi dan membandingkannya dengan kenyataan, aplikasi bisa jujur soal
akurasinya sendiri.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Date, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, new_id, utcnow

if TYPE_CHECKING:
    from app.models.user import User


class Forecast(Base):
    """Satu catatan prediksi arus kas.

    Prediksi hanya dibuat kalau data cukup (minimal 2-3 bulan). Kalau data
    kurang, aplikasi menjawab "data belum cukup" dan tidak membuat baris di sini.
    """

    __tablename__ = "forecasts"
    __table_args__ = (Index("ix_forecasts_user_id_horizon_start", "user_id", "horizon_start"),)

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("f"))
    user_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    horizon_start: Mapped[date] = mapped_column(Date, nullable=False)
    horizon_end: Mapped[date] = mapped_column(Date, nullable=False)
    # Metode yang dipakai, contoh: recurring_plus_average.
    method: Mapped[str] = mapped_column(String(40), nullable=False)
    # Asumsi dalam bahasa manusia yang ditampilkan ke pengguna (JSON sebagai teks).
    # WAJIB ada setiap kali prediksi dibuat.
    assumptions: Mapped[str] = mapped_column(Text, nullable=False)
    # Berapa bulan data nyata yang dipakai.
    data_months_used: Mapped[int] = mapped_column(Integer, nullable=False)
    # Tiga skenario. Selalu ada, dan urutannya pesimis < wajar < optimis.
    predicted_net_low_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    predicted_net_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    predicted_net_high_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="IDR")
    # Diisi belakangan setelah periode prediksi benar-benar berjalan.
    actual_net_minor: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    user: Mapped[User] = relationship(back_populates="forecasts")

    def __repr__(self) -> str:
        return f"<Forecast {self.id} {self.horizon_start}..{self.horizon_end}>"

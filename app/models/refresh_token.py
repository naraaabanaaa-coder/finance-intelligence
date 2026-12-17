"""Tabel ``refresh_tokens`` — daftar refresh token yang masih berlaku.

Refresh token disimpan di database supaya bisa **dicabut**. Tanpa daftar ini,
token yang sudah dicuri tetap berlaku sampai kedaluwarsa dengan sendirinya,
dan pengguna tidak punya cara untuk keluar paksa.

Yang disimpan adalah ``jti`` (id unik token), BUKAN tokennya sendiri. Ini
disengaja: kalau isi database bocor, penyerang tidak langsung mendapat token
yang bisa dipakai.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, new_id, utcnow

if TYPE_CHECKING:
    from app.models.user import User


class RefreshToken(Base):
    """Satu refresh token yang pernah diterbitkan."""

    __tablename__ = "refresh_tokens"
    __table_args__ = (Index("ix_refresh_tokens_user_id_revoked_at", "user_id", "revoked_at"),)

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("rt"))
    user_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # jti dari token JWT. Unik supaya satu token tidak bisa terdaftar dua kali.
    jti: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # Kosong berarti masih berlaku. Terisi berarti sudah dicabut (keluar).
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    user: Mapped[User] = relationship(back_populates="refresh_tokens")

    @property
    def is_active(self) -> bool:
        """True kalau token masih berlaku dan belum dicabut."""
        if self.revoked_at is not None:
            return False

        batas = self.expires_at
        # SQLite mengembalikan waktu tanpa keterangan zona waktu, padahal
        # nilainya UTC. Tanpa penyesuaian ini, perbandingan bisa salah.
        if batas.tzinfo is None:
            batas = batas.replace(tzinfo=UTC)
        return batas > datetime.now(UTC)

    def __repr__(self) -> str:
        return f"<RefreshToken {self.id} aktif={self.is_active}>"

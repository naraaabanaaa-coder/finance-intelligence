"""Tabel ``audit_log`` — catatan perubahan penting.

Berguna untuk menjawab pertanyaan "kok saldo saya berubah?" dan untuk
menyelidiki kalau ada masalah.

Aturan proyek: log TIDAK PERNAH memuat kata sandi, hash kata sandi, token,
kunci API, atau isi transaksi lengkap. Log bukan tempat data rahasia.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, new_id, utcnow

if TYPE_CHECKING:
    from app.models.user import User


class AuditAction:
    """Jenis kejadian yang dicatat."""

    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"
    LOGIN = "login"
    EXPORT = "export"

    ALL = (CREATE, UPDATE, DELETE, LOGIN, EXPORT)


class AuditLog(Base):
    """Satu catatan kejadian."""

    __tablename__ = "audit_log"
    __table_args__ = (
        Index("ix_audit_log_entity_entity_id", "entity", "entity_id"),
        Index("ix_audit_log_created_at", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("al"))
    # Kosong untuk kejadian sistem (bukan atas nama pengguna tertentu).
    user_id: Mapped[str | None] = mapped_column(
        String(40), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    entity: Mapped[str] = mapped_column(String(40), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # create, update, delete, login, atau export
    action: Mapped[str] = mapped_column(String(20), nullable=False)
    # Nilai sebelum dan sesudah perubahan (JSON sebagai teks), sudah disaring
    # dari nilai rahasia.
    changes: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Untuk keperluan keamanan.
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    user: Mapped[User | None] = relationship(back_populates="audit_logs")

    def __repr__(self) -> str:
        return f"<AuditLog {self.id} {self.action} {self.entity}>"

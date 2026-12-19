"""Akses database untuk tabel ``audit_log``.

Aturan proyek: hanya lapisan ini yang boleh menyentuh database.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import AuditAction, AuditLog


def add_audit_log(
    session: Session,
    *,
    user_id: str | None,
    entity: str,
    entity_id: str | None,
    action: str,
    changes: dict[str, Any] | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    """Catat satu kejadian ke ``audit_log``.

    Isi ``changes`` disimpan sebagai JSON. Yang dicatat hanya nama field yang
    berubah beserta nilai sebelum/sesudah — bukan isi transaksi lengkap, dan
    tidak pernah kata sandi, token, atau kunci API.
    """
    isi = json.dumps(changes, ensure_ascii=False, default=str) if changes else None
    catatan = AuditLog(
        user_id=user_id,
        entity=entity,
        entity_id=entity_id,
        action=action,
        changes=isi,
        ip_address=ip_address,
    )
    session.add(catatan)
    session.flush()
    return catatan


def list_audit_logs(
    session: Session,
    *,
    user_id: str,
    entity: str | None = None,
    entity_id: str | None = None,
) -> list[AuditLog]:
    """Daftar catatan audit milik pengguna, terbaru lebih dulu."""
    stmt = select(AuditLog).where(AuditLog.user_id == user_id)
    if entity is not None:
        stmt = stmt.where(AuditLog.entity == entity)
    if entity_id is not None:
        stmt = stmt.where(AuditLog.entity_id == entity_id)
    stmt = stmt.order_by(AuditLog.created_at.desc())
    return list(session.scalars(stmt))


def count_audit_logs(
    session: Session,
    *,
    user_id: str,
    entity: str | None = None,
    action: str | None = None,
    since: datetime | None = None,
) -> int:
    """Hitung jumlah catatan audit milik pengguna dengan criteria tertentu.

    Dipakai untuk menghitung permintaan AI per hari, supaya batas pemakaian
    tetap berlaku lintas restart aplikasi.
    """
    stmt = select(func.count()).select_from(AuditLog).where(AuditLog.user_id == user_id)

    if entity is not None:
        stmt = stmt.where(AuditLog.entity == entity)
    if action is not None:
        stmt = stmt.where(AuditLog.action == action)
    if since is not None:
        stmt = stmt.where(AuditLog.created_at >= since)

    return session.scalar(stmt) or 0


__all__ = ["AuditAction", "add_audit_log", "count_audit_logs", "list_audit_logs"]

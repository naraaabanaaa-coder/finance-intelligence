"""Akses database untuk tabel ``recurring_rules`` (Tahap 16)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import RecurringRule


def list_recurring_rules(
    session: Session,
    *,
    user_id: str,
    confirmed_only: bool = False,
) -> list[RecurringRule]:
    """Daftar pola transaksi berulang milik pengguna."""
    stmt = select(RecurringRule).where(RecurringRule.user_id == user_id)
    if confirmed_only:
        stmt = stmt.where(RecurringRule.is_confirmed.is_(True))
    stmt = stmt.order_by(
        RecurringRule.is_confirmed.desc(),
        RecurringRule.type.asc(),
        RecurringRule.amount_minor.desc(),
    )
    return list(session.scalars(stmt))


def get_recurring_rule(session: Session, *, user_id: str, rule_id: str) -> RecurringRule | None:
    """Ambil satu pola berulang milik pengguna (pemeriksaan kepemilikan)."""
    stmt = select(RecurringRule).where(
        RecurringRule.id == rule_id, RecurringRule.user_id == user_id
    )
    return session.scalars(stmt).first()


def create_recurring_rule(session: Session, *, data: dict[str, Any]) -> RecurringRule:
    """Simpan usulan pola transaksi berulang baru."""
    rule = RecurringRule(**data)
    session.add(rule)
    session.flush()
    return rule


def update_recurring_rule(
    session: Session, rule: RecurringRule, *, data: dict[str, Any]
) -> RecurringRule:
    """Perbarui kolom pola transaksi berulang."""
    for nama, nilai in data.items():
        setattr(rule, nama, nilai)
    session.flush()
    return rule

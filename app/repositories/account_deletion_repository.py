"""Akses database untuk menghapus akun beserta seluruh data terkait (Tahap 17)."""

from __future__ import annotations

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.models import (
    Account,
    AuditLog,
    Category,
    Clarification,
    Forecast,
    RecurringRule,
    RefreshToken,
    Transaction,
    User,
)


def delete_user_and_all_data(session: Session, *, user_id: str) -> None:
    """Hapus seluruh data milik ``user_id`` dalam urutan aman kunci asing."""
    session.execute(delete(Clarification).where(Clarification.user_id == user_id))
    session.execute(delete(Transaction).where(Transaction.user_id == user_id))
    session.execute(delete(RecurringRule).where(RecurringRule.user_id == user_id))
    session.execute(delete(Forecast).where(Forecast.user_id == user_id))
    session.execute(delete(RefreshToken).where(RefreshToken.user_id == user_id))
    session.execute(delete(Account).where(Account.user_id == user_id))
    session.execute(delete(Category).where(Category.user_id == user_id))
    session.execute(delete(AuditLog).where(AuditLog.user_id == user_id))
    session.execute(delete(User).where(User.id == user_id))
    session.flush()

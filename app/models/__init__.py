"""Model database (tabel).

Seluruh model WAJIB diimpor di berkas ini. Alembic menemukan tabel dengan cara
membaca ``Base.metadata``; tabel yang modelnya tidak diimpor tidak akan terlihat
dan migrasinya akan kosong. Ini kesalahan yang sering terjadi.
"""

from __future__ import annotations

from app.models.account import Account
from app.models.audit_log import AuditAction, AuditLog
from app.models.base import Base, new_id, utcnow
from app.models.category import Category
from app.models.clarification import Clarification, ClarificationField
from app.models.forecast import Forecast
from app.models.monthly_plan import (
    MonthlyPlan,
    MonthlyPlanItem,
    MonthlyPlanRealization,
)
from app.models.recurring_rule import Frequency, RecurringRule
from app.models.refresh_token import RefreshToken
from app.models.transaction import (
    InputMethod,
    Transaction,
    TransactionStatus,
    TransactionType,
)
from app.models.transfer import AccountTransfer, TransferType
from app.models.user import User

__all__ = [
    "Account",
    "AccountTransfer",
    "AuditAction",
    "AuditLog",
    "Base",
    "Category",
    "Clarification",
    "ClarificationField",
    "Forecast",
    "Frequency",
    "InputMethod",
    "MonthlyPlan",
    "MonthlyPlanItem",
    "MonthlyPlanRealization",
    "RecurringRule",
    "RefreshToken",
    "Transaction",
    "TransactionStatus",
    "TransactionType",
    "TransferType",
    "User",
    "new_id",
    "utcnow",
]

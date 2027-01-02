"""Endpoint ekspor data pribadi dan cadangan JSON (Tahap 17).

- ``GET  /api/v1/export/transactions.csv``  ekspor transaksi ke CSV
- ``POST /api/v1/export/backup``            cadangan JSON seluruh data pengguna
"""

from __future__ import annotations

import csv
import io
from datetime import UTC, datetime

from fastapi import APIRouter, Request
from fastapi.responses import Response

from app.api.deps import CurrentUser, SessionDep
from app.models import AuditAction
from app.repositories import (
    account_repository,
    audit_log_repository,
    category_repository,
    forecast_repository,
    recurring_repository,
    transaction_repository,
    transfer_repository,
)

router = APIRouter(prefix="/export", tags=["ekspor"])


def _sanitize_csv_cell(value: str | None) -> str:
    """Cegah formula injection saat CSV dibuka di aplikasi spreadsheet."""
    if value is None:
        return ""
    if value and value[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{value}"
    return value


@router.get(
    "/transactions.csv",
    summary="Ekspor transaksi ke CSV",
)
def export_transactions_csv(
    request: Request,
    current_user: CurrentUser,
    session: SessionDep,
) -> Response:
    txs = transaction_repository.list_transactions(
        session, user_id=current_user.id, limit=100_000, offset=0
    )

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "id",
            "status",
            "type",
            "amount_minor",
            "currency",
            "occurred_at",
            "timezone",
            "account",
            "category",
            "description",
            "merchant",
            "input_method",
            "raw_input",
        ]
    )
    for tx in txs:
        writer.writerow(
            [
                tx.id,
                tx.status,
                tx.type,
                tx.amount_minor,
                tx.currency,
                tx.occurred_at.isoformat(),
                tx.timezone,
                _sanitize_csv_cell(tx.account.name if tx.account else ""),
                _sanitize_csv_cell(tx.category.name if tx.category else ""),
                _sanitize_csv_cell(tx.description),
                _sanitize_csv_cell(tx.merchant),
                tx.input_method,
                _sanitize_csv_cell(tx.raw_input),
            ]
        )

    audit_log_repository.add_audit_log(
        session,
        user_id=current_user.id,
        entity="transactions",
        entity_id=None,
        action=AuditAction.EXPORT,
        changes={"format": "csv", "count": len(txs)},
        ip_address=request.client.host if request.client else None,
    )
    session.commit()

    # Sertakan UTF-8 BOM agar Excel membuka karakter Indonesia dengan benar.
    content = "\ufeff" + buffer.getvalue()
    return Response(
        content=content.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="transaksi.csv"',
        },
    )


@router.post(
    "/backup",
    summary="Cadangan JSON seluruh data pengguna",
)
def export_backup_json(
    request: Request,
    current_user: CurrentUser,
    session: SessionDep,
) -> dict[str, object]:
    accounts = account_repository.list_accounts(
        session, user_id=current_user.id, include_archived=True, limit=10_000
    )
    categories = category_repository.list_categories(
        session, user_id=current_user.id, include_archived=True, limit=10_000
    )
    transactions = transaction_repository.list_transactions(
        session, user_id=current_user.id, limit=100_000, offset=0
    )
    recurring = recurring_repository.list_recurring_rules(session, user_id=current_user.id)
    forecasts = forecast_repository.list_forecasts(session, user_id=current_user.id, limit=10_000)
    transfers = transfer_repository.list_transfers(session, user_id=current_user.id, limit=10_000)

    audit_log_repository.add_audit_log(
        session,
        user_id=current_user.id,
        entity="account",
        entity_id=current_user.id,
        action=AuditAction.EXPORT,
        changes={
            "format": "json_backup",
            "transactions": len(transactions),
            "accounts": len(accounts),
        },
        ip_address=request.client.host if request.client else None,
    )
    session.commit()

    return {
        "exported_at": datetime.now(UTC).isoformat(),
        "schema_version": "1",
        "user": {
            "id": current_user.id,
            "email": current_user.email,
            "display_name": current_user.display_name,
            "timezone": current_user.timezone,
            "currency": current_user.currency,
        },
        "accounts": [
            {
                "id": a.id,
                "name": a.name,
                "type": a.type,
                "currency": a.currency,
                "opening_balance_minor": a.opening_balance_minor,
                "is_archived": a.is_archived,
            }
            for a in accounts
        ],
        "categories": [
            {
                "id": c.id,
                "name": c.name,
                "kind": c.kind,
                "icon": c.icon,
                "color": c.color,
                "is_system": c.is_system,
                "is_archived": c.is_archived,
            }
            for c in categories
        ],
        "transactions": [
            {
                "id": t.id,
                "account_id": t.account_id,
                "category_id": t.category_id,
                "type": t.type,
                "amount_minor": t.amount_minor,
                "currency": t.currency,
                "occurred_at": t.occurred_at.isoformat(),
                "occurred_at_utc": t.occurred_at_utc.isoformat(),
                "timezone": t.timezone,
                "description": t.description,
                "merchant": t.merchant,
                "raw_input": t.raw_input,
                "input_method": t.input_method,
                "status": t.status,
            }
            for t in transactions
        ],
        "recurring_rules": [
            {
                "id": r.id,
                "account_id": r.account_id,
                "category_id": r.category_id,
                "type": r.type,
                "amount_minor": r.amount_minor,
                "currency": r.currency,
                "description": r.description,
                "frequency": r.frequency,
                "interval": r.interval,
                "day_of_month": r.day_of_month,
                "start_date": r.start_date.isoformat(),
                "end_date": r.end_date.isoformat() if r.end_date else None,
                "is_confirmed": r.is_confirmed,
            }
            for r in recurring
        ],
        "forecasts": [
            {
                "id": f.id,
                "horizon_start": f.horizon_start.isoformat(),
                "horizon_end": f.horizon_end.isoformat(),
                "method": f.method,
                "assumptions": f.assumptions,
                "data_months_used": f.data_months_used,
                "predicted_net_low_minor": f.predicted_net_low_minor,
                "predicted_net_minor": f.predicted_net_minor,
                "predicted_net_high_minor": f.predicted_net_high_minor,
                "actual_net_minor": f.actual_net_minor,
            }
            for f in forecasts
        ],
        "transfers": [
            {
                "id": tr.id,
                "from_account_id": tr.from_account_id,
                "to_account_id": tr.to_account_id,
                "amount_minor": tr.amount_minor,
                "currency": tr.currency,
                "transfer_type": tr.transfer_type,
                "occurred_at": tr.occurred_at.isoformat(),
                "description": tr.description,
            }
            for tr in transfers
        ],
    }

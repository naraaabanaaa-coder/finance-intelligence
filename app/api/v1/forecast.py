"""Endpoint prediksi arus kas dan pola berulang (Tahap 16).

- ``GET  /api/v1/forecast/cashflow``                prediksi 30d / 60d / 90d
- ``GET  /api/v1/forecast/recurring``               usulan & aturan berulang
- ``POST /api/v1/forecast/recurring/{id}/confirm``  konfirmasi pola berulang
- ``GET  /api/v1/forecast/history``                 prediksi lama vs kenyataan
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, HTTPException, Query

from app.api.deps import AIClientDep, CurrentUser, SessionDep
from app.models import RecurringRule
from app.schemas.forecast import (
    CashflowForecastInsufficientResponse,
    CashflowForecastOkResponse,
    ForecastHistoryResponse,
    RecurringListResponse,
    RecurringRuleResponse,
)
from app.services import forecast_service, recurring_detector
from app.services.forecast_service import ForecastError

router = APIRouter(prefix="/forecast", tags=["prediksi"])


def _raise_http(exc: ForecastError) -> None:
    raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


def _tanggal_pengguna(timezone: str) -> date:
    try:
        zona = ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError, KeyError):
        zona = ZoneInfo("Asia/Jakarta")
    return datetime.now(zona).date()


def _to_recurring_response(rule: RecurringRule) -> RecurringRuleResponse:
    return RecurringRuleResponse(
        id=rule.id,
        account_id=rule.account_id,
        category_id=rule.category_id,
        category_name=rule.category.name if rule.category is not None else None,
        type=rule.type,
        amount_minor=rule.amount_minor,
        currency=rule.currency,
        description=rule.description,
        frequency=rule.frequency,
        interval=rule.interval,
        day_of_month=rule.day_of_month,
        start_date=rule.start_date,
        end_date=rule.end_date,
        last_seen_at=rule.last_seen_at,
        is_confirmed=rule.is_confirmed,
    )


@router.get(
    "/cashflow",
    response_model=CashflowForecastOkResponse | CashflowForecastInsufficientResponse,
    summary="Prediksi arus kas dengan asumsi dan tiga skenario",
)
def forecast_cashflow(
    current_user: CurrentUser,
    session: SessionDep,
    horizon: Annotated[
        str,
        Query(description="Rentang prediksi: 30d, 60d, atau 90d"),
    ] = "30d",
    ai_client: AIClientDep = None,
) -> CashflowForecastOkResponse | CashflowForecastInsufficientResponse:
    try:
        data = forecast_service.build_cashflow_forecast(
            session,
            user_id=current_user.id,
            currency=current_user.currency,
            hari_ini=_tanggal_pengguna(current_user.timezone),
            horizon=horizon,
            ai_client=ai_client,
        )
    except ForecastError as exc:
        _raise_http(exc)

    if data["status"] == "insufficient_data":
        return CashflowForecastInsufficientResponse.model_validate(data)
    return CashflowForecastOkResponse.model_validate(data)


@router.get(
    "/recurring",
    response_model=RecurringListResponse,
    summary="Daftar pola transaksi berulang (terdeteksi & terkonfirmasi)",
)
def forecast_recurring(
    current_user: CurrentUser,
    session: SessionDep,
) -> RecurringListResponse:
    rules = recurring_detector.detect_and_sync_recurring_rules(
        session,
        user_id=current_user.id,
        currency=current_user.currency,
    )
    items = [_to_recurring_response(rule) for rule in rules]
    confirmed = sum(1 for item in items if item.is_confirmed)
    return RecurringListResponse(
        items=items,
        confirmed_count=confirmed,
        pending_confirmation_count=len(items) - confirmed,
    )


@router.post(
    "/recurring/{rule_id}/confirm",
    response_model=RecurringRuleResponse,
    summary="Konfirmasi pola transaksi berulang agar dipakai untuk prediksi",
)
def confirm_recurring(
    rule_id: str,
    current_user: CurrentUser,
    session: SessionDep,
) -> RecurringRuleResponse:
    try:
        rule = forecast_service.confirm_recurring_rule(
            session, user_id=current_user.id, rule_id=rule_id
        )
    except ForecastError as exc:
        _raise_http(exc)
    return _to_recurring_response(rule)


@router.get(
    "/history",
    response_model=ForecastHistoryResponse,
    summary="Riwayat prediksi dibandingkan realisasi",
)
def forecast_history(
    current_user: CurrentUser,
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ForecastHistoryResponse:
    items = forecast_service.list_forecast_history(
        session,
        user_id=current_user.id,
        hari_ini=_tanggal_pengguna(current_user.timezone),
        limit=limit,
        offset=offset,
    )
    return ForecastHistoryResponse.model_validate({"items": items, "total": len(items)})

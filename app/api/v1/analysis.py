"""Endpoint analisis pengeluaran (Tahap 15).

- ``GET /api/v1/analysis/spending``   tren per kategori
- ``GET /api/v1/analysis/anomalies``  transaksi tidak wajar
- ``GET /api/v1/analysis/savings``    peluang penghematan
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, HTTPException, Query

from app.api.deps import AIClientDep, CurrentUser, SessionDep
from app.schemas.analysis import (
    AnomaliesResponse,
    SavingsResponse,
    SpendingAnalysisResponse,
)
from app.services import analysis_service
from app.services.analysis_service import AnalysisError

router = APIRouter(prefix="/analysis", tags=["analisis"])


def _raise_http(exc: AnalysisError) -> None:
    raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


def _tanggal_pengguna(timezone: str) -> date:
    try:
        zona = ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError, KeyError):
        zona = ZoneInfo("Asia/Jakarta")
    return datetime.now(zona).date()


@router.get(
    "/spending",
    response_model=SpendingAnalysisResponse,
    summary="Analisis tren pengeluaran per kategori",
)
def analysis_spending(
    current_user: CurrentUser,
    session: SessionDep,
    periode: Annotated[
        str | None, Query(alias="period", description="Contoh: 3_months, bulan-ini")
    ] = None,
    tanggal_dari: Annotated[date | None, Query(alias="from")] = None,
    tanggal_sampai: Annotated[date | None, Query(alias="to")] = None,
    ai_client: AIClientDep = None,
) -> SpendingAnalysisResponse:
    try:
        data = analysis_service.build_spending_analysis(
            session,
            user_id=current_user.id,
            currency=current_user.currency,
            hari_ini=_tanggal_pengguna(current_user.timezone),
            nama_periode=periode,
            tanggal_dari=tanggal_dari,
            tanggal_sampai=tanggal_sampai,
            ai_client=ai_client,
        )
    except AnalysisError as exc:
        _raise_http(exc)
    return SpendingAnalysisResponse.model_validate(data)


@router.get(
    "/anomalies",
    response_model=AnomaliesResponse,
    summary="Deteksi transaksi tidak wajar",
)
def analysis_anomalies(
    current_user: CurrentUser,
    session: SessionDep,
    periode: Annotated[str | None, Query(alias="period")] = None,
    tanggal_dari: Annotated[date | None, Query(alias="from")] = None,
    tanggal_sampai: Annotated[date | None, Query(alias="to")] = None,
    ai_client: AIClientDep = None,
) -> AnomaliesResponse:
    try:
        data = analysis_service.build_anomalies(
            session,
            user_id=current_user.id,
            currency=current_user.currency,
            hari_ini=_tanggal_pengguna(current_user.timezone),
            nama_periode=periode,
            tanggal_dari=tanggal_dari,
            tanggal_sampai=tanggal_sampai,
            ai_client=ai_client,
        )
    except AnalysisError as exc:
        _raise_http(exc)
    return AnomaliesResponse.model_validate(data)


@router.get(
    "/savings",
    response_model=SavingsResponse,
    summary="Peluang penghematan",
)
def analysis_savings(
    current_user: CurrentUser,
    session: SessionDep,
    periode: Annotated[str | None, Query(alias="period")] = None,
    tanggal_dari: Annotated[date | None, Query(alias="from")] = None,
    tanggal_sampai: Annotated[date | None, Query(alias="to")] = None,
    ai_client: AIClientDep = None,
) -> SavingsResponse:
    try:
        data = analysis_service.build_savings(
            session,
            user_id=current_user.id,
            currency=current_user.currency,
            hari_ini=_tanggal_pengguna(current_user.timezone),
            nama_periode=periode,
            tanggal_dari=tanggal_dari,
            tanggal_sampai=tanggal_sampai,
            ai_client=ai_client,
        )
    except AnalysisError as exc:
        _raise_http(exc)
    return SavingsResponse.model_validate(data)

"""Endpoint dashboard keuangan.

Tiga endpoint yang dipakai aplikasi untuk menampilkan ringkasan:

- ``GET /dashboard/summary``      ringkasan utama
- ``GET /dashboard/by-category``  rincian per kategori
- ``GET /dashboard/trend``        deret waktu untuk grafik

Semua angka dihitung backend oleh mesin perhitungan (Tahap 7). Lapisan ini
hanya menerjemahkan permintaan HTTP menjadi pemanggilan service. Tidak ada
rumus uang di sini, dan tidak ada panggilan AI.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, HTTPException, Query

from app.api.deps import CurrentUser, SessionDep
from app.schemas.dashboard import (
    CategoryBreakdownResponse,
    DashboardSummary,
    TrendResponse,
)
from app.services import dashboard_service
from app.services.dashboard_service import DashboardError

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


def _raise_http(exc: DashboardError) -> None:
    """Ubah DashboardError menjadi jawaban HTTP dengan pesan bahasa Indonesia."""
    raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


def _tanggal_pengguna(timezone: str) -> date:
    """Tanggal hari ini di zona waktu pengguna."""
    try:
        zona = ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError, KeyError):
        zona = ZoneInfo("Asia/Jakarta")
    return datetime.now(zona).date()


@router.get("/summary", response_model=DashboardSummary, summary="Ringkasan keuangan")
def dashboard_summary(
    current_user: CurrentUser,
    session: SessionDep,
    periode: Annotated[
        str | None,
        Query(
            alias="period",
            description="Nama periode, contoh: bulan-ini, bulan-lalu, 3-bulan, 7-hari",
        ),
    ] = None,
    tanggal_dari: Annotated[
        date | None, Query(alias="from", description="Tanggal awal (pakai bersama 'to')")
    ] = None,
    tanggal_sampai: Annotated[
        date | None, Query(alias="to", description="Tanggal akhir (pakai bersama 'from')")
    ] = None,
) -> DashboardSummary:
    """Ringkasan pemasukan, pengeluaran, arus kas bersih, dan saldo."""
    try:
        data = dashboard_service.build_summary(
            session,
            user_id=current_user.id,
            currency=current_user.currency,
            hari_ini=_tanggal_pengguna(current_user.timezone),
            nama_periode=periode,
            tanggal_dari=tanggal_dari,
            tanggal_sampai=tanggal_sampai,
        )
    except DashboardError as exc:
        _raise_http(exc)

    return DashboardSummary.model_validate(data)


@router.get(
    "/by-category",
    response_model=CategoryBreakdownResponse,
    summary="Rincian per kategori",
)
def dashboard_by_category(
    current_user: CurrentUser,
    session: SessionDep,
    tipe: Annotated[
        str | None, Query(alias="type", description="income atau expense (default: expense)")
    ] = None,
    periode: Annotated[
        str | None, Query(alias="period", description="Nama periode, contoh: bulan-ini")
    ] = None,
    tanggal_dari: Annotated[date | None, Query(alias="from")] = None,
    tanggal_sampai: Annotated[date | None, Query(alias="to")] = None,
) -> CategoryBreakdownResponse:
    """Rincian jumlah uang per kategori, dari yang terbesar."""
    try:
        data = dashboard_service.build_by_category(
            session,
            user_id=current_user.id,
            currency=current_user.currency,
            hari_ini=_tanggal_pengguna(current_user.timezone),
            tipe="expense" if tipe is None else tipe,
            nama_periode=periode,
            tanggal_dari=tanggal_dari,
            tanggal_sampai=tanggal_sampai,
        )
    except DashboardError as exc:
        _raise_http(exc)

    return CategoryBreakdownResponse.model_validate(data)


@router.get("/trend", response_model=TrendResponse, summary="Tren keuangan")
def dashboard_trend(
    current_user: CurrentUser,
    session: SessionDep,
    granularitas: Annotated[
        str | None,
        Query(alias="granularity", description="day, week, atau month (default: otomatis)"),
    ] = None,
    periode: Annotated[
        str | None, Query(alias="period", description="Nama periode, contoh: bulan-ini")
    ] = None,
    tanggal_dari: Annotated[date | None, Query(alias="from")] = None,
    tanggal_sampai: Annotated[date | None, Query(alias="to")] = None,
) -> TrendResponse:
    """Deret waktu pemasukan dan pengeluaran, siap digambar."""
    try:
        data = dashboard_service.build_trend(
            session,
            user_id=current_user.id,
            currency=current_user.currency,
            hari_ini=_tanggal_pengguna(current_user.timezone),
            granularitas=granularitas,
            nama_periode=periode,
            tanggal_dari=tanggal_dari,
            tanggal_sampai=tanggal_sampai,
        )
    except DashboardError as exc:
        _raise_http(exc)

    return TrendResponse.model_validate(data)

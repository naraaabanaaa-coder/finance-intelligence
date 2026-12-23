"""Akses database untuk tabel ``forecasts`` (Tahap 16)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Forecast


def create_forecast(session: Session, *, data: dict[str, Any]) -> Forecast:
    """Simpan satu catatan prediksi arus kas."""
    forecast = Forecast(**data)
    session.add(forecast)
    session.flush()
    return forecast


def list_forecasts(
    session: Session, *, user_id: str, limit: int = 50, offset: int = 0
) -> list[Forecast]:
    """Daftar riwayat prediksi milik pengguna, terbaru lebih dulu."""
    stmt = (
        select(Forecast)
        .where(Forecast.user_id == user_id)
        .order_by(Forecast.created_at.desc(), Forecast.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(session.scalars(stmt))


def update_forecast_actual(
    session: Session, forecast: Forecast, *, actual_net_minor: int
) -> Forecast:
    """Isi realisasi arus kas setelah periode prediksi selesai."""
    forecast.actual_net_minor = actual_net_minor
    session.flush()
    return forecast

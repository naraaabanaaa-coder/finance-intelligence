"""Bentuk data untuk prediksi arus kas dan pola berulang (Tahap 16)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class RecurringRuleResponse(BaseModel):
    """Satu pola transaksi berulang (usulan atau sudah dikonfirmasi)."""

    id: str
    account_id: str
    category_id: str | None = None
    category_name: str | None = None
    type: str
    amount_minor: int
    currency: str
    description: str | None = None
    frequency: str
    interval: int
    day_of_month: int | None = None
    start_date: date
    end_date: date | None = None
    last_seen_at: date | None = None
    is_confirmed: bool


class RecurringListResponse(BaseModel):
    """Jawaban ``GET /api/v1/forecast/recurring``."""

    items: list[RecurringRuleResponse]
    confirmed_count: int
    pending_confirmation_count: int
    note: str = Field(default="Pola yang belum dikonfirmasi tidak akan dipakai untuk prediksi.")


class ForecastHorizon(BaseModel):
    """Rentang periode prediksi."""

    model_config = ConfigDict(populate_by_name=True)

    from_date: date = Field(serialization_alias="from")
    to_date: date = Field(serialization_alias="to")
    days: int


class ForecastScenario(BaseModel):
    """Satu skenario prediksi arus kas."""

    net_minor: int
    end_balance_minor: int


class ForecastScenarios(BaseModel):
    """Tiga skenario prediksi: pesimis < wajar < optimis."""

    pessimistic: ForecastScenario
    expected: ForecastScenario
    optimistic: ForecastScenario


class ForecastNarrative(BaseModel):
    """Ringkasan naratif opsional dari AI."""

    available: bool
    text: str | None = None
    generated_by: str | None = None
    disclaimer: str | None = None
    reason: str | None = None


class CashflowForecastInsufficientResponse(BaseModel):
    """Jawaban saat data belum cukup — sengaja TANPA satu pun angka prediksi."""

    status: Literal["insufficient_data"] = "insufficient_data"
    message: str
    data_months_available: float
    data_months_required: int
    estimated_ready_date: date | None = None


class CashflowForecastOkResponse(BaseModel):
    """Jawaban prediksi arus kas saat data mencukupi."""

    status: Literal["ok"] = "ok"
    forecast_id: str
    horizon: ForecastHorizon
    currency: str
    current_balance_minor: int
    data_months_used: int
    scenarios: ForecastScenarios
    assumptions: list[str]
    warnings: list[str] = Field(default_factory=list)
    narrative: ForecastNarrative
    calculated_by: str = "app"
    method: str = "recurring_plus_average"


class ForecastHistoryItem(BaseModel):
    """Satu catatan riwayat prediksi dibandingkan kenyataan."""

    id: str
    horizon_start: date
    horizon_end: date
    method: str
    assumptions: list[str]
    data_months_used: int
    predicted_net_low_minor: int
    predicted_net_minor: int
    predicted_net_high_minor: int
    currency: str
    actual_net_minor: int | None = None
    error_minor: int | None = None
    within_range: bool | None = None
    created_at: datetime


class ForecastHistoryResponse(BaseModel):
    """Jawaban ``GET /api/v1/forecast/history``."""

    items: list[ForecastHistoryItem]
    total: int


__all__ = [
    "CashflowForecastInsufficientResponse",
    "CashflowForecastOkResponse",
    "ForecastHistoryItem",
    "ForecastHistoryResponse",
    "ForecastHorizon",
    "ForecastNarrative",
    "ForecastScenario",
    "ForecastScenarios",
    "RecurringListResponse",
    "RecurringRuleResponse",
]

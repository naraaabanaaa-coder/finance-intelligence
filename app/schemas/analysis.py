"""Bentuk data untuk analisis pengeluaran (Tahap 15).

Semua angka berasal dari mesin perhitungan deterministik (Tahap 7). Setiap
wawasan mencantumkan ``basis`` supaya pengguna selalu tahu mana yang dihitung
kode (``deterministic``) dan mana yang berupa narasi AI (``ai``).
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.dashboard import PeriodInfo

BasisType = Literal["deterministic", "ai"]
TrendDirection = Literal["up", "down", "flat", "insufficient_data"]


class InsightItem(BaseModel):
    """Satu butir wawasan dengan penanda asal yang jelas."""

    text: str
    basis: BasisType = Field(
        description="'deterministic' (dihitung kode) atau 'ai' (narasi dari angka jadi)"
    )
    disclaimer: str | None = None


class InsightsBlock(BaseModel):
    """Kumpulan wawasan untuk sebuah respons analisis."""

    available: bool
    items: list[InsightItem] = Field(default_factory=list)
    reason: str | None = None


class CategorySpendingTrend(BaseModel):
    """Tren satu kategori pengeluaran dibanding periode sebelumnya."""

    category_id: str | None
    name: str
    amount_minor: int
    transaction_count: int
    share_percent: float | None = None
    previous_amount_minor: int | None = None
    change_percent: float | None = None
    trend: TrendDirection


class SpendingAnalysisResponse(BaseModel):
    """Jawaban ``GET /api/v1/analysis/spending``."""

    status: Literal["ok", "insufficient_data"]
    period: PeriodInfo
    previous_period: PeriodInfo | None = None
    is_comparable: bool = Field(
        description="False jika panjang periode berjalan belum sebanding dengan pembanding"
    )
    comparison_note: str | None = None
    currency: str
    total_expense_minor: int
    previous_total_expense_minor: int | None = None
    largest_category: CategorySpendingTrend | None = None
    by_category: list[CategorySpendingTrend] = Field(default_factory=list)
    insights: InsightsBlock
    calculated_by: str = Field(default="app")
    generated_at: datetime


class AnomalyItem(BaseModel):
    """Satu transaksi pengeluaran yang menyimpang dari kebiasaan pengguna."""

    transaction_id: str
    occurred_at: datetime
    amount_minor: int
    currency: str
    category_id: str | None = None
    category_name: str
    description: str | None = None
    baseline_average_minor: int
    ratio_to_baseline: float
    explanation: str
    basis: BasisType = "deterministic"


class AnomaliesResponse(BaseModel):
    """Jawaban ``GET /api/v1/analysis/anomalies``."""

    status: Literal["ok", "insufficient_data"]
    period: PeriodInfo
    currency: str
    items: list[AnomalyItem] = Field(default_factory=list)
    message: str | None = None
    insights: InsightsBlock
    calculated_by: str = Field(default="app")
    generated_at: datetime


class SavingOpportunityItem(BaseModel):
    """Satu peluang penghematan yang disajikan dengan nada tidak menghakimi."""

    category_id: str | None = None
    category_name: str
    amount_minor: int
    reason: str
    suggestion: str
    basis: BasisType = "deterministic"


class SavingsResponse(BaseModel):
    """Jawaban ``GET /api/v1/analysis/savings``."""

    status: Literal["ok", "insufficient_data"]
    period: PeriodInfo
    currency: str
    items: list[SavingOpportunityItem] = Field(default_factory=list)
    message: str | None = None
    insights: InsightsBlock
    calculated_by: str = Field(default="app")
    generated_at: datetime


__all__ = [
    "AnomaliesResponse",
    "AnomalyItem",
    "CategorySpendingTrend",
    "InsightItem",
    "InsightsBlock",
    "SavingOpportunityItem",
    "SavingsResponse",
    "SpendingAnalysisResponse",
]

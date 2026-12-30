"""Bentuk data untuk perencanaan bulanan dan realisasi uang masuk/keluar."""

from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class PlanEntryType(StrEnum):
    """Jenis pos rencana atau realisasi."""

    INCOME = "income"
    EXPENSE = "expense"


PLAN_TYPE_LABELS_ID = {
    PlanEntryType.INCOME: "Pemasukan",
    PlanEntryType.EXPENSE: "Pengeluaran",
}


class MonthlyPlanCreate(BaseModel):
    """Data saat membuat rencana bulanan baru."""

    year: int = Field(ge=2000, le=2100, description="Tahun rencana, contoh: 2027")
    month: int = Field(ge=1, le=12, description="Bulan rencana (1-12)")
    title: str | None = Field(default=None, max_length=120, description="Judul opsional rencana")
    notes: str | None = Field(default=None, max_length=2000, description="Catatan rencana")


class MonthlyPlanUpdate(BaseModel):
    """Data saat mengubah judul/catatan rencana bulanan."""

    title: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=2000)


class MonthlyPlanCopyRequest(BaseModel):
    """Salin seluruh pos rencana dari bulan lain."""

    source_year: int = Field(ge=2000, le=2100)
    source_month: int = Field(ge=1, le=12)


class MonthlyPlanItemCreate(BaseModel):
    """Data saat menambah pos rencana pemasukan/pengeluaran."""

    account_id: str = Field(min_length=1, max_length=40, description="ID kantong/akun")
    category_id: str | None = Field(default=None, max_length=40)
    type: PlanEntryType = Field(description="income atau expense")
    name: str = Field(min_length=1, max_length=120, description="Nama pos rencana")
    planned_amount_minor: int = Field(gt=0, description="Nominal rencana, satuan terkecil (> 0)")
    notes: str | None = Field(default=None, max_length=255)
    sort_order: int = Field(default=0, ge=0, le=10000)


class MonthlyPlanItemUpdate(BaseModel):
    """Data saat mengubah pos rencana."""

    account_id: str | None = Field(default=None, min_length=1, max_length=40)
    category_id: str | None = Field(default=None, max_length=40)
    type: PlanEntryType | None = None
    name: str | None = Field(default=None, min_length=1, max_length=120)
    planned_amount_minor: int | None = Field(default=None, gt=0)
    notes: str | None = Field(default=None, max_length=255)
    sort_order: int | None = Field(default=None, ge=0, le=10000)


class MonthlyPlanRealizationCreate(BaseModel):
    """Data saat mencatat realisasi uang masuk/keluar."""

    plan_item_id: str | None = Field(
        default=None,
        max_length=40,
        description="ID pos rencana (opsional; kosongkan untuk realisasi di luar rencana)",
    )
    account_id: str | None = Field(
        default=None,
        max_length=40,
        description="ID kantong/akun (bila kosong dan terhubung ke pos, ikut kantong pos)",
    )
    type: PlanEntryType | None = Field(
        default=None,
        description="income atau expense (wajib jika tidak terhubung ke pos rencana)",
    )
    amount_minor: int = Field(gt=0, description="Nominal realisasi, satuan terkecil (> 0)")
    occurred_on: date | None = Field(
        default=None,
        description="Tanggal uang masuk/keluar (default: hari ini atau tanggal awal bulan rencana)",
    )
    description: str | None = Field(default=None, max_length=255)


class MonthlyPlanRealizationUpdate(BaseModel):
    """Data saat mengubah catatan realisasi."""

    plan_item_id: str | None = Field(default=None, max_length=40)
    account_id: str | None = Field(default=None, min_length=1, max_length=40)
    type: PlanEntryType | None = None
    amount_minor: int | None = Field(default=None, gt=0)
    occurred_on: date | None = None
    description: str | None = Field(default=None, max_length=255)


class PlanSummaryResponse(BaseModel):
    """Ringkasan angka rencana vs realisasi (dihitung backend dengan Decimal)."""

    planned_income_minor: int
    actual_income_minor: int
    income_diff_minor: int = Field(description="actual_income - planned_income")
    income_progress_percent: float | None = None
    planned_expense_minor: int
    actual_expense_minor: int
    expense_diff_minor: int = Field(description="actual_expense - planned_expense")
    expense_remaining_minor: int = Field(description="planned_expense - actual_expense")
    expense_progress_percent: float | None = None
    planned_net_minor: int
    actual_net_minor: int
    unplanned_income_minor: int
    unplanned_expense_minor: int
    item_count: int
    realization_count: int


class MonthlyPlanItemResponse(BaseModel):
    """Satu pos rencana lengkap dengan angka realisasi yang sudah dihitung."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    plan_id: str
    account_id: str
    account_name: str
    account_type: str
    account_color: str | None = None
    category_id: str | None = None
    category_name: str | None = None
    type: str
    type_label: str
    name: str
    planned_amount_minor: int
    actual_amount_minor: int
    remaining_amount_minor: int
    progress_percent: float | None = None
    realization_count: int
    is_over_budget: bool
    is_achieved: bool
    notes: str | None = None
    sort_order: int
    created_at: datetime


class MonthlyPlanRealizationResponse(BaseModel):
    """Satu catatan realisasi uang masuk atau keluar."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    plan_id: str
    plan_item_id: str | None = None
    plan_item_name: str | None = None
    account_id: str
    account_name: str
    account_color: str | None = None
    type: str
    type_label: str
    amount_minor: int
    occurred_on: date
    description: str | None = None
    created_at: datetime


class PocketPlanBreakdownResponse(BaseModel):
    """Ringkasan rencana dan realisasi per kantong dalam satu bulan."""

    account_id: str
    account_name: str
    account_type: str
    account_type_label: str
    account_icon: str | None = None
    account_color: str | None = None
    planned_income_minor: int
    planned_expense_minor: int
    planned_net_minor: int
    actual_income_minor: int
    actual_expense_minor: int
    actual_net_minor: int
    expense_remaining_minor: int


class MonthlyPlanOverviewResponse(BaseModel):
    """Ringkasan satu bulan untuk daftar rencana."""

    id: str
    year: int
    month: int
    month_label: str
    title: str | None = None
    notes: str | None = None
    currency: str
    summary: PlanSummaryResponse
    created_at: datetime
    updated_at: datetime


class MonthlyPlanListResponse(BaseModel):
    """Daftar rencana bulanan pengguna."""

    items: list[MonthlyPlanOverviewResponse]
    total: int


class MonthlyPlanDetailResponse(BaseModel):
    """Detail lengkap rencana bulanan: ringkasan, pos rencana, per kantong, dan realisasi."""

    id: str
    year: int
    month: int
    month_label: str
    title: str | None = None
    notes: str | None = None
    currency: str
    summary: PlanSummaryResponse
    items: list[MonthlyPlanItemResponse]
    pocket_breakdown: list[PocketPlanBreakdownResponse]
    realizations: list[MonthlyPlanRealizationResponse]
    created_at: datetime
    updated_at: datetime
    calculated_by: str = Field(default="app")


class CopyItemsResponse(BaseModel):
    """Jawaban penyalinan pos rencana dari bulan lain."""

    copied_count: int
    plan: MonthlyPlanDetailResponse

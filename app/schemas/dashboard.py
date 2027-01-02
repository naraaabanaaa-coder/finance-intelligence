"""Bentuk data untuk dashboard keuangan.

Semua angka di sini dihitung backend (mesin perhitungan Tahap 7). Aplikasi
tidak boleh menghitung ulang — dia hanya menampilkan.

Tempat untuk ringkasan naratif AI sudah disediakan (``narrative``), tapi di
Tahap 8 isinya selalu ``available: false``. Yang mengisi comes later adalah
Tahap 9.
"""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class PeriodInfo(BaseModel):
    """Periode laporan yang sedang ditampilkan."""

    model_config = ConfigDict(populate_by_name=True)

    from_date: date = Field(serialization_alias="from", description="Tanggal awal periode")
    to_date: date = Field(serialization_alias="to", description="Tanggal akhir periode")
    label: str = Field(description="Nama periode dalam bahasa Indonesia")


class ComparisonInfo(BaseModel):
    """Perbandingan dengan periode sebelumnya.

    Kalau periode sebelumnya tidak punya data, ``available`` bernilai False
    dan ada ``reason`` berbahasa Indonesia. Angka nol di sini berarti "belum
    bisa dibandingkan", bukan "tidak ada perubahan".
    """

    available: bool
    previous_period: PeriodInfo | None = None
    income_change_percent: float | None = None
    expense_change_percent: float | None = None
    reason: str | None = Field(default=None, description="Alasan kalau perbandingan tidak tersedia")


class NarrativeInfo(BaseModel):
    """Tempat ringkasan naratif.

    Diisi AI pada Tahap 9. Sampai saat itu, ``available`` selalu False.
    """

    available: bool
    text: str | None = None
    generated_by: str | None = None
    disclaimer: str | None = None
    reason: str | None = Field(default=None, description="Alasan kalau ringkasan tidak tersedia")


class PocketBalanceItem(BaseModel):
    """Ringkasan saldo satu kantong aktif di dashboard utama."""

    id: str
    name: str
    type: str
    type_label: str
    currency: str = "IDR"
    balance_minor: int
    icon: str | None = None
    color: str | None = None


class PocketSummaryInfo(BaseModel):
    """Ringkasan saldo Kantong Utama, Kantong Cash, dan seluruh kantong."""

    total_balance_minor: int = 0
    main_pocket_balance_minor: int = 0
    cash_pocket_balance_minor: int = 0
    has_main_pocket: bool = False
    has_cash_pocket: bool = False
    pockets: list[PocketBalanceItem] = Field(default_factory=list)


class DashboardSummary(BaseModel):
    """Ringkasan utama keuangan untuk satu periode."""

    period: PeriodInfo
    currency: str
    income_minor: int = Field(description="Total pemasukan tersimpan")
    expense_minor: int = Field(description="Total pengeluaran tersimpan")
    net_minor: int = Field(description="Arus kas bersih: pemasukan − pengeluaran")
    total_balance_minor: int = Field(description="Saldo seluruh akun pengguna")
    pocket_summary: PocketSummaryInfo | None = Field(
        default=None, description="Ringkasan saldo per kantong (Utama, Cash, dll.)"
    )
    transaction_count: int
    comparison: ComparisonInfo
    narrative: NarrativeInfo
    calculated_by: str = Field(default="app", description="Siapa yang menghitung angka")
    generated_at: datetime


class CategoryBreakdownItem(BaseModel):
    """Satu kategori dalam rincian pengeluaran/pemasukan."""

    category_id: str | None
    name: str
    amount_minor: int
    transaction_count: int
    share_percent: float | None = Field(
        default=None, description="Porsi terhadap total, dalam persen"
    )


class CategoryBreakdownResponse(BaseModel):
    """Rincian per kategori untuk satu periode."""

    period: PeriodInfo
    currency: str
    type: str = Field(description="income atau expense")
    total_minor: int
    items: list[CategoryBreakdownItem]
    calculated_by: str = Field(default="app")


class TrendPoint(BaseModel):
    """Satu titik dalam deret waktu."""

    model_config = ConfigDict(populate_by_name=True)

    tanggal: date = Field(serialization_alias="date", description="Tanggal awal titik ini")
    label: str = Field(description="Label titik dalam bahasa Indonesia")
    income_minor: int
    expense_minor: int
    net_minor: int


class TrendResponse(BaseModel):
    """Deret waktu untuk digambar di grafik."""

    period: PeriodInfo
    currency: str
    granularity: str = Field(description="day, week, atau month")
    points: list[TrendPoint]
    calculated_by: str = Field(default="app")


__all__ = [
    "CategoryBreakdownItem",
    "CategoryBreakdownResponse",
    "ComparisonInfo",
    "DashboardSummary",
    "NarrativeInfo",
    "PeriodInfo",
    "PocketBalanceItem",
    "PocketSummaryInfo",
    "TrendPoint",
    "TrendResponse",
]

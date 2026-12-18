"""Periode waktu untuk laporan keuangan.

Satu tempat yang menentukan "periode bulan ini", "3 bulan terakhir", dan
sebagainya, supaya dashboard, analisis, dan prediksi memakai definisi yang sama.

Semua fungsi menerima ``today`` secara terbuka (tidak mengambil waktu sistem
sendiri). Ini membuat hasilnya bisa diuji tanpa bergantung waktu nyata.
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta

# Nama periode yang bisa dipakai, dengan alias bahasa Indonesia dan Inggris.
# Nilai: (jenis, panjang dalam hari, panjang dalam bulan).
#   jenis "day"     -> satu hari
#   jenis "week"    -> satu minggu (Senin sampai Minggu)
#   jenis "month"   -> satu bulan kalender
#   jenis "year"    -> satu tahun kalender
#   jenis "rolling" -> rentang bergulir (N hari terakhir / N bulan terakhir)
_PERIOD_NAMES: dict[str, tuple[str, int, int]] = {
    "hari-ini": ("day", 1, 0),
    "today": ("day", 1, 0),
    "kemarin": ("day", 1, 0),
    "yesterday": ("day", 1, 0),
    "minggu-ini": ("week", 7, 0),
    "this-week": ("week", 7, 0),
    "minggu-lalu": ("week", 7, 0),
    "last-week": ("week", 7, 0),
    "bulan-ini": ("month", 0, 1),
    "this-month": ("month", 0, 1),
    "this_month": ("month", 0, 1),
    "bulan-lalu": ("month", 0, 1),
    "last-month": ("month", 0, 1),
    "last_month": ("month", 0, 1),
    "tahun-ini": ("year", 0, 12),
    "year-to-date": ("year", 0, 12),
    "tahun-lalu": ("year", 0, 12),
    "last-year": ("year", 0, 12),
    "last_year": ("year", 0, 12),
    "7-hari": ("rolling", 7, 0),
    "last-7-days": ("rolling", 7, 0),
    "14-hari": ("rolling", 14, 0),
    "last-14-days": ("rolling", 14, 0),
    "30-hari": ("rolling", 30, 0),
    "last-30-days": ("rolling", 30, 0),
    "90-hari": ("rolling", 90, 0),
    "last-90-days": ("rolling", 90, 0),
    "3-bulan": ("rolling", 0, 3),
    "3_months": ("rolling", 0, 3),
    "last-3-months": ("rolling", 0, 3),
    "6-bulan": ("rolling", 0, 6),
    "6_months": ("rolling", 0, 6),
    "last-6-months": ("rolling", 0, 6),
    "12-bulan": ("rolling", 0, 12),
    "12_months": ("rolling", 0, 12),
    "last-12-months": ("rolling", 0, 12),
}


class PeriodError(Exception):
    """Kegunaan nama periode, dengan pesan aman untuk pengguna."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


@dataclass(frozen=True)
class Period:
    """Satu periode laporan.

    ``start`` dan ``end`` keduanya inklusif: transaksi pada tanggal ``end``
    ikut terhitung.
    """

    name: str
    start: date
    end: date
    kind: str = "rolling"
    span_days: int = 0
    span_months: int = 0

    @property
    def days(self) -> int:
        """Jumlah hari dalam periode (inklusive)."""
        return (self.end - self.start).days + 1

    def contains(self, day: date) -> bool:
        """True kalau tanggal ini berada di dalam periode."""
        return self.start <= day <= self.end

    def previous(self) -> Period:
        """Periode sebelumnya — pembanding untuk perbandingan periode."""
        if self.kind == "day":
            hari = self.start - timedelta(days=1)
            return Period(
                name=f"{self.name}-sebelumnya",
                start=hari,
                end=hari,
                kind="day",
                span_days=1,
            )

        if self.kind == "week":
            return Period(
                name=f"{self.name}-sebelumnya",
                start=self.start - timedelta(days=7),
                end=self.end - timedelta(days=7),
                kind="week",
                span_days=7,
            )

        if self.kind == "month":
            awal, akhir = _bulan_sebelumnya(self.start)
            return Period(
                name=f"{self.name}-sebelumnya",
                start=awal,
                end=akhir,
                kind="month",
                span_months=1,
            )

        if self.kind == "year":
            tahun = self.start.year - 1
            return Period(
                name=f"{self.name}-sebelumnya",
                start=date(tahun, 1, 1),
                end=date(tahun, 12, 31),
                kind="year",
                span_months=12,
            )

        # Periode bergulir: geser mundur sebesar panjangnya sendiri.
        if self.span_months:
            # "3 bulan terakhir" -> pembandingnya adalah tiga bulan penuh
            # sebelum periode ini dimulai (misalnya 1 Juli sampai 30 September).
            awal = _awal_bulan(_tambah_bulan(self.start, -self.span_months))
            akhir = self.start - timedelta(days=1)
        else:
            geser = timedelta(days=self.span_days)
            awal = self.start - geser
            akhir = self.end - geser

        return Period(
            name=f"{self.name}-sebelumnya",
            start=awal,
            end=akhir,
            kind="rolling",
            span_days=self.span_days,
            span_months=self.span_months,
        )


def _akhir_bulan(year: int, month: int) -> date:
    """Tanggal terakhir pada bulan tertentu."""
    return date(year, month, calendar.monthrange(year, month)[1])


def _bulan_sebelumnya(sehari: date) -> tuple[date, date]:
    """Batas awal & akhir bulan sebelum bulan berisi ``sehari``."""
    if sehari.month == 1:
        tahun, bulan = sehari.year - 1, 12
    else:
        tahun, bulan = sehari.year, sehari.month - 1

    return date(tahun, bulan, 1), _akhir_bulan(tahun, bulan)


def _tambah_bulan(sehari: date, jumlah: int) -> date:
    """Geser tanggal sejumlah bulan, tetap pada tanggal yang valid.

    Contoh: 31 Januari digeser mundur 1 bulan jadi 31 Desember, bukan
    "31 Februari" yang tidak ada.
    """
    total = sehari.month - 1 + jumlah
    tahun = sehari.year + total // 12
    bulan = total % 12 + 1
    return date(tahun, bulan, min(sehari.day, calendar.monthrange(tahun, bulan)[1]))


def _awal_bulan(sehari: date) -> date:
    """Tanggal pertama bulan yang memuat ``sehari``."""
    return date(sehari.year, sehari.month, 1)


def resolve_period(name: str | None, *, today: date) -> Period:
    """Ubah nama periode menjadi batas tanggal.

    Contoh: ``resolve_period("bulan-ini", today=date(2026, 12, 18))`` memberi
    1 Desember 2026 sampai 31 Desember 2026.
    """
    kunci = (name or "bulan-ini").strip().lower()

    if kunci not in _PERIOD_NAMES:
        raise PeriodError(
            f"Periode '{name}' tidak dikenal. "
            "Pilihan yang tersedia: bulan-ini, bulan-lalu, 7-hari, 3-bulan, dan lainnya."
        )

    jenis, span_hari, span_bulan = _PERIOD_NAMES[kunci]

    if jenis == "day":
        hari = today - timedelta(days=1) if kunci in {"kemarin", "yesterday"} else today
        return Period(name=kunci, start=hari, end=hari, kind="day", span_days=1, span_months=0)

    if jenis == "week":
        # Minggu dimulai hari Senin.
        awal = today - timedelta(days=today.weekday())
        akhir = awal + timedelta(days=6)
        if kunci in {"minggu-lalu", "last-week"}:
            awal -= timedelta(days=7)
            akhir -= timedelta(days=7)
        return Period(name=kunci, start=awal, end=akhir, kind="week", span_days=7, span_months=0)

    if jenis == "month":
        if kunci in {"bulan-lalu", "last-month"}:
            awal, akhir = _bulan_sebelumnya(today)
        else:
            awal = _awal_bulan(today)
            akhir = _akhir_bulan(today.year, today.month)
        return Period(name=kunci, start=awal, end=akhir, kind="month", span_days=0, span_months=1)

    if jenis == "year":
        tahun = today.year - 1 if kunci in {"tahun-lalu", "last-year", "last_year"} else today.year
        return Period(
            name=kunci,
            start=date(tahun, 1, 1),
            end=date(tahun, 12, 31),
            kind="year",
            span_days=0,
            span_months=12,
        )

    # Periode bergulir: "7 hari terakhir" = 7 hari yang berakhir hari ini.
    if span_bulan:
        # "3 bulan terakhir" = dari awal bulan berjalan mundur 2 bulan.
        awal = _awal_bulan(_tambah_bulan(today, -(span_bulan - 1)))
        return Period(
            name=kunci,
            start=awal,
            end=today,
            kind="rolling",
            span_days=0,
            span_months=span_bulan,
        )

    awal = today - timedelta(days=span_hari - 1)
    return Period(
        name=kunci,
        start=awal,
        end=today,
        kind="rolling",
        span_days=span_hari,
        span_months=0,
    )


def period_from_range(start: date, end: date) -> Period:
    """Buat periode dari rentang tanggal bebas (misalnya filter ``from``/``to``)."""
    if start > end:
        raise PeriodError("Tanggal awal periode tidak boleh melewati tanggal akhir.")
    return Period(
        name="rentang-bebas",
        start=start,
        end=end,
        kind="rolling",
        span_days=(end - start).days + 1,
        span_months=0,
    )


__all__ = [
    "Period",
    "PeriodError",
    "period_from_range",
    "resolve_period",
]

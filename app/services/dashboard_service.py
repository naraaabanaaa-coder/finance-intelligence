"""Aturan bisnis untuk dashboard keuangan.

Aturan utama modul ini: **tidak ada rumus baru di sini**. Semua angka
mengambil hasil dari mesin perhitungan Tahap 7 (``app/services/calculator.py``
dan ``app/services/periods.py``). Modul ini hanya:

- mengambil transaksi tersimpan milik pengguna,
- menerjemahkannya menjadi baris hitung (``AmountRow``),
- memanggil mesin perhitungan,
- menyusun jawaban yang jujur soal keterbatasan data.

Tidak ada panggilan AI di tahap ini.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.errors import ErrorCode
from app.models import Transaction
from app.repositories import account_repository, transaction_repository
from app.services import account_service, calculator, periods
from app.services.calculator import AmountRow
from app.services.periods import Period

# Label bulan dalam bahasa Indonesia, untuk judul periode.
_NAMA_BULAN = (
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember",
)

# Label jenis transaksi dalam bahasa Indonesia.
_LABEL_TIPE = {
    calculator.TIPE_PEMASUKAN: "Pemasukan",
    calculator.TIPE_PENGELUARAN: "Pengeluaran",
}


class DashboardError(Exception):
    """Kegagalan aturan bisnis dashboard, dengan pesan aman untuk pengguna."""

    def __init__(
        self,
        message: str,
        *,
        code: ErrorCode = ErrorCode.VALIDATION_ERROR,
        status_code: int = 422,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------


def _ke_amount_row(transaksi: Transaction) -> AmountRow:
    """Ubah transaksi tersimpan menjadi baris hitung.

    Tanggal diambil dari ``occurred_at`` (waktu lokal pengguna), karena itu
    yang dilihat pengguna di aplikasinya.
    """
    kategori = transaksi.category
    return AmountRow(
        type=transaksi.type,
        amount_minor=transaksi.amount_minor,
        occurred_at=transaksi.occurred_at.date(),
        category_id=transaksi.category_id,
        category_name=kategori.name if kategori is not None else None,
    )


def _ambil_baris(
    session: Session,
    *,
    user_id: str,
    periode: Period | None = None,
) -> list[AmountRow]:
    """Ambil transaksi tersimpan milik pengguna sebagai baris hitung."""
    transaksi = transaction_repository.list_saved_transactions(
        session,
        user_id=user_id,
        tanggal_dari=periode.start if periode is not None else None,
        tanggal_sampai=periode.end if periode is not None else None,
    )
    return [_ke_amount_row(item) for item in transaksi]


def _label_periode(periode: Period) -> str:
    """Judul periode dalam bahasa Indonesia."""
    if periode.kind == "month" and periode.start.day == 1:
        return f"{_NAMA_BULAN[periode.start.month - 1]} {periode.start.year}"
    if periode.kind == "year":
        return str(periode.start.year)
    if periode.kind == "day":
        return f"{periode.start.day} {_NAMA_BULAN[periode.start.month - 1]} {periode.start.year}"
    return f"{periode.start.strftime('%d/%m/%Y')} - {periode.end.strftime('%d/%m/%Y')}"


def _periode_dari_permintaan(
    *,
    nama_periode: str | None,
    tanggal_dari: date | None,
    tanggal_sampai: date | None,
    hari_ini: date,
) -> Period:
    """Tentukan periode dari parameter permintaan.

    Kalau ``from`` dan ``to`` dikirim, keduanya yang dipakai. Kalau tidak,
    dipakai nama periode (misalnya "bulan-ini").
    """
    if (tanggal_dari is None) != (tanggal_sampai is None):
        raise DashboardError("Rentang tanggal harus diisi lengkap: tanggal awal dan tanggal akhir.")

    try:
        if tanggal_dari is not None and tanggal_sampai is not None:
            return periods.period_from_range(tanggal_dari, tanggal_sampai)
        return periods.resolve_period(nama_periode, today=hari_ini)
    except periods.PeriodError as exc:
        raise DashboardError(exc.message) from exc


# ---------------------------------------------------------------------------
# Ringkasan
# ---------------------------------------------------------------------------


def build_summary(
    session: Session,
    *,
    user_id: str,
    currency: str = "IDR",
    hari_ini: date,
    nama_periode: str | None = None,
    tanggal_dari: date | None = None,
    tanggal_sampai: date | None = None,
) -> dict[str, object]:
    """Ringkasan keuangan untuk satu periode."""
    periode = _periode_dari_permintaan(
        nama_periode=nama_periode,
        tanggal_dari=tanggal_dari,
        tanggal_sampai=tanggal_sampai,
        hari_ini=hari_ini,
    )
    sebelumnya = periode.previous()

    baris = _ambil_baris(session, user_id=user_id, periode=periode)
    baris_sebelumnya = _ambil_baris(session, user_id=user_id, periode=sebelumnya)

    pemasukan = calculator.total_amount(baris, tipe=calculator.TIPE_PEMASUKAN)
    pengeluaran = calculator.total_amount(baris, tipe=calculator.TIPE_PENGELUARAN)
    bersih = calculator.net_amount(baris)

    perbandingan_pemasukan = calculator.compare_periods(
        baris, baris_sebelumnya, tipe=calculator.TIPE_PEMASUKAN
    )
    perbandingan_pengeluaran = calculator.compare_periods(
        baris, baris_sebelumnya, tipe=calculator.TIPE_PENGELUARAN
    )

    # Saldo seluruh akun: saldo awal + SEMUA transaksi tersimpan + transfer.
    pocket_summary = account_service.summarize_pockets(session, user_id=user_id)
    total_saldo = int(pocket_summary["total_balance_minor"])  # type: ignore[arg-type]

    ada_pembanding = (
        perbandingan_pengeluaran.has_previous_data or perbandingan_pemasukan.has_previous_data
    )

    if ada_pembanding:
        perbandingan: dict[str, object] = {
            "available": True,
            "previous_period": {
                "from_date": sebelumnya.start,
                "to_date": sebelumnya.end,
                "label": _label_periode(sebelumnya),
            },
            "income_change_percent": _persen(perbandingan_pemasukan.change_percent),
            "expense_change_percent": _persen(perbandingan_pengeluaran.change_percent),
        }
    else:
        perbandingan = {
            "available": False,
            "reason": "Belum ada data pada periode sebelumnya untuk dibandingkan.",
        }

    if baris:
        narasi: dict[str, object] = {
            "available": False,
            "reason": "Ringkasan naratif belum tersedia pada tahap ini.",
        }
    else:
        narasi = {
            "available": False,
            "reason": "Belum ada transaksi tersimpan untuk diringkas.",
        }

    return {
        "period": {
            "from_date": periode.start,
            "to_date": periode.end,
            "label": _label_periode(periode),
        },
        "currency": currency,
        "income_minor": int(pemasukan),
        "expense_minor": int(pengeluaran),
        "net_minor": int(bersih),
        "total_balance_minor": total_saldo,
        "pocket_summary": pocket_summary,
        "transaction_count": calculator.count_transactions(baris),
        "comparison": perbandingan,
        "narrative": narasi,
        "calculated_by": "app",
        "generated_at": datetime.now(UTC),
    }


def _persen(nilai: Decimal | None) -> float | None:
    """Ubah ``Decimal`` persentase jadi angka biasa untuk dikirim ke aplikasi.

    Nilai monetary di backend tetap ``Decimal``; hanya persentase yang
    dikirim sebagai angka, karena tidak dipakai untuk menghitung uang.
    """
    if nilai is None:
        return None
    return float(nilai)


def _total_saldo(session: Session, *, user_id: str) -> int:
    """Jumlah saldo seluruh akun pengguna."""
    akun_list = account_repository.list_accounts(
        session, user_id=user_id, include_archived=True, limit=500
    )
    total = 0
    for akun in akun_list:
        total += account_service.calculate_balance(session, account=akun)
    return total


# ---------------------------------------------------------------------------
# Rincian per kategori
# ---------------------------------------------------------------------------


def build_by_category(
    session: Session,
    *,
    user_id: str,
    currency: str = "IDR",
    hari_ini: date,
    tipe: str = calculator.TIPE_PENGELUARAN,
    nama_periode: str | None = None,
    tanggal_dari: date | None = None,
    tanggal_sampai: date | None = None,
) -> dict[str, object]:
    """Rincian jumlah per kategori untuk satu periode."""
    if tipe not in {calculator.TIPE_PEMASUKAN, calculator.TIPE_PENGELUARAN}:
        raise DashboardError("Jenis harus 'income' atau 'expense'.")

    periode = _periode_dari_permintaan(
        nama_periode=nama_periode,
        tanggal_dari=tanggal_dari,
        tanggal_sampai=tanggal_sampai,
        hari_ini=hari_ini,
    )

    baris = _ambil_baris(session, user_id=user_id, periode=periode)
    rincian = calculator.total_by_category(baris, tipe=tipe)
    total = calculator.total_amount(baris, tipe=tipe)

    items = [
        {
            "category_id": item.category_id,
            "name": item.category_name,
            "amount_minor": int(item.total),
            "transaction_count": item.count,
            "share_percent": _persen(calculator.percentage(item.total, total)),
        }
        for item in rincian
    ]

    return {
        "period": {
            "from_date": periode.start,
            "to_date": periode.end,
            "label": _label_periode(periode),
        },
        "currency": currency,
        "type": tipe,
        "total_minor": int(total),
        "items": items,
        "calculated_by": "app",
    }


# ---------------------------------------------------------------------------
# Tren
# ---------------------------------------------------------------------------

# Batas hari: kalau periode lebih panjang dari ini, granularity otomatis
# menjadi "month" supaya grafik tidak ribuan titik.
BATAS_HARI_HARIAN = 60
BATAS_HARI_MINGGUAN = 365


def _granularitas_otomatis(jumlah_hari: int) -> str:
    """Pilih granularitas yang enak dilihat untuk panjang periode ini."""
    if jumlah_hari <= BATAS_HARI_HARIAN:
        return "day"
    if jumlah_hari <= BATAS_HARI_MINGGUAN:
        return "week"
    return "month"


def _awal_titik(granularitas: str, hari: date) -> date:
    """Tanggal awal satu titik (hari, minggu, atau bulan)."""
    if granularitas == "week":
        # Minggu dimulai hari Senin.
        return hari - timedelta(days=hari.weekday())
    if granularitas == "month":
        return hari.replace(day=1)
    return hari


def _tambah_titik(granularitas: str, hari: date) -> date:
    """Tanggal titik berikutnya."""
    if granularitas == "week":
        return hari + timedelta(days=7)
    if granularitas == "month":
        if hari.month == 12:
            return date(hari.year + 1, 1, 1)
        return date(hari.year, hari.month + 1, 1)
    return hari + timedelta(days=1)


def _label_titik(granularitas: str, hari: date) -> str:
    """Label titik dalam bahasa Indonesia."""
    if granularitas == "month":
        return f"{_NAMA_BULAN[hari.month - 1]} {hari.year}"
    if granularitas == "week":
        return f"Minggu {hari.strftime('%d/%m')}"
    return hari.strftime("%d/%m/%Y")


def build_trend(
    session: Session,
    *,
    user_id: str,
    currency: str = "IDR",
    hari_ini: date,
    granularitas: str | None = None,
    nama_periode: str | None = None,
    tanggal_dari: date | None = None,
    tanggal_sampai: date | None = None,
) -> dict[str, object]:
    """Deret waktu pemasukan/pengeluaran per titik.

    Titik yang tidak punya transaksi tetap ikut dikirim dengan angka nol,
    supaya grafiknya tidak bolong.
    """
    if granularitas is not None and granularitas not in {"day", "week", "month"}:
        raise DashboardError("Granularitas harus 'day', 'week', atau 'month'.")

    periode = _periode_dari_permintaan(
        nama_periode=nama_periode,
        tanggal_dari=tanggal_dari,
        tanggal_sampai=tanggal_sampai,
        hari_ini=hari_ini,
    )

    pilihan = granularitas or _granularitas_otomatis(periode.days)

    baris = _ambil_baris(session, user_id=user_id, periode=periode)

    # Kelompokkan transaksi ke titik-titiknya.
    per_titik: dict[date, list[AmountRow]] = {}
    for row in baris:
        kunci = _awal_titik(pilihan, row.occurred_at)
        per_titik.setdefault(kunci, []).append(row)

    points: list[dict[str, object]] = []
    kursor = _awal_titik(pilihan, periode.start)
    akhir = _awal_titik(pilihan, periode.end)

    while kursor <= akhir:
        isi = per_titik.get(kursor, [])
        pemasukan = calculator.total_amount(isi, tipe=calculator.TIPE_PEMASUKAN)
        pengeluaran = calculator.total_amount(isi, tipe=calculator.TIPE_PENGELUARAN)
        points.append(
            {
                "tanggal": kursor,
                "label": _label_titik(pilihan, kursor),
                "income_minor": int(pemasukan),
                "expense_minor": int(pengeluaran),
                "net_minor": int(pemasukan - pengeluaran),
            }
        )
        kursor = _tambah_titik(pilihan, kursor)

    return {
        "period": {
            "from_date": periode.start,
            "to_date": periode.end,
            "label": _label_periode(periode),
        },
        "currency": currency,
        "granularity": pilihan,
        "points": points,
        "calculated_by": "app",
    }


__all__ = [
    "DashboardError",
    "build_by_category",
    "build_summary",
    "build_trend",
]

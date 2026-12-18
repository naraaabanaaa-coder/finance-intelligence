"""Perhitungan uang deterministik.

Ini satu-satunya tempat angka uang dihitung. Semua fitur lain — dashboard,
analisis, prediksi, dan validasi hasil AI — mengambil angkanya dari sini.

Aturan yang dipegang modul ini:

- Tidak ada ``float`` sama sekali. Semua angka memakai ``Decimal`` supaya
  penjumlahan banyak transaksi tidak menghasilkan galat pembulatan.
- Pembagian nol tidak pernah membuat error. Hasilnya ``None`` yang artinya
  "tidak bisa dihitung" (misalnya pembanding periode yang belum ada datanya).
- Periode tanpa data menghasilkan angka nol yang jujur, bukan error.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_EVEN, Decimal

from app.services.money_parser import BATAS_JUMLAH_MAKSIMAL

# Jenis transaksi yang bisa dihitung.
TIPE_PEMASUKAN = "income"
TIPE_PENGELUARAN = "expense"

# Pembulatan ke satuan terkecil: nilai tepat di tengah dibulatkan ke bilangan
# genap terdekat (banker's rounding). Dipakai supaya "5000000.50" menjadi
# "5000000", sama dengan contoh di ARCHITECTURE.md bagian 9.2.
_PEMBULATAN = ROUND_HALF_EVEN


class CalculationError(Exception):
    """Kesalahan perhitungan yang aman ditampilkan ke pengguna."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


@dataclass(frozen=True)
class AmountRow:
    """Satu transaksi untuk keperluan perhitungan.

    Cuma data yang dibutuhkan perhitungan — tanpa ketergantungan ke database,
    supaya modul ini bisa diuji sepenuhnya sebagai unit.
    """

    type: str
    amount_minor: int
    occurred_at: date
    category_id: str | None = None
    category_name: str | None = None


@dataclass(frozen=True)
class CategoryTotal:
    """Total pengeluaran/pemasukan untuk satu kategori."""

    category_id: str | None
    category_name: str
    total: Decimal
    count: int


@dataclass(frozen=True)
class PeriodComparison:
    """Perbandingan dua periode.

    ``change_percent`` bernilai ``None`` kalau periode sebelumnya tidak punya
    data — membandingkan dengan nol tidak punya arti, jadi jawaban-nya "belum
    bisa dihitung", bukan error dan bukan angka karangan.
    """

    current_total: Decimal
    previous_total: Decimal
    difference: Decimal
    change_percent: Decimal | None
    has_previous_data: bool


# ---------------------------------------------------------------------------
# Konversi satuan
# ---------------------------------------------------------------------------


def from_minor_units(minor: int) -> Decimal:
    """Ubah bilangan bulat satuan terkecil menjadi ``Decimal`` rupiah penuh."""
    return Decimal(minor)


def to_minor_units(value: Decimal) -> int:
    """Ubah ``Decimal`` rupiah penuh menjadi bilangan bulat satuan terkecil.

    Pembulatan memakai ``ROUND_HALF_EVEN``. Nilai di luar batas wajar
    (1 triliun) ditolak, karena hampir pasti salah ketik.
    """
    if not value.is_finite():
        raise CalculationError("Jumlah transaksi harus berupa angka yang wajar.")

    if value > Decimal(BATAS_JUMLAH_MAKSIMAL):
        raise CalculationError(
            "Jumlah transaksi melebihi batas wajar (maksimal Rp 1 triliun). "
            "Mohon periksa kembali jumlahnya."
        )

    return int(value.quantize(Decimal(1), rounding=_PEMBULATAN))


# ---------------------------------------------------------------------------
# Perhitungan dasar
# ---------------------------------------------------------------------------


def sum_amounts(values: Iterable[Decimal]) -> Decimal:
    """Jumlahkan banyak angka tanpa galat pembulatan.

    Karena memakai ``Decimal``, ``Decimal("0.1")`` dijumlahkan sepuluh ribu
    kali menghasilkan tepat ``Decimal("1000.0")`` — bukan ``999.9999999...``.
    """
    total = Decimal(0)
    for nilai in values:
        total += nilai
    return total


def average(values: list[Decimal]) -> Decimal | None:
    """Rata-rata angka. ``None`` kalau tidak ada data (bukan error)."""
    if not values:
        return None
    hasil = sum_amounts(values) / Decimal(len(values))
    return hasil.quantize(Decimal("0.01"), rounding=_PEMBULATAN)


def percentage(value: Decimal, whole: Decimal) -> Decimal | None:
    """Persentase ``value`` terhadap ``whole``.

    Kalau ``whole`` nol, hasilnya ``None`` — tidak ada error, karena membagi
    dengan nol memang tidak punya jawaban.
    """
    if whole == 0:
        return None
    return (value / whole * Decimal(100)).quantize(Decimal("0.01"), rounding=_PEMBULATAN)


# ---------------------------------------------------------------------------
# Perhitungan transaksi
# ---------------------------------------------------------------------------


def _dalam_periode(
    rows: Iterable[AmountRow], start: date | None, end: date | None
) -> list[AmountRow]:
    """Saring baris yang berada di dalam rentang tanggal (inklusive)."""
    hasil: list[AmountRow] = []
    for row in rows:
        if start is not None and row.occurred_at < start:
            continue
        if end is not None and row.occurred_at > end:
            continue
        hasil.append(row)
    return hasil


def total_amount(
    rows: Iterable[AmountRow],
    *,
    tipe: str | None = None,
    start: date | None = None,
    end: date | None = None,
) -> Decimal:
    """Total seluruh baris (dengan filter jenis dan periode bila diberikan)."""
    dipilih = _dalam_periode(rows, start, end)
    if tipe is not None:
        dipilih = [row for row in dipilih if row.type == tipe]
    return sum_amounts(from_minor_units(row.amount_minor) for row in dipilih)


def net_amount(
    rows: Iterable[AmountRow],
    *,
    start: date | None = None,
    end: date | None = None,
) -> Decimal:
    """Arus kas bersih: pemasukan dikurangi pengeluaran."""
    semua = list(rows)
    pemasukan = total_amount(semua, tipe=TIPE_PEMASUKAN, start=start, end=end)
    pengeluaran = total_amount(semua, tipe=TIPE_PENGELUARAN, start=start, end=end)
    return pemasukan - pengeluaran


def calculate_balance(
    opening_balance_minor: int,
    rows: Iterable[AmountRow],
    *,
    start: date | None = None,
    end: date | None = None,
) -> Decimal:
    """Saldo akhir: saldo awal + pemasukan − pengeluaran.

    Saldo tidak disimpan di database; selalu dihitung ulang dari sini. Kalau
    ada transaksi yang dihapus, hitung ulang otomatis jadi benar.
    """
    saldo_awal = from_minor_units(opening_balance_minor)
    return saldo_awal + net_amount(rows, start=start, end=end)


def total_by_category(
    rows: Iterable[AmountRow],
    *,
    tipe: str | None = None,
    start: date | None = None,
    end: date | None = None,
) -> list[CategoryTotal]:
    """Total per kategori, diurutkan dari yang terbesar.

    Kategori yang belum punya nama ditampilkan sebagai "Tanpa kategori".
    """
    dipilih = _dalam_periode(rows, start, end)
    if tipe is not None:
        dipilih = [row for row in dipilih if row.type == tipe]

    terkelompok: dict[str | None, list[AmountRow]] = {}
    for row in dipilih:
        terkelompok.setdefault(row.category_id, []).append(row)

    hasil = [
        CategoryTotal(
            category_id=kategori_id,
            category_name=_nama_kategori(baris),
            total=sum_amounts(from_minor_units(row.amount_minor) for row in baris),
            count=len(baris),
        )
        for kategori_id, baris in terkelompok.items()
    ]

    hasil.sort(key=lambda item: (-item.total, item.category_name))
    return hasil


def compare_periods(
    current_rows: Iterable[AmountRow],
    previous_rows: Iterable[AmountRow],
    *,
    tipe: str | None = None,
) -> PeriodComparison:
    """Bandingkan total dua periode.

    Kalau periode sebelumnya tidak punya data, ``change_percent`` bernilai
    ``None`` (artinya "data belum cukup") dan ``has_previous_data`` False.
    """
    sekarang = total_amount(current_rows, tipe=tipe)
    sebelumnya = total_amount(previous_rows, tipe=tipe)
    selisih = sekarang - sebelumnya

    ada_data = sebelumnya != 0
    return PeriodComparison(
        current_total=sekarang,
        previous_total=sebelumnya,
        difference=selisih,
        change_percent=percentage(selisih, sebelumnya) if ada_data else None,
        has_previous_data=ada_data,
    )


def count_transactions(
    rows: Iterable[AmountRow],
    *,
    tipe: str | None = None,
    start: date | None = None,
    end: date | None = None,
) -> int:
    """Jumlah transaksi (bukan jumlah uang)."""
    dipilih = _dalam_periode(rows, start, end)
    if tipe is not None:
        dipilih = [row for row in dipilih if row.type == tipe]
    return len(dipilih)


def _nama_kategori(rows: list[AmountRow]) -> str:
    """Ambil nama kategori dari sekumpulan baris yang satu kategori."""
    for row in rows:
        if row.category_name:
            return row.category_name
    return "Tanpa kategori"


__all__ = [
    "AmountRow",
    "CalculationError",
    "CategoryTotal",
    "PeriodComparison",
    "TIPE_PEMASUKAN",
    "TIPE_PENGELUARAN",
    "average",
    "calculate_balance",
    "compare_periods",
    "count_transactions",
    "from_minor_units",
    "net_amount",
    "percentage",
    "sum_amounts",
    "to_minor_units",
    "total_amount",
    "total_by_category",
]

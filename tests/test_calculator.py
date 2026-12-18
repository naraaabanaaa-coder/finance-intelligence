"""Tes mesin perhitungan uang.

Mesin ini adalah satu-satunya tempat angka uang dihitung, jadi di sini
diperiksa dengan teliti: konversi satuan, saldo, agregasi, perbandingan
periode, serta kasus sulit seperti penjumlahan sepuluh ribu transaksi dan
pembagian dengan nol.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.services.calculator import (
    TIPE_PEMASUKAN,
    TIPE_PENGELUARAN,
    AmountRow,
    CalculationError,
    average,
    calculate_balance,
    compare_periods,
    count_transactions,
    from_minor_units,
    net_amount,
    percentage,
    sum_amounts,
    to_minor_units,
    total_amount,
    total_by_category,
)
from app.services.money_parser import parse_amount

APP_DIR = Path(__file__).resolve().parent.parent / "app"


def _row(
    tipe: str = TIPE_PENGELUARAN,
    amount_minor: int = 10_000,
    hari: date = date(2026, 3, 10),
    category_id: str | None = "c_makanan",
    category_name: str | None = "Makanan & Minuman",
) -> AmountRow:
    """Baris transaksi contoh."""
    return AmountRow(
        type=tipe,
        amount_minor=amount_minor,
        occurred_at=hari,
        category_id=category_id,
        category_name=category_name,
    )


# ---------------------------------------------------------------------------
# Konversi satuan
# ---------------------------------------------------------------------------


def test_konversi_ke_satuan_kecil_bulat() -> None:
    """Nilai bulat apa saja bisa diubah ke satuan terkecil."""
    assert to_minor_units(Decimal("5000")) == 5000
    assert to_minor_units(Decimal("0.5")) == 0
    assert to_minor_units(Decimal("2.5")) == 2


def test_konversi_mengikuti_pembulatan_setengah_genap() -> None:
    """Pembulatan setengah genap: 5000000.50 -> 5000000 (contoh ARCHITECTURE 9.2)."""
    assert to_minor_units(Decimal("5000000.50")) == 5_000_000
    assert to_minor_units(Decimal("5000000.51")) == 5_000_001
    assert to_minor_units(Decimal("0.50")) == 0
    assert to_minor_units(Decimal("1.50")) == 2


def test_konversi_dari_satuan_kecil() -> None:
    """Bilangan bulat satuan terkecil diubah jadi Decimal rupiah penuh."""
    assert from_minor_units(25_000) == Decimal("25000")
    assert isinstance(from_minor_units(1), Decimal)


def test_konversi_tidak_kehilangan_nilai() -> None:
    """Nilai besar tetap utuh setelah dua arah konversi."""
    nilai = Decimal("999999999999")
    assert to_minor_units(nilai) == 999_999_999_999
    assert from_minor_units(to_minor_units(nilai)) == nilai


def test_konversi_melebihi_batas_wajar_ditolak() -> None:
    """Nilai di luar batas wajar ditolak, bukan dipotong diam-diam."""
    with pytest.raises(CalculationError) as info:
        to_minor_units(Decimal("1000000000001"))
    assert "batas wajar" in info.value.message


def test_konversi_angka_tidak_wajar_ditolak() -> None:
    """Nilai NaN atau tak hingga ditolak."""
    with pytest.raises(CalculationError):
        to_minor_units(Decimal("NaN"))
    with pytest.raises(CalculationError):
        to_minor_units(Decimal("Infinity"))


# ---------------------------------------------------------------------------
# Penjumlahan
# ---------------------------------------------------------------------------


def test_penjumlahan_sepuluh_ribu_transaksi_tanpa_galat() -> None:
    """10.000 transaksi dijumlahkan tanpa galat pembulatan.

    Dengan float, ``0.1`` dijumlahkan 10.000 kali menghasilkan
    ``999.9999999999999``. Dengan Decimal hasilnya tepat ``1000.0``.
    """
    nilai = [Decimal("0.1")] * 10_000
    total = sum_amounts(nilai)

    assert total == Decimal("1000.0")
    assert str(total) == "1000.0"


def test_penjumlahan_transaksi_minor_tidak_bulat() -> None:
    """Penjumlahan dari satuan terkecil juga tepat."""
    baris = [_row(amount_minor=333) for _ in range(10_000)]
    assert total_amount(baris) == Decimal("3330000")


def test_rata_rata_kosong_tidak_error() -> None:
    """Rata-rata tanpa data bernilai None, bukan error."""
    assert average([]) is None


def test_rata_rata_dihitung_benar() -> None:
    """Rata-rata dihitung dengan pembulatan dua desimal."""
    assert average([Decimal("1000"), Decimal("2000")]) == Decimal("1500.00")
    assert average([Decimal("1000"), Decimal("2001")]) == Decimal("1500.50")


# ---------------------------------------------------------------------------
# Persentase & pembagian nol
# ---------------------------------------------------------------------------


def test_persen_benar() -> None:
    """Persentase dihitung dari bagian dan keseluruhan."""
    assert percentage(Decimal("25"), Decimal("100")) == Decimal("25.00")
    assert percentage(Decimal("1"), Decimal("3")) == Decimal("33.33")


def test_pembagian_nol_tidak_error() -> None:
    """Membagi dengan nol menghasilkan None (data belum cukup), bukan error."""
    assert percentage(Decimal("10"), Decimal("0")) is None
    assert percentage(Decimal("0"), Decimal("0")) is None


# ---------------------------------------------------------------------------
# Total, saldo, agregasi
# ---------------------------------------------------------------------------


def test_total_per_jenis_dan_periode() -> None:
    """Total bisa disaring jenis dan periode."""
    baris = [
        _row(TIPE_PEMASUKAN, 5_000_000, date(2026, 3, 5)),
        _row(TIPE_PENGELUARAN, 10_000, date(2026, 3, 10)),
        _row(TIPE_PENGELUARAN, 20_000, date(2026, 4, 2)),
    ]

    assert total_amount(baris) == Decimal("5030000")
    assert total_amount(baris, tipe=TIPE_PENGELUARAN) == Decimal("30000")
    assert total_amount(baris, start=date(2026, 3, 1), end=date(2026, 3, 31)) == Decimal("5010000")


def test_total_periode_kosong_nol_bukan_error() -> None:
    """Periode tanpa data menghasilkan nol, bukan error."""
    baris = [_row(hari=date(2026, 3, 10))]
    assert total_amount(baris, start=date(2026, 5, 1), end=date(2026, 5, 31)) == Decimal(0)


def test_arus_kas_bersih() -> None:
    """Arus kas bersih = pemasukan − pengeluaran."""
    baris = [
        _row(TIPE_PEMASUKAN, 5_000_000),
        _row(TIPE_PENGELUARAN, 1_500_000),
        _row(TIPE_PENGELUARAN, 500_000),
    ]
    assert net_amount(baris) == Decimal("3000000")


def test_saldo_menyertakan_saldo_awal() -> None:
    """Saldo = saldo awal + pemasukan − pengeluaran."""
    baris = [
        _row(TIPE_PEMASUKAN, 5_000_000),
        _row(TIPE_PENGELUARAN, 1_000_000),
    ]
    assert calculate_balance(2_000_000, baris) == Decimal("6000000")


def test_saldo_bisa_negatif() -> None:
    """Saldo boleh negatif (misalnya Spending exceed saldo awal)."""
    baris = [_row(TIPE_PENGELUARAN, 1_000_000)]
    assert calculate_balance(500_000, baris) == Decimal("-500000")


def test_total_per_kategori_terurut_dari_terbesar() -> None:
    """Total per kategori diurutkan dari yang terbesar."""
    baris = [
        _row(amount_minor=10_000, category_id="c_a", category_name="Makanan"),
        _row(amount_minor=50_000, category_id="c_b", category_name="Transportasi"),
        _row(amount_minor=25_000, category_id="c_a", category_name="Makanan"),
    ]

    hasil = total_by_category(baris)

    assert [item.category_name for item in hasil] == ["Transportasi", "Makanan"]
    assert hasil[1].total == Decimal("35000")
    assert hasil[1].count == 2
    assert hasil[1].category_id == "c_a"


def test_total_per_kategori_bisa_disaring_jenis() -> None:
    """Total per kategori bisa difokuskan ke satu jenis transaksi."""
    baris = [
        _row(TIPE_PEMASUKAN, 1_000_000, category_id="c_gaji", category_name="Gaji"),
        _row(TIPE_PENGELUARAN, 50_000, category_id="c_a", category_name="Makanan"),
    ]

    hasil = total_by_category(baris, tipe=TIPE_PENGELUARAN)

    assert len(hasil) == 1
    assert hasil[0].category_name == "Makanan"
    assert hasil[0].total == Decimal("50000")


def test_total_per_kategori_tanpa_nama() -> None:
    """Kategori tanpa nama tetap dihitung dan diberi nama bawaan."""
    baris = [_row(category_id=None, category_name=None)]
    hasil = total_by_category(baris)

    assert len(hasil) == 1
    assert hasil[0].category_name == "Tanpa kategori"
    assert hasil[0].total == Decimal("10000")


def test_jumlah_transaksi_dihitung_benar() -> None:
    """Jumlah transaksi (bukan uang) juga bisa disaring."""
    baris = [
        _row(TIPE_PEMASUKAN, 5_000_000, date(2026, 3, 5)),
        _row(TIPE_PENGELUARAN, 10_000, date(2026, 3, 10)),
        _row(TIPE_PENGELUARAN, 20_000, date(2026, 4, 2)),
    ]

    assert count_transactions(baris) == 3
    assert count_transactions(baris, tipe=TIPE_PENGELUARAN) == 2
    assert count_transactions(baris, start=date(2026, 4, 1)) == 1


# ---------------------------------------------------------------------------
# Perbandingan periode
# ---------------------------------------------------------------------------


def test_perbandingan_periode_ada_pembanding() -> None:
    """Perbandingan dua periode menghasilkan selisih dan persentase."""
    sekarang = [_row(amount_minor=120_000)]
    sebelumnya = [_row(amount_minor=100_000)]

    hasil = compare_periods(sekarang, sebelumnya)

    assert hasil.current_total == Decimal("120000")
    assert hasil.previous_total == Decimal("100000")
    assert hasil.difference == Decimal("20000")
    assert hasil.change_percent == Decimal("20.00")
    assert hasil.has_previous_data is True


def test_perbandingan_tanpa_data_pembanding_tidak_error() -> None:
    """Tanpa data pembanding, persentase bernilai None (data belum cukup)."""
    hasil = compare_periods([_row(amount_minor=120_000)], [])

    assert hasil.change_percent is None
    assert hasil.has_previous_data is False
    assert hasil.difference == Decimal("120000")


def test_perbandingan_pembanding_nol_tidak_error() -> None:
    """Pembanding bernilai nol tidak menyebabkan pembagian dengan nol."""
    hasil = compare_periods([_row(amount_minor=120_000)], [_row(amount_minor=0)])

    assert hasil.change_percent is None
    assert hasil.has_previous_data is False


def test_perbandingan_bisa_disyaring_jenis() -> None:
    """Perbandingan bisa difokuskan ke satu jenis transaksi."""
    sekarang = [
        _row(TIPE_PEMASUKAN, 1_000_000),
        _row(TIPE_PENGELUARAN, 50_000),
    ]
    sebelumnya = [_row(TIPE_PEMASUKAN, 800_000)]

    hasil = compare_periods(sekarang, sebelumnya, tipe=TIPE_PEMASUKAN)

    assert hasil.current_total == Decimal("1000000")
    assert hasil.previous_total == Decimal("800000")
    assert hasil.change_percent == Decimal("25.00")


# ---------------------------------------------------------------------------
# Aturan money: tidak ada float untuk uang
# ---------------------------------------------------------------------------


def test_tidak_ada_float_di_modul_perhitungan() -> None:
    """Tidak ada satu pun penggunaan float untuk uang di modul perhitungan."""
    berkas = [
        APP_DIR / "services" / "money_parser.py",
        APP_DIR / "services" / "calculator.py",
        APP_DIR / "services" / "periods.py",
    ]

    for path in berkas:
        isi = path.read_text(encoding="utf-8")
        assert "float(" not in isi, f"{path.name} memakai float"
        assert " import float" not in isi, f"{path.name} mengimpor float"


def test_parser_dan_kalkulator_saling_cocok() -> None:
    """Teks yang diuraikan parser bisa langsung dipakai kalkulator."""
    teks = "Rp 25.000"
    assert to_minor_units(parse_amount(teks)) == 25_000

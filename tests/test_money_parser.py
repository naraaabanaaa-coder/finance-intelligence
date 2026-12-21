"""Tes parser jumlah uang.

Tabel masukan di ARCHITECTURE.md bagian 9.2 dipakai langsung sebagai sumber
tes: setiap masukan harus punya tes untuk hasil yang benar dan untuk masukan
yang ditolak.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.services.money_parser import (
    BATAS_JUMLAH_MAKSIMAL,
    MoneyParseError,
    parse_amount,
)

# Masukan yang harus berhasil diuraikan: (teks, nilai yang diharapkan).
KASUS_BERHASIL: list[tuple[str, str]] = [
    # Angka biasa.
    ("5000", "5000"),
    ("5000,00", "5000.00"),
    ("0.1", "0.1"),
    # Pemisah ribuan gaya Indonesia.
    ("5.000", "5000"),
    ("50.000", "50000"),
    ("5.000.000", "5000000"),
    ("50,000", "50000"),
    # Angka singkat (sinoff & friends).
    ("5rb", "5000"),
    ("5 rb", "5000"),
    ("5ribu", "5000"),
    ("5 ribu", "5000"),
    ("50rb", "50000"),
    ("5k", "5000"),
    ("5jt", "5000000"),
    ("5 juta", "5000000"),
    ("5juta", "5000000"),
    ("5 jt", "5000000"),
    # Angka desimal + kelipatan.
    ("1,5 juta", "1500000"),
    ("1.5 juta", "1500000"),
    # Dengan mata uang.
    ("Rp 25.000", "25000"),
    ("rp 25.000", "25000"),
    ("Rp25000", "25000"),
    ("25.000 rupiah", "25000"),
    ("Rp 1.500.000", "1500000"),
    # Desimal.
    ("5.000.000,50", "5000000.50"),
    ("25.000,50", "25000.50"),
    ("12,345.67", "12345.67"),
    ("1.000,000", "1000000"),
    # Kata angka.
    ("seribu", "1000"),
    ("dua ribu", "2000"),
    ("satu juta", "1000000"),
    ("sepuluh", "10"),
    ("sebelas", "11"),
    ("dua belas", "12"),
    ("dua puluh", "20"),
    ("dua puluh lima", "25"),
    ("seratus", "100"),
    ("dua ratus", "200"),
    ("sembilan ratus sembilan puluh sembilan", "999"),
    ("dua juta lima ratus ribu", "2500000"),
    ("satu juta lima ratus ribu", "1500000"),
    ("sepuluh ribu", "10000"),
    ("seribu dua ratus", "1200"),
    # Kata penghubung diabaikan.
    ("satu juta dan lima ratus ribu", "1500000"),
]

# Masukan yang harus ditolak.
KASUS_GAGAL: list[str] = [
    "abc",
    "",
    "   ",
    "0",
    "-5000",
    "9999999999999999",
    "5加上",
    "nol",
    ",",
    "1.234.5",
    "belas",
]


@pytest.mark.parametrize(("teks", "harapan"), KASUS_BERHASIL)
def test_jumlah_berhasil_diuraikan(teks: str, harapan: str) -> None:
    """Setiap masukan yang valid menghasilkan angka yang tepat."""
    assert parse_amount(teks) == Decimal(harapan)


@pytest.mark.parametrize("teks", KASUS_GAGAL)
def test_masukan_tidak_sah_ditolak(teks: str) -> None:
    """Masukan tidak sah ditolak, bukan menghasilkan angka."""
    with pytest.raises(MoneyParseError):
        parse_amount(teks)


def test_pesan_kosong_jelas() -> None:
    """Teks kosong ditolak dengan pesan yang bisa dipahami pengguna."""
    with pytest.raises(MoneyParseError) as info:
        parse_amount("")
    assert "kosong" in info.value.message


def test_pesan_nol_jelas() -> None:
    """Jumlah nol ditolak dengan pesan bahasa Indonesia."""
    with pytest.raises(MoneyParseError) as info:
        parse_amount("0")
    assert "lebih dari nol" in info.value.message


def test_pesan_negatif_jelas() -> None:
    """Jumlah negatif ditolak dengan pesan bahasa Indonesia."""
    with pytest.raises(MoneyParseError) as info:
        parse_amount("-5000")
    assert "lebih dari nol" in info.value.message


def test_pesan_melebihi_batas_wajar_jelas() -> None:
    """Angka di luar batas wajar ditolak dengan pesan yang jelas."""
    with pytest.raises(MoneyParseError) as info:
        parse_amount("9999999999999999")
    assert "batas wajar" in info.value.message


def test_pesan_kata_asing_dijelaskan() -> None:
    """Kata yang tidak dikenal disebutkan, supaya pengguna tahu bagian mana."""
    with pytest.raises(MoneyParseError) as info:
        parse_amount("dua变了")
    assert "dua" in info.value.message


def test_batas_wajar_tepat_di_batas_diterima() -> None:
    """Nilai tepat di batas wajar (1 triliun) diterima."""
    assert parse_amount("1000000000000") == Decimal(BATAS_JUMLAH_MAKSIMAL)


def test_tidak_bukan_teks_ditolak() -> None:
    """Masukan bukan teks ditolak dengan pesan jelas."""
    with pytest.raises(MoneyParseError):
        parse_amount(1234)  # type: ignore[arg-type]


def test_hasil_bukan_float() -> None:
    """Hasil parser bertipe Decimal, tidak pernah float."""
    hasil = parse_amount("0,1")
    assert isinstance(hasil, Decimal)
    assert not isinstance(hasil, float)

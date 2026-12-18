"""Tes definisi periode waktu.

Periode dipakai dashboard, analisis, dan prediksi. Semua fungsi menerima
``today`` secara terbuka, jadi hasil tes tidak bergantung waktu nyata.
"""

from __future__ import annotations

from datetime import date

import pytest

from app.services.periods import Period, PeriodError, period_from_range, resolve_period

HARI_INI = date(2026, 12, 18)  # Jumat


def test_periode_bulan_ini() -> None:
    """Bulan ini = tanggal 1 sampai tanggal terakhir bulan itu."""
    periode = resolve_period("bulan-ini", today=HARI_INI)

    assert periode.start == date(2026, 12, 1)
    assert periode.end == date(2026, 12, 31)
    assert periode.kind == "month"


def test_periode_bulan_lalu() -> None:
    """Bulan lalu = bulan kalender sebelumnya."""
    periode = resolve_period("bulan-lalu", today=HARI_INI)

    assert periode.start == date(2026, 11, 1)
    assert periode.end == date(2026, 11, 30)


def test_periode_bulan_lalu_dari_bulan_januari() -> None:
    """Bulan lalu dari Januari berarti Desember tahun sebelumnya."""
    periode = resolve_period("bulan-lalu", today=date(2026, 1, 15))

    assert periode.start == date(2025, 12, 1)
    assert periode.end == date(2025, 12, 31)


def test_periode_hari_ini() -> None:
    """Hari ini cuma satu hari."""
    periode = resolve_period("hari-ini", today=HARI_INI)

    assert periode.start == HARI_INI
    assert periode.end == HARI_INI
    assert periode.days == 1


def test_periode_kemarin() -> None:
    """Kemarin adalah satu hari sebelumnya."""
    periode = resolve_period("kemarin", today=HARI_INI)

    assert periode.start == date(2026, 12, 17)


def test_periode_minggu_ini_mulai_senin() -> None:
    """Minggu dimulai hari Senin dan berakhir hari Minggu."""
    periode = resolve_period("minggu-ini", today=HARI_INI)

    assert periode.start == date(2026, 12, 14)
    assert periode.end == date(2026, 12, 20)
    assert periode.days == 7


def test_periode_minggu_lalu() -> None:
    """Minggu lalu adalah minggu sebelumnya."""
    periode = resolve_period("minggu-lalu", today=HARI_INI)

    assert periode.start == date(2026, 12, 7)
    assert periode.end == date(2026, 12, 13)


def test_periode_tujuh_hari_terakhir() -> None:
    """Tujuh hari terakhir = tujuh hari yang berakhir hari ini."""
    periode = resolve_period("7-hari", today=HARI_INI)

    assert periode.start == date(2026, 12, 12)
    assert periode.end == HARI_INI
    assert periode.days == 7


def test_periode_tiga_bulan_terakhir() -> None:
    """Tiga bulan terakhir = dari awal bulan berjalan mundur dua bulan."""
    periode = resolve_period("3-bulan", today=HARI_INI)

    assert periode.start == date(2026, 10, 1)
    assert periode.end == HARI_INI


def test_periode_tahun_ini() -> None:
    """Tahun ini = 1 Januari sampai 31 Desember."""
    periode = resolve_period("tahun-ini", today=HARI_INI)

    assert periode.start == date(2026, 1, 1)
    assert periode.end == date(2026, 12, 31)


def test_periode_tahun_lalu() -> None:
    """Tahun lalu = tahun kalender sebelumnya."""
    periode = resolve_period("tahun-lalu", today=HARI_INI)

    assert periode.start == date(2025, 1, 1)
    assert periode.end == date(2025, 12, 31)


def test_alias_inggris_berfungsi() -> None:
    """Alias bahasa Inggris menghasilkan rentang tanggal yang sama."""
    pasangan = [
        ("this-month", "bulan-ini"),
        ("last-7-days", "7-hari"),
        ("last-3-months", "3-bulan"),
        ("yesterday", "kemarin"),
        ("last-month", "bulan-lalu"),
        ("last_year", "tahun-lalu"),
        ("this-week", "minggu-ini"),
        ("year-to-date", "tahun-ini"),
        ("3_months", "3-bulan"),
        ("12_months", "12-bulan"),
    ]

    for nama_inggris, nama_indonesia in pasangan:
        inggris = resolve_period(nama_inggris, today=HARI_INI)
        indonesia = resolve_period(nama_indonesia, today=HARI_INI)
        assert (inggris.start, inggris.end) == (indonesia.start, indonesia.end), nama_inggris


def test_nama_kosong_memakai_bulan_ini() -> None:
    """Kalau nama periode kosong, dipakai bulan ini."""
    assert resolve_period(None, today=HARI_INI) == resolve_period("bulan-ini", today=HARI_INI)
    assert resolve_period("", today=HARI_INI) == resolve_period("bulan-ini", today=HARI_INI)


def test_nama_periode_tidak_dikenal_ditolak() -> None:
    """Nama periode yang tidak dikenal ditolak dengan pesan jelas."""
    with pytest.raises(PeriodError) as info:
        resolve_period("abad-ke-27", today=HARI_INI)
    assert "tidak dikenal" in info.value.message


def test_periode_mencakup_tanggal_di_dalamnya() -> None:
    """Transaksi pada tanggal awal dan akhir periode ikut terhitung."""
    periode = resolve_period("bulan-ini", today=HARI_INI)

    assert periode.contains(date(2026, 12, 1)) is True
    assert periode.contains(date(2026, 12, 31)) is True
    assert periode.contains(date(2026, 11, 30)) is False


def test_periode_sebelumnya_dari_bulan_ini() -> None:
    """Pembanding bulan ini adalah bulan lalu."""
    periode = resolve_period("bulan-ini", today=HARI_INI)
    sebelumnya = periode.previous()

    assert sebelumnya.start == date(2026, 11, 1)
    assert sebelumnya.end == date(2026, 11, 30)


def test_periode_sebelumnya_dari_hari_ini() -> None:
    """Pembanding hari ini adalah kemarin."""
    periode = resolve_period("hari-ini", today=HARI_INI)
    sebelumnya = periode.previous()

    assert sebelumnya.start == date(2026, 12, 17)
    assert sebelumnya.end == date(2026, 12, 17)


def test_periode_sebelumnya_dari_minggu_ini() -> None:
    """Pembanding minggu ini adalah minggu lalu."""
    periode = resolve_period("minggu-ini", today=HARI_INI)
    sebelumnya = periode.previous()

    assert sebelumnya.start == date(2026, 12, 7)
    assert sebelum_end_ok(sebelumnya)


def sebelum_end_ok(periode: Period) -> bool:
    """Bantu: minggu lalu berakhir hari Minggu."""
    return periode.end == date(2026, 12, 13)


def test_periode_sebelumnya_dari_tujuh_hari() -> None:
    """Pembanding tujuh hari terakhir adalah tujuh hari sebelumnya."""
    periode = resolve_period("7-hari", today=HARI_INI)
    sebelumnya = periode.previous()

    assert sebelumnya.start == date(2026, 12, 5)
    assert sebelumnya.end == date(2026, 12, 11)


def test_periode_sebelumnya_dari_tiga_bulan() -> None:
    """Pembanding tiga bulan terakhir adalah tiga bulan sebelumnya."""
    periode = resolve_period("3-bulan", today=HARI_INI)
    sebelumnya = periode.previous()

    assert sebelumnya.start == date(2026, 7, 1)
    assert sebelumnya.end == date(2026, 9, 30)


def test_periode_sebelumnya_dari_tahun_ini() -> None:
    """Pembanding tahun ini adalah tahun lalu."""
    periode = resolve_period("tahun-ini", today=HARI_INI)
    sebelumnya = periode.previous()

    assert sebelumnya.start == date(2025, 1, 1)
    assert sebelumnya.end == date(2025, 12, 31)


def test_periode_dari_rentang_bebas() -> None:
    """Periode bisa dibuat dari rentang tanggal bebas."""
    periode = period_from_range(date(2026, 1, 1), date(2026, 1, 31))

    assert periode.start == date(2026, 1, 1)
    assert periode.end == date(2026, 1, 31)
    assert periode.days == 31


def test_rentang_tanggal_terbalik_ditolak() -> None:
    """Rentang yang terbalik ditolak dengan pesan jelas."""
    with pytest.raises(PeriodError) as info:
        period_from_range(date(2026, 5, 1), date(2026, 4, 1))
    assert "tidak boleh melewati" in info.value.message


def test_periode_sebelumnya_dari_rentang_bebas() -> None:
    """Periode rentang bebas juga punya periode sebelumnya."""
    periode = period_from_range(date(2026, 1, 1), date(2026, 1, 31))
    sebelumnya = periode.previous()

    assert sebelumnya.start == date(2025, 12, 1)
    assert sebelumnya.end == date(2025, 12, 31)

"""Tes pembacaan konfigurasi dari variabel lingkungan.

Membuktikan bahwa rahasia dibaca dari lingkungan/``.env`` dan tidak ditulis
di dalam kode.
"""

from __future__ import annotations

import pytest

from app.core.config import Settings, get_settings


def test_nilai_bawaan() -> None:
    """Tanpa variabel lingkungan, nilai bawaan yang dipakai."""
    settings = Settings(_env_file=None)

    assert settings.app_name == "Finance Intelligence AI"
    assert settings.app_env == "development"
    assert settings.app_timezone == "Asia/Jakarta"
    assert settings.database_url == "sqlite:///./data/finance.db"


def test_membaca_dari_variabel_lingkungan(monkeypatch: pytest.MonkeyPatch) -> None:
    """Nilai dari variabel lingkungan menimpa nilai bawaan."""
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("APP_PORT", "9001")
    monkeypatch.setenv("GEMINI_API_KEY", "kunci-dari-lingkungan")

    settings = Settings(_env_file=None)

    assert settings.app_env == "production"
    assert settings.app_port == 9001
    assert settings.gemini_api_key == "kunci-dari-lingkungan"


def test_secret_key_bawaan_dikenali_sebagai_contoh(monkeypatch: pytest.MonkeyPatch) -> None:
    """Nilai bawaan (contoh dari .env.example) dikenali supaya bisa diperingatkan.

    Variabel lingkungan ``SECRET_KEY`` dihapus lebih dulu, karena fixture
    overarching menyetelnya. Yang diuji di sini adalah **nilai bawaan**.
    """
    monkeypatch.delenv("SECRET_KEY", raising=False)
    settings = Settings(_env_file=None)

    assert settings.is_placeholder_secret is True


def test_secret_key_asli_tidak_dianggap_contoh() -> None:
    """Nilai rahasia yang sungguhan tidak dianggap sebagai nilai contoh."""
    settings = Settings(_env_file=None, secret_key="nilai-acak-yang-panjang-sekali")

    assert settings.is_placeholder_secret is False


def test_secret_key_pendek_dikenali() -> None:
    """SECRET_KEY di bawah 32 byte ditandai sebagai terlalu pendek.

    Kunci yang pendek untuk HMAC-SHA256 tidak ideal; minimal 32 byte adalah
    standar yang umum dipakai.
    """
    assert Settings(_env_file=None, secret_key="pendek").secret_key_too_short is True
    assert Settings(_env_file=None, secret_key="a" * 32).secret_key_too_short is False
    assert Settings(_env_file=None, secret_key="a" * 48).secret_key_too_short is False


def test_secret_key_placeholder_dikenal(monkeypatch: pytest.MonkeyPatch) -> None:
    """Nilai contoh di .env.example dikenali sebagai placeholder."""
    monkeypatch.delenv("SECRET_KEY", raising=False)
    settings = Settings(_env_file=None)

    assert settings.is_placeholder_secret is True
    # Nilai contoh itu sendiri harus cukup panjang, supaya siapa pun yang
    # menyalin .env.example tanpa mengubahnya tidak langsung mendapat
    # peringatan "terlalu pendek" juga.
    assert settings.secret_key_too_short is False


def test_get_settings_menyimpan_hasil() -> None:
    """get_settings dipanggil berulang menghasilkan objek yang sama."""
    get_settings.cache_clear()

    assert get_settings() is get_settings()


def test_rahasia_tidak_tertulis_di_kode() -> None:
    """Berkas sumber tidak memuat nilai rahasia yang sungguhan.

    Tes ini menjaga aturan proyek: rahasia hanya lewat .env. Kalau suatu saat
    ada yang tidak sengaja menempelkan kunci asli ke dalam kode, tes ini gagal.
    """
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent / "app"
    penanda_rahasia = ("AIza", "sk-", "-----BEGIN")

    for berkas in root.rglob("*.py"):
        isi = berkas.read_text(encoding="utf-8")
        for penanda in penanda_rahasia:
            assert penanda not in isi, f"Kemungkinan rahasia ditemukan di {berkas}: {penanda}"

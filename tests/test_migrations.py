"""Tes migrasi database.

Membuktikan bahwa migrasi bisa dinaikkan (upgrade) DAN diturunkan (downgrade).
Migrasi yang tidak bisa dibatalkan berbahaya: kalau ada kesalahan di database
penting, tidak ada jalan kembali.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from alembic import command
from app.models import Base

ROOT = Path(__file__).resolve().parent.parent
EXPECTED_TABLES = {
    "account_transfers",
    "accounts",
    "audit_log",
    "categories",
    "clarifications",
    "forecasts",
    "monthly_plan_items",
    "monthly_plan_realizations",
    "monthly_plans",
    "recurring_rules",
    "refresh_tokens",
    "transactions",
    "users",
}


def _alembic_config(db_url: str) -> Config:
    """Konfigurasi Alembic yang menunjuk ke database sementara."""
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "alembic"))
    config.set_main_option("sqlalchemy.url", db_url)
    return config


@pytest.fixture
def db_url(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    """Alamat database sementara, dipakai oleh Alembic lewat konfigurasi.

    Alembic membaca alamat database dari ``app/core/config.py``. Variabel
    lingkungan diarahkan ke berkas sementara supaya database sungguhan
    (``data/finance.db``) tidak tersentuh.
    """
    url = f"sqlite:///{(tmp_path / 'migrasi.db').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATABASE_URL_UNPOOLED", "")
    return url


def test_upgrade_membuat_seluruh_tabel(db_url: str) -> None:
    """``alembic upgrade head`` membuat kedelapan tabel."""
    command.upgrade(_alembic_config(db_url), "head")

    engine = create_engine(db_url)
    try:
        tabel = set(inspect(engine).get_table_names())
    finally:
        engine.dispose()

    assert EXPECTED_TABLES.issubset(tabel)


def test_downgrade_menghapus_seluruh_tabel(db_url: str) -> None:
    """``alembic downgrade base`` menghapus seluruh tabel.

    Inilah bukti migrasi bisa dibatalkan. Kalau ada kunci asing atau indeks
    yang lupa dihapus di fungsi ``downgrade()``, tes ini gagal.
    """
    config = _alembic_config(db_url)
    command.upgrade(config, "head")
    command.downgrade(config, "base")

    engine = create_engine(db_url)
    try:
        tabel = set(inspect(engine).get_table_names())
    finally:
        engine.dispose()

    # Hanya tabel penanda versi Alembic yang tersisa.
    assert tabel == {"alembic_version"}


def test_migrasi_bisa_diulang_bolak_balik(db_url: str) -> None:
    """Naik-turun-naik beberapa kali tetap berjalan tanpa error."""
    config = _alembic_config(db_url)

    for _ in range(3):
        command.upgrade(config, "head")
        command.downgrade(config, "-1")

    command.upgrade(config, "head")

    engine = create_engine(db_url)
    try:
        tabel = set(inspect(engine).get_table_names())
    finally:
        engine.dispose()

    assert EXPECTED_TABLES.issubset(tabel)


def test_bentuk_database_sama_dengan_model(db_url: str) -> None:
    """Hasil migrasi sama dengan bentuk yang diharapkan model.

    Kalau ada model yang diubah tetapi migrasinya tidak, bentuk keduanya akan
    berbeda dan tes ini gagal — inilah gunanya tes ini.
    """
    command.upgrade(_alembic_config(db_url), "head")

    engine = create_engine(db_url)
    try:
        inspector = inspect(engine)
        tabel_migrasi = set(inspector.get_table_names()) - {"alembic_version"}

        # Bandingkan nama kolom setiap tabel dengan yang diharapkan model.
        for nama_tabel in sorted(tabel_migrasi):
            kolom_db = {c["name"] for c in inspector.get_columns(nama_tabel)}
            kolom_model = {c.name for c in Base.metadata.tables[nama_tabel].columns}
            assert kolom_db == kolom_model, f"kolom {nama_tabel} tidak cocok"
    finally:
        engine.dispose()

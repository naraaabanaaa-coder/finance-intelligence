"""Peralatan bersama untuk tes.

PENTING: setiap tes memakai database sementara sendiri (file di folder tmp),
bukan ``data/finance.db``. Ini supaya tes tidak merusak data sungguhan dan
supaya hasil tes tidak saling mempengaruhi.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import create_db_engine
from app.main import create_app
from app.models import Base

# Kata sandi contoh yang dipakai di banyak tes. Cukup panjang supaya lolos
# aturan kekuatan kata sandi.
PASSWORD_CONTOH = "sandi-panjang-123"


@pytest.fixture(autouse=True)
def _clear_settings_cache(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Pastikan konfigurasi dibaca ulang di setiap tes.

    ``get_settings`` menyimpan hasilnya di memori. Tanpa ini, tes yang mengubah
    variabel lingkungan bisa terpengaruh tes sebelumnya.

    ``SECRET_KEY`` juga diganti dengan nilai tetap khusus tes, supaya token yang
    dibuat satu tes bisa diperiksa tes lain dan tidak bergantung pada isi
    ``.env`` di komputer mana pun.
    """
    monkeypatch.setenv("SECRET_KEY", "kunci-rahasia-khusus-tes-yang-panjang")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    """Database sementara yang kosong, siap dipakai.

    Berkasnya diletakkan di folder sementara milik pytest, jadi otomatis
    terhapus setelah tes selesai.
    """
    db_path = tmp_path / "test.db"
    test_engine = create_db_engine(f"sqlite:///{db_path.as_posix()}")
    Base.metadata.create_all(test_engine)
    try:
        yield test_engine
    finally:
        test_engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    """Sesi database untuk menguji model secara langsung."""
    with Session(engine) as db_session:
        yield db_session


@pytest.fixture
def client(engine: Engine, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """Klien HTTP untuk menguji aplikasi tanpa menjalankan server sungguhan.

    Aplikasi diarahkan ke database sementara milik tes ini, bukan database
    pengembangan. Aplikasi dibuat baru untuk setiap tes supaya tes tidak saling
    mempengaruhi.
    """
    from sqlalchemy.orm import sessionmaker

    from app.core.database import get_session

    # Arahkan sesi database aplikasi ke database sementara milik tes ini.
    test_session_factory = sessionmaker(
        bind=engine, autoflush=False, expire_on_commit=False, future=True
    )

    def _override_get_session() -> Iterator[Session]:
        db_session = test_session_factory()
        try:
            yield db_session
        finally:
            db_session.close()

    app = create_app()
    app.dependency_overrides[get_session] = _override_get_session

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()

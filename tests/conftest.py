"""Peralatan bersama untuk tes."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import create_app


@pytest.fixture
def client() -> Iterator[TestClient]:
    """Klien HTTP untuk menguji aplikasi tanpa menjalankan server sungguhan.

    Aplikasi dibuat baru untuk setiap tes supaya tes tidak saling mempengaruhi.
    """
    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def _clear_settings_cache() -> Iterator[None]:
    """Pastikan konfigurasi dibaca ulang di setiap tes.

    ``get_settings`` menyimpan hasilnya di memori. Tanpa ini, tes yang mengubah
    variabel lingkungan bisa terpengaruh tes sebelumnya.
    """
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()

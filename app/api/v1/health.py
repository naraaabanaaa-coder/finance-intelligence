"""Endpoint pemeriksaan kesehatan.

Dipakai untuk memastikan server benar-benar hidup. Belum menyentuh database,
karena database baru ada pada Tahap 3.
"""

from __future__ import annotations

from fastapi import APIRouter

from app import __version__
from app.core.config import get_settings
from app.schemas.health import HealthResponse

router = APIRouter()


@router.get("/health", response_model=HealthResponse, summary="Pemeriksaan kesehatan")
def health() -> HealthResponse:
    """Kembalikan status server.

    ``status`` selalu ``"ok"`` kalau jawaban ini terkirim — kalau server mati,
    permintaan ini tidak akan terjawab sama sekali.
    """
    settings = get_settings()
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        app_env=settings.app_env,
        version=__version__,
    )

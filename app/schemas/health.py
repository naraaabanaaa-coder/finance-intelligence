"""Bentuk data untuk endpoint kesehatan."""

from __future__ import annotations

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Jawaban ``GET /health``."""

    status: str = Field(description="Selalu 'ok' kalau server menjawab")
    app_name: str = Field(description="Nama aplikasi dari konfigurasi")
    app_env: str = Field(description="Mode berjalan: development atau production")
    version: str = Field(description="Versi backend")

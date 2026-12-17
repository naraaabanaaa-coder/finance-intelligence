"""Titik masuk aplikasi backend Finance Intelligence AI.

Menjalankan server untuk pengembangan:

    uvicorn app.main:app --reload

Dokumentasi API otomatis tersedia di ``/docs``.
"""

from __future__ import annotations

from fastapi import FastAPI

from app import __version__
from app.api.v1 import api_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import get_logger, setup_logging

logger = get_logger(__name__)

DESCRIPTION = """
Backend aplikasi keuangan pribadi Finance Intelligence AI.

Prinsip yang berlaku di seluruh API:

- AI tidak pernah menulis ke database.
- AI tidak pernah menghitung uang.
- Tidak ada transaksi tersimpan tanpa konfirmasi pengguna.
- Kalau data kurang, jawabannya "data belum cukup" — bukan angka karangan.
""".strip()


def create_app() -> FastAPI:
    """Buat dan siapkan aplikasi FastAPI.

    Dibuat sebagai fungsi supaya tes bisa membuat aplikasi baru yang bersih
    tanpa saling mempengaruhi.
    """
    settings = get_settings()
    setup_logging("DEBUG" if settings.is_development else "INFO")

    app = FastAPI(
        title=settings.app_name,
        description=DESCRIPTION,
        version=__version__,
        docs_url="/docs",
        redoc_url=None,
        openapi_url="/openapi.json",
    )

    register_exception_handlers(app)

    # Pemeriksaan kesehatan di dua alamat: "/" untuk pemantauan sederhana
    # (misalnya layanan hosting), dan "/api/v1" untuk pemakaian dari aplikasi.
    @app.get("/health", tags=["kesehatan"], summary="Pemeriksaan kesehatan (akar)")
    def health_root() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(api_router, prefix="/api/v1")

    if settings.is_placeholder_secret:
        logger.warning(
            "SECRET_KEY masih berisi nilai contoh. Ganti sebelum dipakai di luar pengembangan."
        )
    elif settings.secret_key_too_short:
        logger.warning(
            "SECRET_KEY lebih pendek dari 32 byte. Sebaiknya pakai kunci acak yang lebih panjang."
        )

    logger.info(
        "aplikasi siap",
        extra={"app_env": settings.app_env, "version": __version__},
    )
    return app


app = create_app()

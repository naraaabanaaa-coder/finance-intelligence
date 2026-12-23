"""Ketergantungan (dependency) FastAPI yang dipakai di banyak endpoint.

Yang paling penting di sini adalah ``get_current_user``: cara setiap endpoint
mengetahui siapa yang sedang memakai aplikasi. Setiap endpoint yang menyentuh
data pengguna WAJIB memakainya, lalu memeriksa bahwa data yang diminta memang
milik pengguna itu.

Ada satu dependency lain: ``get_ai_client``. Pengguna yang memakai aplikasi
bisa memasukkan kunci API sendiri lewat perangkat, jadi kunci itu dikirim per
permintaan dan **tidak pernah** disimpan di server.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.ai.base import AIClient
from app.ai.registry import build_client
from app.core.config import get_settings
from app.core.database import get_session
from app.models import User
from app.services import auth_service
from app.services.auth_service import AuthError

SessionDep = Annotated[Session, Depends(get_session)]

# Header yang dipakai aplikasi ponsel untuk mengirim pilihan penyedia AI.
HEADER_PROVIDER = "X-AI-Provider"

# Header yang dipakai aplikasi ponsel untuk mengirim kunci API miliknya
# sendiri. Nilainya hanya dipakai selama satu permintaan dan tidak pernah
# disimpan di server maupun ditulis ke log.
HEADER_API_KEY = "X-AI-Key"


def _extract_bearer_token(request: Request) -> str | None:
    """Ambil token dari header ``Authorization: Bearer <token>``."""
    header = request.headers.get("Authorization", "")
    if not header:
        return None

    bagian = header.split(maxsplit=1)
    if len(bagian) != 2 or bagian[0].lower() != "bearer":
        return None

    token = bagian[1].strip()
    return token or None


def get_current_user(request: Request, session: SessionDep) -> User:
    """Ambil pengguna yang sedang masuk.

    Melempar 401 dengan bentuk error seragam kalau token tidak ada, tidak sah,
    atau sudah kedaluwarsa.
    """
    token = _extract_bearer_token(request)
    if token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Anda perlu masuk terlebih dahulu.",
        )

    try:
        return auth_service.get_user_from_token(session, token)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_ai_client(request: Request) -> AIClient | None:
    """Buat klien AI untuk satu permintaan, kalau penggunanya membawa kunci.

    Aplikasi ponsel menyimpan pilihan penyedia dan kunci API miliknya sendiri
    di perangkat, lalu mengirimkannya sebagai header pada permintaan yang
    memang butuh AI:

    - ``X-AI-Provider``: id penyedia (``gemini``, ``claude``, atau ``openai``);
    - ``X-AI-Key``: kunci API-nya.

    Kunci **tidak pernah** disimpan di server, tidak pernah ditulis ke log,
    dan hanya dipakai selama satu permintaan ini berjalan.

    Kalau header tidak ada, dikembalikan ``None``. Endpoint yang memakai ini
    lalu memakai konfigurasi server seperti biasa (lihat
    ``app/services/extraction_service.py``), jadi perilaku lama tidak berubah.
    """
    api_key = request.headers.get(HEADER_API_KEY, "").strip()
    if not api_key:
        return None

    provider = request.headers.get(HEADER_PROVIDER, "").strip()
    settings = get_settings()

    return build_client(
        provider,
        api_key,
        timeout_seconds=settings.llm_timeout_seconds,
    )


AIClientDep = Annotated[AIClient | None, Depends(get_ai_client)]

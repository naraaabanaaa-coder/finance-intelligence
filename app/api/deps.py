"""Ketergantungan (dependency) FastAPI yang dipakai di banyak endpoint.

Yang paling penting di sini adalah ``get_current_user``: cara setiap endpoint
mengetahui siapa yang sedang memakai aplikasi. Setiap endpoint yang menyentuh
data pengguna WAJIB memakainya, lalu memeriksa bahwa data yang diminta memang
milik pengguna itu.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.models import User
from app.services import auth_service
from app.services.auth_service import AuthError

SessionDep = Annotated[Session, Depends(get_session)]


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

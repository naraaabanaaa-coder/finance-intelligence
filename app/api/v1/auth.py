"""Endpoint autentikasi.

Semua pesan yang dikembalikan sudah dalam bahasa Indonesia dan siap ditampilkan
ke pengguna.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from app.api.deps import CurrentUser, SessionDep
from app.schemas.auth import (
    AuthResponse,
    ChangePasswordRequest,
    LoginRequest,
    MessageResponse,
    RefreshRequest,
    RefreshResponse,
    RegisterRequest,
    UpdateProfileRequest,
    UserResponse,
)
from app.services import auth_service
from app.services.auth_service import AuthError

router = APIRouter(prefix="/auth", tags=["autentikasi"])


def _raise_http(exc: AuthError) -> None:
    """Ubah AuthError menjadi jawaban HTTP dengan pesan bahasa Indonesia."""
    raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Daftar akun baru",
)
def register(payload: RegisterRequest, session: SessionDep) -> AuthResponse:
    """Daftarkan pengguna baru dan langsung berikan token.

    Pengguna baru otomatis mendapat kategori bawaan bahasa Indonesia
    (ditambahkan pada Tahap 5).
    """
    try:
        user = auth_service.register_user(
            session,
            email=payload.email,
            password=payload.password,
            display_name=payload.display_name,
            timezone=payload.timezone,
        )
        access_token, refresh_token, expires_in = auth_service.issue_tokens(session, user)
        session.commit()
    except AuthError as exc:
        session.rollback()
        _raise_http(exc)

    return AuthResponse(
        user=UserResponse.model_validate(user),
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=expires_in,
    )


@router.post("/login", response_model=AuthResponse, summary="Masuk")
def login(payload: LoginRequest, session: SessionDep) -> AuthResponse:
    """Masuk dengan email dan kata sandi.

    Pesan gagal selalu sama, baik emailnya tidak terdaftar maupun kata sandinya
    salah — supaya halaman ini tidak bisa dipakai menebak email terdaftar.
    """
    try:
        user = auth_service.authenticate_user(
            session, email=payload.email, password=payload.password
        )
        access_token, refresh_token, expires_in = auth_service.issue_tokens(session, user)
        session.commit()
    except AuthError as exc:
        session.rollback()
        _raise_http(exc)

    return AuthResponse(
        user=UserResponse.model_validate(user),
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=expires_in,
    )


@router.post("/refresh", response_model=RefreshResponse, summary="Perbarui token")
def refresh(payload: RefreshRequest, session: SessionDep) -> RefreshResponse:
    """Tukar refresh token dengan sepasang token baru.

    Refresh token lama langsung dicabut (diputar), jadi tidak bisa dipakai dua
    kali.
    """
    try:
        access_token, refresh_token, expires_in = auth_service.refresh_tokens(
            session, refresh_token=payload.refresh_token
        )
        session.commit()
    except AuthError as exc:
        session.rollback()
        _raise_http(exc)

    return RefreshResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=expires_in,
    )


@router.post("/logout", response_model=MessageResponse, summary="Keluar")
def logout(payload: RefreshRequest, session: SessionDep) -> MessageResponse:
    """Cabut refresh token.

    Selalu berhasil dari sudut pandang pengguna, walaupun tokennya ternyata
    sudah tidak berlaku — keluar tidak boleh gagal.
    """
    auth_service.logout(session, refresh_token=payload.refresh_token)
    session.commit()
    return MessageResponse(message="Anda sudah keluar.")


@router.get("/me", response_model=UserResponse, summary="Data pengguna yang sedang masuk")
def read_me(current_user: CurrentUser) -> UserResponse:
    """Kembalikan profil pengguna yang sedang masuk."""
    return UserResponse.model_validate(current_user)


@router.patch("/me", response_model=UserResponse, summary="Ubah profil")
def update_me(
    payload: UpdateProfileRequest,
    current_user: CurrentUser,
    session: SessionDep,
) -> UserResponse:
    """Ubah nama panggilan, zona waktu, atau mata uang."""
    try:
        user = auth_service.update_profile(
            session,
            user=current_user,
            display_name=payload.display_name,
            timezone=payload.timezone,
            currency=payload.currency,
        )
        session.commit()
    except AuthError as exc:
        session.rollback()
        _raise_http(exc)

    return UserResponse.model_validate(user)


@router.post("/change-password", response_model=MessageResponse, summary="Ganti kata sandi")
def change_password(
    payload: ChangePasswordRequest,
    current_user: CurrentUser,
    session: SessionDep,
) -> MessageResponse:
    """Ganti kata sandi dan cabut seluruh sesi lain.

    Sesudah ini, semua refresh token pengguna tidak berlaku lagi. Pengguna
    perlu masuk kembali di perangkat lain.
    """
    try:
        auth_service.change_password(
            session,
            user=current_user,
            current_password=payload.current_password,
            new_password=payload.new_password,
        )
        session.commit()
    except AuthError as exc:
        session.rollback()
        _raise_http(exc)

    return MessageResponse(
        message="Kata sandi berhasil diganti. Silakan masuk kembali di perangkat lain."
    )

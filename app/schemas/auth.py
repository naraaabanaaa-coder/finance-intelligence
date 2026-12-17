"""Bentuk data untuk autentikasi.

Aturan penting: **tidak ada satu pun skema di sini yang mengembalikan
``password_hash``.** Pydantic hanya mengirim kolom yang dideklarasikan, jadi
kolom itu tidak mungkin bocor ke jawaban API secara tidak sengaja.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.core.security import MAX_PASSWORD_LENGTH, MIN_PASSWORD_LENGTH


class RegisterRequest(BaseModel):
    """Data yang dikirim saat mendaftar."""

    email: EmailStr = Field(description="Alamat email, dipakai untuk masuk")
    password: str = Field(
        min_length=MIN_PASSWORD_LENGTH,
        max_length=MAX_PASSWORD_LENGTH,
        description="Kata sandi minimal 8 karakter",
    )
    display_name: str | None = Field(default=None, max_length=100, description="Nama panggilan")
    timezone: str = Field(default="Asia/Jakarta", max_length=64, description="Zona waktu pengguna")


class LoginRequest(BaseModel):
    """Data yang dikirim saat masuk."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)


class RefreshRequest(BaseModel):
    """Permintaan menukar refresh token dengan access token baru."""

    refresh_token: str = Field(min_length=1)


class ChangePasswordRequest(BaseModel):
    """Permintaan mengganti kata sandi."""

    current_password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)
    new_password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_LENGTH)


class UpdateProfileRequest(BaseModel):
    """Permintaan mengubah profil. Semua kolom opsional."""

    display_name: str | None = Field(default=None, max_length=100)
    timezone: str | None = Field(default=None, max_length=64)
    currency: str | None = Field(default=None, min_length=3, max_length=3)


class UserResponse(BaseModel):
    """Data pengguna yang boleh dikirim ke aplikasi.

    Perhatikan: ``password_hash`` TIDAK ada di sini, jadi tidak mungkin terkirim.
    """

    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    display_name: str | None
    timezone: str
    currency: str
    is_active: bool
    created_at: datetime


class TokenPair(BaseModel):
    """Sepasang token hasil pendaftaran atau masuk."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="Masa berlaku access token, dalam detik")


class AuthResponse(BaseModel):
    """Jawaban pendaftaran dan masuk."""

    user: UserResponse
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class RefreshResponse(BaseModel):
    """Jawaban penukaran refresh token."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class MessageResponse(BaseModel):
    """Jawaban sederhana berisi pesan."""

    message: str

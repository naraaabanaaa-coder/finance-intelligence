"""Keamanan: hash kata sandi dan token JWT.

Aturan proyek:
- Kata sandi HANYA disimpan sebagai hash Argon2id. Kata sandi asli tidak
  pernah disimpan, tidak pernah dicatat di log, dan tidak pernah dikirim balik.
- Algoritma JWT ditetapkan di kode. Nilai ``alg`` dari klien TIDAK PERNAH
  dipercaya — itu celah keamanan klasik yang memungkinkan penyerang memalsukan
  token.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from app.core.config import get_settings

# Parameter Argon2id. Nilai ini adalah bawaan yang wajar: cukup lambat untuk
# menyulitkan pemecahan paksa, tetapi masih nyaman dipakai di server kecil.
_password_hasher = PasswordHasher()

# Algoritma yang dipakai. Ditetapkan di sini, bukan dibaca dari token.
JWT_ALGORITHM = "HS256"

TokenType = Literal["access", "refresh"]

# Panjang minimal kata sandi. Ditulis di satu tempat supaya aturan ini sama
# di seluruh aplikasi.
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128


class TokenError(Exception):
    """Token tidak sah, kedaluwarsa, atau jenisnya salah."""


# ---------------------------------------------------------------------------
# Kata sandi
# ---------------------------------------------------------------------------


def hash_password(password: str) -> str:
    """Ubah kata sandi menjadi hash Argon2id.

    Hasilnya selalu berbeda untuk kata sandi yang sama, karena Argon2
    menyisipkan nilai acak (*salt*) ke dalam hash. Ini disengaja: dua pengguna
    dengan kata sandi sama tetap punya hash berbeda.
    """
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Periksa apakah kata sandi cocok dengan hash-nya.

    Mengembalikan ``False`` untuk kata sandi salah DAN untuk hash yang rusak.
    Tidak pernah melempar error ke pemanggil, supaya alur masuk tetap seragam.
    """
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError, ValueError):
        return False


def needs_rehash(password_hash: str) -> bool:
    """True kalau hash dibuat dengan parameter Argon2 yang sudah usang.

    Dipakai untuk memperbarui hash diam-diam saat pengguna masuk, kalau nanti
    parameter Argon2 dinaikkan.
    """
    try:
        return _password_hasher.check_needs_rehash(password_hash)
    except (InvalidHashError, ValueError):
        return True


def validate_password_strength(password: str) -> list[str]:
    """Periksa kekuatan kata sandi.

    Mengembalikan daftar masalah dalam bahasa Indonesia. Daftar kosong berarti
    kata sandi diterima. Aturannya sengaja tidak berlebihan: yang penting
    panjang, bukan campuran simbol yang membuat orang menulis kata sandi di
    kertas.
    """
    masalah: list[str] = []

    if len(password) < MIN_PASSWORD_LENGTH:
        masalah.append(f"Kata sandi minimal {MIN_PASSWORD_LENGTH} karakter.")
    if len(password) > MAX_PASSWORD_LENGTH:
        masalah.append(f"Kata sandi maksimal {MAX_PASSWORD_LENGTH} karakter.")
    if password.strip() == "":
        masalah.append("Kata sandi tidak boleh kosong.")
    if password.lower() in _COMMON_PASSWORDS:
        masalah.append("Kata sandi terlalu mudah ditebak. Mohon pakai yang lain.")

    return masalah


# Kata sandi yang sangat sering dipakai. Daftar pendek ini bukan pengaman
# utama (Argon2 yang mengamankan), hanya mencegah yang paling buruk.
_COMMON_PASSWORDS = frozenset(
    {
        "password",
        "password123",
        "12345678",
        "123456789",
        "qwerty123",
        "admin123",
        "katasandi",
        "rahasia123",
        "iloveyou",
    }
)


# ---------------------------------------------------------------------------
# Token JWT
# ---------------------------------------------------------------------------


def _create_token(
    *,
    user_id: str,
    token_type: TokenType,
    expires_delta: timedelta,
    token_id: str | None = None,
) -> tuple[str, str, datetime]:
    """Buat satu token JWT.

    Mengembalikan (token, jti, waktu_kedaluwarsa). ``jti`` adalah id unik token
    yang disimpan di database untuk refresh token, supaya token bisa dicabut.
    """
    settings = get_settings()
    sekarang = datetime.now(UTC)
    kedaluwarsa = sekarang + expires_delta
    jti = token_id or uuid.uuid4().hex

    payload: dict[str, Any] = {
        "sub": user_id,  # siapa pemilik token
        "type": token_type,  # access atau refresh
        "iat": int(sekarang.timestamp()),
        "exp": int(kedaluwarsa.timestamp()),
        "jti": jti,
    }

    token = jwt.encode(payload, settings.secret_key, algorithm=JWT_ALGORITHM)
    return token, jti, kedaluwarsa


def create_access_token(user_id: str) -> str:
    """Buat access token berumur pendek.

    Umur pendek disengaja: kalau token ini dicuri, masa pakainya singkat.
    """
    settings = get_settings()
    token, _, _ = _create_token(
        user_id=user_id,
        token_type="access",
        expires_delta=timedelta(minutes=settings.access_token_expire_minutes),
    )
    return token


def create_refresh_token(user_id: str, token_id: str | None = None) -> tuple[str, str, datetime]:
    """Buat refresh token berumur panjang.

    Mengembalikan (token, jti, kedaluwarsa). ``jti`` disimpan di database
    supaya token ini bisa dicabut saat pengguna keluar.
    """
    settings = get_settings()
    return _create_token(
        user_id=user_id,
        token_type="refresh",
        expires_delta=timedelta(days=settings.refresh_token_expire_days),
        token_id=token_id,
    )


def decode_token(token: str, *, expected_type: TokenType | None = None) -> dict[str, Any]:
    """Baca dan periksa token JWT.

    Memeriksa tanda tangan, masa berlaku, dan jenis token. Melempar
    ``TokenError`` kalau ada yang tidak beres — pesannya umum, tidak membocorkan
    alasan teknis ke pengguna.
    """
    settings = get_settings()

    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            # Daftar algoritma yang DIIZINKAN ditulis di sini. Tanpa ini,
            # PyJWT menolak semua algoritma kecuali yang kita sebutkan — dan
            # itulah yang kita mau.
            algorithms=[JWT_ALGORITHM],
            options={"require": ["exp", "sub", "type"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise TokenError("Sesi Anda sudah berakhir. Mohon masuk kembali.") from exc
    except jwt.InvalidTokenError as exc:
        raise TokenError("Token tidak sah.") from exc

    if expected_type is not None and payload.get("type") != expected_type:
        raise TokenError("Jenis token tidak sesuai.")

    return payload

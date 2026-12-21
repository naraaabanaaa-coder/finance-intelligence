"""Aturan bisnis autentikasi.

Lapisan ini memutuskan apa yang boleh dan tidak boleh. Lapisan API hanya
menerjemahkan permintaan HTTP menjadi pemanggilan fungsi di sini, dan
lapisan repositori hanya menyentuh database.
"""

from __future__ import annotations

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ErrorCode
from app.core.security import (
    TokenError,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    needs_rehash,
    validate_password_strength,
    verify_password,
)
from app.models import User
from app.repositories import user_repository
from app.services import category_service


class AuthError(Exception):
    """Kegagalan autentikasi yang aman ditampilkan ke pengguna.

    Membawa kode error dan kode status HTTP supaya lapisan API tinggal
    meneruskannya tanpa perlu tahu aturan bisnisnya.
    """

    def __init__(self, message: str, *, code: ErrorCode, status_code: int) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code


def _unauthorized(message: str) -> AuthError:
    """Kesalahan 401 dengan pesan yang aman."""
    return AuthError(message, code=ErrorCode.UNAUTHORIZED, status_code=401)


def _validation(message: str) -> AuthError:
    """Kesalahan 422 dengan pesan bahasa Indonesia."""
    return AuthError(message, code=ErrorCode.VALIDATION_ERROR, status_code=422)


def _conflict(message: str) -> AuthError:
    """Kesalahan 409 (misalnya email sudah terpakai)."""
    return AuthError(message, code=ErrorCode.CONFLICT, status_code=409)


# Pesan gagal masuk. Sengaja SAMA untuk "email tidak terdaftar" dan "kata sandi
# salah". Kalau dibedakan, orang lain bisa memakai halaman masuk untuk menebak
# email mana yang terdaftar di aplikasi ini.
_LOGIN_FAILED_MESSAGE = "Email atau kata sandi tidak cocok."


def _validasi_timezone(timezone: str) -> str:
    """Pastikan nama zona waktu dikenal oleh IANA tzdata."""
    nama = timezone.strip()
    try:
        ZoneInfo(nama)
    except (ZoneInfoNotFoundError, ValueError, KeyError) as exc:
        raise _validation(
            f"Zona waktu '{nama}' tidak dikenal. Contoh yang benar: Asia/Jakarta."
        ) from exc
    return nama


def register_user(
    session: Session,
    *,
    email: str,
    password: str,
    display_name: str | None = None,
    timezone: str = "Asia/Jakarta",
) -> User:
    """Daftarkan pengguna baru.

    Melempar ``AuthError`` kalau email sudah terpakai atau kata sandi terlalu
    lemah.
    """
    masalah = validate_password_strength(password)
    if masalah:
        raise _validation(" ".join(masalah))

    zona = _validasi_timezone(timezone)

    if user_repository.get_user_by_email(session, email) is not None:
        # Catatan: ini memang memberi tahu bahwa email sudah terdaftar. Untuk
        # pendaftaran, itu tidak bisa dihindari — pengguna harus tahu kenapa
        # pendaftarannya gagal. Yang dijaga adalah halaman MASUK, bukan ini.
        raise _conflict("Email ini sudah terdaftar. Silakan masuk atau pakai email lain.")

    try:
        user = user_repository.create_user(
            session,
            email=email,
            password_hash=hash_password(password),
            display_name=display_name,
            timezone=zona,
        )
    except IntegrityError as exc:
        session.rollback()
        raise _conflict("Email ini sudah terdaftar. Silakan masuk atau pakai email lain.") from exc

    # Pengguna baru langsung mendapat kategori bawaan bahasa Indonesia, supaya
    # dia tidak perlu membuat kategori dari nol sebelum bisa mencatat transaksi.
    category_service.seed_default_categories(session, user_id=user.id)

    return user


def authenticate_user(session: Session, *, email: str, password: str) -> User:
    """Periksa email dan kata sandi.

    Selalu melempar pesan yang sama kalau gagal, apa pun penyebabnya.
    """
    user = user_repository.get_user_by_email(session, email)

    if user is None:
        # Tetap jalankan verifikasi terhadap hash palsu, supaya waktu jawabannya
        # mirip dengan kasus "email ada tapi sandi salah". Tanpa ini, selisih
        # waktu jawaban bisa dipakai menebak email mana yang terdaftar.
        verify_password(password, _DUMMY_HASH)
        raise _unauthorized(_LOGIN_FAILED_MESSAGE)

    if not verify_password(password, user.password_hash):
        raise _unauthorized(_LOGIN_FAILED_MESSAGE)

    if not user.is_active:
        raise AuthError(
            "Akun ini sedang dinonaktifkan.",
            code=ErrorCode.FORBIDDEN,
            status_code=403,
        )

    # Kalau parameter Argon2 sudah dinaikkan, perbarui hash diam-diam.
    if needs_rehash(user.password_hash):
        user_repository.update_password_hash(session, user, hash_password(password))

    return user


# Hash palsu untuk menyamakan waktu jawaban. Dibuat dari kata sandi acak yang
# tidak pernah dipakai siapa pun.
_DUMMY_HASH = (
    "$argon2id$v=19$m=65536,t=3,p=4$"
    "c2FsdHNhbHRzYWx0c2FsdA$"
    "K4Xb0hQ0hQ0hQ0hQ0hQ0hQ0hQ0hQ0hQ0hQ0hQ0hQ0hQ"
)


def issue_tokens(session: Session, user: User) -> tuple[str, str, int]:
    """Terbitkan access token dan refresh token baru.

    Mengembalikan (access_token, refresh_token, expires_in_detik).
    """
    settings = get_settings()

    # Bersihkan catatan token lama yang sudah kedaluwarsa supaya tabel tidak
    # tumbuh tanpa batas.
    user_repository.purge_expired_tokens(session, user.id)

    access_token = create_access_token(user.id)
    refresh_token, jti, expires_at = create_refresh_token(user.id)

    user_repository.create_refresh_token(session, user_id=user.id, jti=jti, expires_at=expires_at)

    return access_token, refresh_token, settings.access_token_expire_minutes * 60


def refresh_tokens(session: Session, *, refresh_token: str) -> tuple[str, str, int]:
    """Tukar refresh token dengan sepasang token baru.

    Refresh token lama **langsung dicabut** (diputar). Ini penting: kalau token
    lama tetap berlaku, pencuri token bisa terus memakainya.
    """
    try:
        payload = decode_token(refresh_token, expected_type="refresh")
    except TokenError as exc:
        raise _unauthorized(str(exc)) from exc

    jti = payload.get("jti")
    user_id = payload.get("sub")
    if not jti or not user_id:
        raise _unauthorized("Token tidak sah.")

    catatan = user_repository.get_refresh_token(session, jti)
    if catatan is None or not catatan.is_active:
        raise _unauthorized("Sesi Anda sudah berakhir. Mohon masuk kembali.")

    user = user_repository.get_user_by_id(session, user_id)
    if user is None or not user.is_active:
        raise _unauthorized("Sesi Anda sudah berakhir. Mohon masuk kembali.")

    # Putar token: cabut yang lama, terbitkan yang baru.
    user_repository.revoke_refresh_token(session, catatan)
    return issue_tokens(session, user)


def logout(session: Session, *, refresh_token: str) -> None:
    """Cabut satu refresh token.

    Tidak melempar error kalau token tidak ditemukan — keluar harus selalu
    berhasil dari sudut pandang pengguna.
    """
    try:
        payload = decode_token(refresh_token, expected_type="refresh")
    except TokenError:
        return

    jti = payload.get("jti")
    if not jti:
        return

    catatan = user_repository.get_refresh_token(session, jti)
    if catatan is not None:
        user_repository.revoke_refresh_token(session, catatan)


def change_password(
    session: Session,
    *,
    user: User,
    current_password: str,
    new_password: str,
) -> None:
    """Ganti kata sandi pengguna.

    Seluruh sesi lain dicabut. Alasannya: orang biasanya mengganti kata sandi
    justru karena menduga akunnya sudah dibobol — kalau sesi penyerang tetap
    hidup, penggantian itu tidak ada gunanya.
    """
    if not verify_password(current_password, user.password_hash):
        raise _unauthorized("Kata sandi saat ini tidak cocok.")

    masalah = validate_password_strength(new_password)
    if masalah:
        raise _validation(" ".join(masalah))

    if verify_password(new_password, user.password_hash):
        raise _validation("Kata sandi baru harus berbeda dari kata sandi saat ini.")

    user_repository.update_password_hash(session, user, hash_password(new_password))
    user_repository.revoke_all_user_tokens(session, user.id)


def get_user_from_token(session: Session, token: str) -> User:
    """Ambil pengguna dari access token. Dipakai oleh dependency FastAPI."""
    try:
        payload = decode_token(token, expected_type="access")
    except TokenError as exc:
        raise _unauthorized(str(exc)) from exc

    user_id = payload.get("sub")
    if not user_id:
        raise _unauthorized("Token tidak sah.")

    user = user_repository.get_user_by_id(session, user_id)
    if user is None:
        raise _unauthorized("Sesi Anda sudah berakhir. Mohon masuk kembali.")
    if not user.is_active:
        raise AuthError(
            "Akun ini sedang dinonaktifkan.",
            code=ErrorCode.FORBIDDEN,
            status_code=403,
        )

    return user


def update_profile(
    session: Session,
    *,
    user: User,
    display_name: str | None = None,
    timezone: str | None = None,
    currency: str | None = None,
) -> User:
    """Ubah profil pengguna."""
    if currency is not None and len(currency.strip()) != 3:
        raise _validation("Kode mata uang harus 3 huruf, contoh IDR.")

    if timezone is not None:
        timezone = _validasi_timezone(timezone)

    return user_repository.update_user_profile(
        session,
        user,
        display_name=display_name,
        timezone=timezone,
        currency=currency,
    )


__all__ = [
    "AuthError",
    "authenticate_user",
    "change_password",
    "get_user_from_token",
    "issue_tokens",
    "logout",
    "refresh_tokens",
    "register_user",
    "update_profile",
]

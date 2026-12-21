"""Akses database untuk tabel ``users`` dan ``refresh_tokens``.

Aturan proyek: hanya lapisan ini yang boleh menyentuh database. Lapisan
layanan memanggil fungsi di sini; lapisan API tidak menyentuh database sama
sekali.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import RefreshToken, User


def normalize_email(email: str) -> str:
    """Ubah email ke bentuk baku (huruf kecil semua).

    Pustaka validasi email hanya menurunkan huruf pada bagian domain
    (``Budi@Contoh.COM`` menjadi ``Budi@contoh.com``). Untuk pencarian, seluruh
    email perlu huruf kecil — kalau tidak, ``Budi@contoh.com`` dan
    ``budi@contoh.com`` akan dianggap dua akun berbeda.
    """
    return email.strip().lower()


def get_user_by_id(session: Session, user_id: str) -> User | None:
    """Ambil pengguna berdasarkan id."""
    return session.get(User, user_id)


def get_user_by_email(session: Session, email: str) -> User | None:
    """Ambil pengguna berdasarkan email (tanpa membedakan huruf besar/kecil)."""
    stmt = select(User).where(User.email == normalize_email(email))
    return session.scalars(stmt).first()


def list_users(session: Session, *, limit: int = 1000) -> list[User]:
    """Daftar semua pengguna.

    Dipakai perintah perawatan (misalnya membersihkan draf telantar) yang
    perlu berjalan untuk semua pengguna, bukan cuma satu.
    """
    stmt = select(User).order_by(User.created_at.asc()).limit(limit)
    return list(session.scalars(stmt))


def create_user(
    session: Session,
    *,
    email: str,
    password_hash: str,
    display_name: str | None = None,
    timezone: str = "Asia/Jakarta",
    currency: str = "IDR",
) -> User:
    """Buat pengguna baru.

    Pemanggil bertanggung jawab memastikan email belum terpakai. Pemeriksaan itu
    ada di lapisan layanan supaya pesannya bisa dalam bahasa Indonesia.
    """
    user = User(
        email=normalize_email(email),
        password_hash=password_hash,
        display_name=display_name,
        timezone=timezone,
        currency=currency,
    )
    session.add(user)
    session.flush()
    return user


def update_user_profile(
    session: Session,
    user: User,
    *,
    display_name: str | None = None,
    timezone: str | None = None,
    currency: str | None = None,
) -> User:
    """Ubah profil pengguna. Kolom yang bernilai None tidak diubah."""
    if display_name is not None:
        user.display_name = display_name
    if timezone is not None:
        user.timezone = timezone
    if currency is not None:
        user.currency = currency.upper()
    session.flush()
    return user


def update_password_hash(session: Session, user: User, password_hash: str) -> None:
    """Ganti hash kata sandi pengguna."""
    user.password_hash = password_hash
    session.flush()


# ---------------------------------------------------------------------------
# Refresh token
# ---------------------------------------------------------------------------


def create_refresh_token(
    session: Session,
    *,
    user_id: str,
    jti: str,
    expires_at: datetime,
) -> RefreshToken:
    """Catat refresh token yang baru diterbitkan."""
    token = RefreshToken(user_id=user_id, jti=jti, expires_at=expires_at)
    session.add(token)
    session.flush()
    return token


def get_refresh_token(session: Session, jti: str) -> RefreshToken | None:
    """Ambil catatan refresh token berdasarkan jti."""
    stmt = select(RefreshToken).where(RefreshToken.jti == jti)
    return session.scalars(stmt).first()


def revoke_refresh_token(session: Session, token: RefreshToken) -> None:
    """Cabut satu refresh token."""
    if token.revoked_at is None:
        token.revoked_at = datetime.now(UTC)
        session.flush()


def revoke_all_user_tokens(session: Session, user_id: str) -> int:
    """Cabut SELURUH refresh token milik satu pengguna.

    Dipakai saat mengganti kata sandi. Kalau kata sandi diganti karena akun
    mungkin sudah dibobol, sesi lama harus ikut mati — kalau tidak, penyerang
    tetap punya akses.
    """
    stmt = select(RefreshToken).where(
        RefreshToken.user_id == user_id,
        RefreshToken.revoked_at.is_(None),
    )
    tokens = list(session.scalars(stmt))
    sekarang = datetime.now(UTC)
    for token in tokens:
        token.revoked_at = sekarang
    session.flush()
    return len(tokens)


def purge_expired_tokens(session: Session, user_id: str) -> int:
    """Hapus catatan refresh token yang sudah kedaluwarsa.

    Menjaga tabel tidak tumbuh tanpa batas. Dipanggil saat pengguna masuk.
    """
    stmt = select(RefreshToken).where(
        RefreshToken.user_id == user_id,
        RefreshToken.expires_at < datetime.now(UTC),
    )
    tokens = list(session.scalars(stmt))
    for token in tokens:
        session.delete(token)
    session.flush()
    return len(tokens)

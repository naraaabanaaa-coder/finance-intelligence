"""Dasar untuk seluruh model database.

Berisi kelas ``Base`` dan perkakas bersama: pembuat id, kolom waktu, dan
campuran (mixin) yang dipakai berulang di banyak tabel.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, MetaData
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Aturan penamaan batasan (constraint). Tanpa ini, Alembic memberi nama acak
# pada indeks dan kunci asing, sehingga migrasi "turun" (downgrade) sulit dan
# rawan gagal. Nama yang konsisten membuat migrasi bisa dibalik dengan aman.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Kelas dasar seluruh tabel."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def new_id(prefix: str) -> str:
    """Buat id baru yang tidak berurutan.

    Contoh hasil: ``t_9f2c...``. Dipakai awalan supaya jenis data langsung
    terlihat, dan memakai UUID supaya id tidak bisa ditebak. Id berurutan
    (1, 2, 3) berbahaya: orang bisa menebak id milik pengguna lain.
    """
    return f"{prefix}_{uuid.uuid4().hex}"


def utcnow() -> datetime:
    """Waktu sekarang dalam UTC.

    Seluruh waktu di database disimpan dalam UTC. Waktu lokal pengguna disimpan
    terpisah di kolom ``timezone``. Ini menghindari kebingungan saat pengguna
    pindah zona waktu atau saat pergantian hari.
    """
    return datetime.now(UTC)


class TimestampMixin:
    """Kolom ``created_at`` dan ``updated_at`` untuk tabel yang membutuhkannya."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

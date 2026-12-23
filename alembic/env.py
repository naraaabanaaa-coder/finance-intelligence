"""Lingkungan Alembic.

Berkas ini menghubungkan Alembic dengan model aplikasi. Alamat database dibaca
dari konfigurasi (.env), bukan ditulis di alembic.ini, supaya hanya ada satu
sumber kebenaran.
"""

from __future__ import annotations

from logging.config import fileConfig

from sqlalchemy import Engine

from alembic import context
from app.core.config import get_settings
from app.core.database import create_db_engine
from app.models import Base  # noqa: F401  (mengimpor Base sekaligus semua model)

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Metadata inilah yang dibandingkan Alembic dengan bentuk database yang
# sebenarnya, untuk membuat migrasi otomatis.
target_metadata = Base.metadata


def get_url() -> str:
    """Alamat database, dari konfigurasi aplikasi.

    Untuk migrasi di Neon, prioritaskan koneksi langsung (unpooled) bila
    ``DATABASE_URL_UNPOOLED`` tersedia agar DDL tidak melewati PgBouncer.
    """
    settings = get_settings()
    return settings.database_url_unpooled or settings.database_url


def run_migrations_offline() -> None:
    """Jalankan migrasi tanpa menyambung ke database (mode offline).

    Menghasilkan perintah SQL saja, berguna untuk ditinjau sebelum dijalankan
    di database penting.
    """
    context.configure(
        url=get_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
        render_as_batch=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Jalankan migrasi dengan menyambung ke database (mode biasa)."""
    connectable: Engine = create_db_engine(get_url())

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            compare_server_default=True,
            # render_as_batch membuat Alembic memakai cara "salin tabel" saat
            # mengubah kolom. SQLite tidak mendukung ALTER TABLE secara lengkap,
            # jadi tanpa ini perubahan kolom akan gagal di SQLite.
            render_as_batch=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()

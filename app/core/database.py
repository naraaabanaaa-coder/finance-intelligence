"""Sambungan database.

Aturan proyek: hanya lapisan repositori (``app/repositories/``) yang boleh
memakai modul ini untuk menulis ke database. Lapisan API dan lapisan layanan
tidak boleh menyentuh database secara langsung.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.models.base import Base


def _ensure_sqlite_folder(database_url: str) -> None:
    """Buat folder database SQLite kalau belum ada.

    Tanpa ini, ``sqlite:///./data/finance.db`` gagal karena folder ``data``
    belum tentu ada.
    """
    if not database_url.startswith("sqlite"):
        return

    # Bentuk yang didukung: sqlite:///./data/finance.db
    _, _, raw_path = database_url.partition("///")
    if not raw_path or raw_path == ":memory:":
        return

    path = Path(raw_path)
    if path.parent and str(path.parent) not in {"", "."}:
        path.parent.mkdir(parents=True, exist_ok=True)


def normalize_database_url(database_url: str) -> str:
    """Sesuaikan URL PostgreSQL dari Neon/Render agar memakai driver psycopg v3."""
    if database_url.startswith("postgres://"):
        return "postgresql+psycopg://" + database_url.removeprefix("postgres://")
    if database_url.startswith("postgresql://"):
        return "postgresql+psycopg://" + database_url.removeprefix("postgresql://")
    return database_url


def create_db_engine(database_url: str | None = None) -> Engine:
    """Buat mesin database (engine).

    ``Engine`` adalah objek yang menjaga sambungan ke database. Dibuat sekali
    per aplikasi, bukan per permintaan.
    """
    url = normalize_database_url(database_url or get_settings().database_url)
    _ensure_sqlite_folder(url)

    connect_args: dict[str, object] = {}
    if url.startswith("sqlite"):
        # SQLite hanya dipakai satu utas pada satu waktu secara bawaan.
        # FastAPI melayani permintaan dari beberapa utas, jadi batasan ini
        # harus dimatikan supaya tidak muncul error "database is locked".
        connect_args["check_same_thread"] = False
    elif url.startswith("postgresql+psycopg://") and "-pooler" in url:
        # PgBouncer Neon mode transaksi tidak mendukung prepared statement lintas sesi.
        connect_args["prepare_threshold"] = None

    engine = create_engine(url, connect_args=connect_args, future=True)

    if url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection: object, _record: object) -> None:
            """Nyalakan penegakan kunci asing di SQLite.

            SQLite mematikan penegakan kunci asing secara bawaan. Kalau tidak
            dinyalakan, data bisa rusak tanpa peringatan.
            """
            cursor = dbapi_connection.cursor()  # type: ignore[attr-defined]
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


engine = create_db_engine()

# Pabrik pembuat sesi. Satu sesi dipakai untuk satu permintaan HTTP.
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)


def get_session() -> Iterator[Session]:
    """Ketergantungan FastAPI yang memberi satu sesi database per permintaan.

    Sesi selalu ditutup setelah permintaan selesai, walaupun terjadi error.
    """
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


__all__ = ["Base", "SessionLocal", "create_db_engine", "engine", "get_session"]

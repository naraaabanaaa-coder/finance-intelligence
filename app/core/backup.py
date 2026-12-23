"""Utilitas cadangan dan pemulihan database SQLite (Tahap 17).

Menutup risiko R15 (kehilangan database tanpa cadangan) menggunakan API
backup resmi Python ``sqlite3.Connection.backup`` yang aman meski database
sedang aktif.
"""

from __future__ import annotations

import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path


def _extract_sqlite_path(database_url: str) -> Path:
    """Ubah ``sqlite:///./data/finance.db`` menjadi objek ``Path``."""
    if not database_url.startswith("sqlite"):
        raise ValueError("Cadangan otomatis berkas ini khusus untuk database SQLite.")
    _, _, raw = database_url.partition("///")
    if not raw or raw == ":memory:":
        raise ValueError("Database memori tidak dapat dicadangkan ke berkas.")
    return Path(raw)


def backup_sqlite_database(
    source_path: Path,
    backup_dir: Path,
    *,
    prefix: str = "finance-backup",
    keep_latest: int = 10,
) -> Path:
    """Buat salinan cadangan SQLite yang konsisten ke ``backup_dir``.

    Juga membersihkan cadangan lama di luar ``keep_latest``.
    """
    if not source_path.exists():
        raise FileNotFoundError(f"Berkas database tidak ditemukan: {source_path}")

    backup_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    destination = backup_dir / f"{prefix}-{timestamp}.db"

    with (
        sqlite3.connect(source_path) as src_conn,
        sqlite3.connect(destination) as dst_conn,
    ):
        src_conn.backup(dst_conn)

    if keep_latest > 0:
        existing = sorted(
            backup_dir.glob(f"{prefix}-*.db"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        for old in existing[keep_latest:]:
            old.unlink(missing_ok=True)

    return destination


def restore_sqlite_database(backup_path: Path, target_path: Path) -> Path:
    """Pulihkan berkas database SQLite dari cadangan."""
    if not backup_path.exists():
        raise FileNotFoundError(f"Berkas cadangan tidak ditemukan: {backup_path}")
    target_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(backup_path, target_path)
    return target_path


def backup_from_url(
    database_url: str,
    backup_dir: Path,
    *,
    keep_latest: int = 10,
) -> Path:
    """Buat cadangan langsung dari nilai ``DATABASE_URL``."""
    return backup_sqlite_database(
        _extract_sqlite_path(database_url),
        backup_dir,
        keep_latest=keep_latest,
    )


__all__ = [
    "backup_from_url",
    "backup_sqlite_database",
    "restore_sqlite_database",
]

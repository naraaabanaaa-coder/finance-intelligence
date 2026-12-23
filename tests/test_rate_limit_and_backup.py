"""Tes pembatasan laju, penguncian login, dan cadangan SQLite (Tahap 17)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from app.core.backup import backup_sqlite_database, restore_sqlite_database
from app.core.rate_limit import LoginLockoutTracker, SlidingWindowRateLimiter


def test_rate_limiter_membatasi_dan_mereset_setelah_jendela() -> None:
    limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=10.0)
    assert limiter.allow("u1", now=0.0) == (True, 0)
    assert limiter.allow("u1", now=1.0) == (True, 0)
    allowed, retry = limiter.allow("u1", now=2.0)
    assert allowed is False
    assert retry >= 1
    # Setelah jendela berlalu, permintaan diizinkan kembali.
    assert limiter.allow("u1", now=11.0) == (True, 0)


def test_login_lockout_setelah_gagal_berulang() -> None:
    tracker = LoginLockoutTracker(max_failures=3, lockout_seconds=60.0)
    assert tracker.is_locked("budi@contoh.com", now=0.0) == (False, 0)
    assert tracker.record_failure("budi@contoh.com", now=1.0) is False
    assert tracker.record_failure("budi@contoh.com", now=2.0) is False
    assert tracker.record_failure("budi@contoh.com", now=3.0) is True
    locked, remaining = tracker.is_locked("budi@contoh.com", now=10.0)
    assert locked is True
    assert remaining >= 1
    # Setelah masa kunci habis, akses kembali dibuka.
    assert tracker.is_locked("budi@contoh.com", now=64.0) == (False, 0)


def test_backup_dan_restore_sqlite(tmp_path: Path) -> None:
    src = tmp_path / "source.db"
    backup_dir = tmp_path / "backups"
    restored = tmp_path / "restored.db"

    with sqlite3.connect(src) as conn:
        conn.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT)")
        conn.execute("INSERT INTO items (name) VALUES ('Bakso')")
        conn.commit()

    backup_file = backup_sqlite_database(src, backup_dir, keep_latest=5)
    assert backup_file.exists()

    restore_sqlite_database(backup_file, restored)
    with sqlite3.connect(restored) as conn:
        rows = conn.execute("SELECT name FROM items").fetchall()
    assert rows == [("Bakso",)]

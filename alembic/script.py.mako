"""Templat berkas migrasi Alembic."""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# pengenal revisi, dipakai oleh Alembic
revision: str = ${repr(up_revision)}
down_revision: str | None = ${repr(down_revision)}
branch_labels: str | Sequence[str] | None = ${repr(branch_labels)}
depends_on: str | Sequence[str] | None = ${repr(depends_on)}


def upgrade() -> None:
    """Perubahan yang dijalankan saat naik ke revisi ini."""
    ${upgrades if upgrades else "pass"}


def downgrade() -> None:
    """Perubahan yang dijalankan saat kembali dari revisi ini.

    Wajib diisi. Migrasi yang tidak bisa dibatalkan berbahaya: kalau ada
    kesalahan, tidak ada jalan kembali.
    """
    ${downgrades if downgrades else "pass"}

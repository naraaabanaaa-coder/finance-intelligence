"""Kunci idempotensi pada tabel ``transactions``.

Menambah dua kolom ke tabel ``transactions``:

- ``idempotency_key`` — nilai header ``Idempotency-Key`` yang dipakai
  pengguna. Dengan indeks unik per pengguna, satu kunci hanya bisa menghasilkan
  satu transaksi. Jadi klik ganda di aplikasi tidak membuat dua transaksi.
- ``idempotency_fingerprint`` — sidik jari (hash SHA-256) isi permintaan saat
  kunci dibuat. Kalau kunci yang sama dipakai lagi tapi isinya berbeda, backend
  menolak dengan 409 supaya permintaan yang berbeda tidak tertukar diam-diam.

Kolom ``transactions`` yang lain tidak berubah, jadi transaksi lama tetap utuh.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# pengenal revisi, dipakai oleh Alembic
revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Perubahan yang dijalankan saat naik ke revisi ini."""
    with op.batch_alter_table("transactions", schema=None) as batch_op:
        batch_op.add_column(sa.Column("idempotency_key", sa.String(length=64), nullable=True))
        batch_op.add_column(
            sa.Column("idempotency_fingerprint", sa.String(length=64), nullable=True)
        )
        batch_op.create_index(
            "uq_transactions_user_id_idempotency_key",
            ["user_id", "idempotency_key"],
            unique=True,
        )


def downgrade() -> None:
    """Perubahan yang dijalankan saat kembali dari revisi ini.

    Wajib diisi. Migrasi yang tidak bisa dibatalkan berbahaya: kalau ada
    kesalahan, tidak ada jalan kembali.
    """
    with op.batch_alter_table("transactions", schema=None) as batch_op:
        batch_op.drop_index("uq_transactions_user_id_idempotency_key")
        batch_op.drop_column("idempotency_fingerprint")
        batch_op.drop_column("idempotency_key")

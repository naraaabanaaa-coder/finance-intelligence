"""Bersihkan draf telantar.

Draf yang tidak pernah dikonfirmasi akan menumpuk kalau dibiarkan. Draf yang
sudah tua (default 7 hari) dihapus supaya tidak dikira transaksi pengguna.

Yang **tidak** dihapus: transaksi ``confirmed`` dan ``saved`` — itu sudah
disetujui pengguna.

Jalankan:

    python -m app.cli.cleanup_drafts

Bisa dipakai satu pengguna saja:

    python -m app.cli.cleanup_drafts --user-id <id>

Perintah ini cocok dipakai sebagai cron harian.
"""

from __future__ import annotations

import argparse
from collections.abc import Callable

from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.repositories import user_repository
from app.services import clarification_service

# Pabrik pembuat sesi. Bisa diganti di tes supaya tidak menyentuh database
# sungguhan.
PabrikSesi = Callable[[], Session]


def bersihkan(
    session: Session,
    *,
    user_id: str | None = None,
    hari_tahan: int = clarification_service.HARI_TAHAN_DRAF_DEFAULT,
) -> int:
    """Hapus draf telantar di dalam satu sesi.

    Kalau ``user_id`` kosong, draf **semua** pengguna dibersihkan. Mengembalikan
    jumlah transaksi yang dihapus.
    """
    if user_id is not None:
        return clarification_service.bersihkan_draf_telantar(
            session, user_id=user_id, hari_tahan=hari_tahan
        )

    total = 0
    for pengguna in user_repository.list_users(session):
        total += clarification_service.bersihkan_draf_telantar(
            session, user_id=pengguna.id, hari_tahan=hari_tahan
        )
    return total


def main(argv: list[str] | None = None, *, pabrik_sesi: PabrikSesi = SessionLocal) -> int:
    """Hapus draf telantar, lalu laporkan berapa yang terhapus."""
    parser = argparse.ArgumentParser(
        description="Bersihkan draf transaksi yang tidak pernah dikonfirmasi."
    )
    parser.add_argument(
        "--user-id", default=None, help="Hanya bersihkan draf milik pengguna ini"
    )
    parser.add_argument(
        "--max-days",
        type=int,
        default=clarification_service.HARI_TAHAN_DRAF_DEFAULT,
        help="Umur maksimum draf (hari) yang masih disimpan",
    )
    args = parser.parse_args(argv)

    with pabrik_sesi() as session:
        total = bersihkan(session, user_id=args.user_id, hari_tahan=args.max_days)
        session.commit()

    print(f"{total} draf telantar dihapus.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

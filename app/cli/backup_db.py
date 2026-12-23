"""Perintah baris untuk mencadangkan database SQLite (Tahap 17).

Contoh:
    python -m app.cli.backup_db --output-dir data/backups
"""

from __future__ import annotations

import argparse
from pathlib import Path

from app.core.backup import backup_from_url
from app.core.config import get_settings


def main() -> int:
    parser = argparse.ArgumentParser(description="Buat cadangan database SQLite.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/backups"),
        help="Folder tujuan cadangan (default: data/backups)",
    )
    parser.add_argument(
        "--keep-latest",
        type=int,
        default=10,
        help="Jumlah cadangan terbaru yang dipertahankan (default: 10)",
    )
    args = parser.parse_args()

    settings = get_settings()
    dest = backup_from_url(
        settings.database_url,
        args.output_dir,
        keep_latest=args.keep_latest,
    )
    print(f"Cadangan berhasil dibuat: {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

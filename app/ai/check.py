"""Pemeriksaan manual ekstraksi AI.

Dipakai untuk memeriksa Lapisan AI dengan kunci API sungguhan, tanpa
menyentuh server:

    python -m app.ai.check --text "beli bakso 5000"

Hasilnya ditampilkan apa adanya (JSON) supaya bisa dibandingkan dengan
keluaran tes. Perintah ini **tidak** menyimpan apa pun ke database.

Kalau ``--user-id`` diberikan, daftar kategori diambil dari kategori milik
pengguna itu. Tanpa itu, dipakai kategori bawaan (lihat ``app/seed``).
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from app.ai.client import AIError, GeminiClient
from app.core.config import get_settings
from app.services.extraction_service import validasi_kandidat


@dataclass(frozen=True)
class KategoriSederhana:
    """Kategori sementara untuk pemeriksaan manual."""

    id: str
    name: str
    kind: str


def _kategori_bawaan() -> list[KategoriSederhana]:
    """Kategori bawaan sebagai objek sederhana."""
    from app.seed.categories import DEFAULT_CATEGORIES

    return [
        KategoriSederhana(id=f"bawaan-{item['name']}", name=item["name"], kind=item["kind"])
        for item in DEFAULT_CATEGORIES
    ]


def _kategori_pengguna(user_id: str) -> list[KategoriSederhana]:
    """Kategori milik pengguna dari database."""
    from app.core.database import SessionLocal
    from app.repositories import category_repository

    with SessionLocal() as session:
        kategori = category_repository.list_categories(session, user_id=user_id, limit=200)
        return [KategoriSederhana(id=item.id, name=item.name, kind=item.kind) for item in kategori]


def main(argv: list[str] | None = None) -> int:
    """Jalankan satu pemeriksaan ekstraksi."""
    parser = argparse.ArgumentParser(description="Periksa ekstraksi teks dengan Gemini.")
    parser.add_argument("--text", required=True, help="Teks transaksi, misalnya 'beli bakso 5000'")
    parser.add_argument("--user-id", default=None, help="Id pengguna (opsional)")
    parser.add_argument(
        "--timezone", default=None, help="Zona waktu pengguna (default dari konfigurasi)"
    )
    parser.add_argument("--today", default=None, help="Tanggal hari ini, format YYYY-MM-DD")
    args = parser.parse_args(argv)

    settings = get_settings()
    zona = args.timezone or settings.app_timezone
    today = date.fromisoformat(args.today) if args.today else datetime.now(ZoneInfo(zona)).date()

    kategori = _kategori_pengguna(args.user_id) if args.user_id else _kategori_bawaan()
    if not kategori:
        print("Tidak ada kategori yang bisa dipakai.", file=sys.stderr)
        return 2

    client = GeminiClient(
        api_key=settings.gemini_api_key,
        model=settings.gemini_model,
        timeout_seconds=settings.llm_timeout_seconds,
    )

    if not client.is_enabled():
        print(
            "GEMINI_API_KEY belum diisi di .env, jadi AI tidak bisa dipanggil.",
            file=sys.stderr,
        )
        return 2

    try:
        kandidat = client.extract_transaction(
            text=args.text,
            categories=[{"id": item.id, "name": item.name, "kind": item.kind} for item in kategori],
            today=today,
            timezone=zona,
        )
    except AIError as exc:
        print(f"AI gagal: {exc.message}", file=sys.stderr)
        return 1

    hasil = validasi_kandidat(
        kandidat,
        kategori=kategori,
        today=today,
        timezone=zona,
    )

    keluaran: dict[str, Any] = {
        "text": args.text,
        "model": client.model,
        "raw_ai": hasil.raw_ai,
        "status": hasil.status,
        "candidate": (
            {
                "type": hasil.candidate.type,
                "amount_minor": hasil.candidate.amount_minor,
                "amount_text": hasil.candidate.amount_text,
                "category_id": hasil.candidate.category_id,
                "category_name": hasil.candidate.category_name,
                "occurred_at": (
                    hasil.candidate.occurred_at.isoformat()
                    if hasil.candidate.occurred_at is not None
                    else None
                ),
                "merchant": hasil.candidate.merchant,
                "description": hasil.candidate.description,
                "confidence": hasil.candidate.confidence,
            }
            if hasil.candidate is not None
            else None
        ),
        "questions": [{"field": item.field, "question": item.question} for item in hasil.questions],
        "message": hasil.message,
    }
    print(json.dumps(keluaran, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":  # pragma: no cover - dijalankan manual
    raise SystemExit(main())


__all__ = ["main"]

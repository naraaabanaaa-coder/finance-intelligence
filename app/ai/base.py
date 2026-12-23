"""Kontrak klien AI yang dipakai seluruh aplikasi.

Tiga penyedia — Gemini, Claude, dan ChatGPT — memakai antarmuka yang sama.
Modul ini hanya berisi **bentuk** antarmuka itu (seperti ``Protocol`` di
``app/services/extraction_service.py``), tanpa implementasi apa pun.

Dengan begitu lapisan service tidak perlu tahu penyedia mana yang sedang
dipakai, dan tes bisa memakai objek tiruan tanpa memanggil layanan sungguhan.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Any, Protocol, runtime_checkable

from app.ai.schemas import ExtractionCandidate


@runtime_checkable
class AIClient(Protocol):
    """Yang perlu dari klien AI.

    Dipakai supaya lapisan di atas tidak perlu tahu penyedia apa yang
    dipakai, dan supaya tes bisa memakai objek tiruan.
    """

    provider_id: str

    #: Kunci API yang dipakai klien ini.
    #:
    #: #: Ini sengaja bagian dari kontrak: lapisan di atas butuh membacanya
    #: untuk memakai kunci yang sama pada layanan lain (misalnya transkripsi
    #: suara lewat Gemini). Kunci tidak pernah ditulis ke log.
    api_key: str

    #: Model yang sedang dipakai.
    model: str

    def is_enabled(self) -> bool:
        """True kalau ada kunci API yang bisa dipakai."""
        ...

    def extract_transaction(
        self,
        *,
        text: str,
        categories: Sequence[dict[str, Any]],
        today: date,
        timezone: str,
    ) -> ExtractionCandidate:
        """Ubah teks bebas menjadi kandidat transaksi (mentah, belum divalidasi)."""
        ...

    def summarize(self, *, facts: str, period_label: str) -> str:
        """Buat ringkasan naratif dari angka yang sudah dihitung kode."""
        ...


__all__ = ["AIClient"]

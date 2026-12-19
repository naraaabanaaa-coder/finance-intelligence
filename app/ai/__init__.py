"""Lapisan AI: pemanggilan Gemini dan bentuk kandidat hasil ekstraksi.

Aturan proyek yang berlaku di sini:

- AI hanya mengubah teks menjadi **kandidat**. Kandidat ini belum dipercaya.
- Validasi dan penyimpanan ada di ``app/services/extraction_service.py`` dan
  ``app/services/transaction_service.py`` — bukan di sini.
- Tidak ada satu pun angka uang yang diambil dari keluaran AI. Jumlah selalu
  dikembalikan AI sebagai **teks** (misal ``"5rb"``), lalu di-parse oleh kode
  di ``app/services/money_parser.py``.
"""

from app.ai.client import (
    AIAuthError,
    AIError,
    AIInvalidOutputError,
    AIQuotaError,
    AIRequestRejected,
    AIUnavailableError,
    GeminiClient,
)

__all__ = [
    "AIAuthError",
    "AIError",
    "AIInvalidOutputError",
    "AIQuotaError",
    "AIRequestRejected",
    "AIUnavailableError",
    "GeminiClient",
]

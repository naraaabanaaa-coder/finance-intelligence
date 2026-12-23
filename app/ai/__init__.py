"""Lapisan AI: memanggil penyedia AI dan membentuk hasil ekstraksi.

Ada tiga penyedia yang bisa dipilih pengguna di pengaturan aplikasi:

- ``gemini``  — Google Gemini (``app.ai.client``);
- ``claude``  — Anthropic Claude (``app.ai.claude_client``);
- ``openai``  — ChatGPT / OpenAI (``app.ai.openai_client``).

``app.ai.registry`` adalah satu-satunya tempat yang tahu daftar penyedia dan
cara membuat kliennya.

Aturan proyek yang berlaku di sini:

- AI hanya mengubah teks menjadi **kandidat**. Kandidat ini belum dipercaya.
- Validasi dan penyimpanan ada di ``app/services/extraction_service.py`` dan
  ``app/services/transaction_service.py`` — bukan di sini.
- Tidak ada satu pun angka uang yang diambil dari keluaran AI. Jumlah selalu
  dikembalikan AI sebagai **teks** (misal ``"5rb"``), lalu di-parse oleh kode
  di ``app/services/money_parser.py``.
- Kunci API tidak pernah ditulis ke log dan tidak pernah disimpan di server.
"""

from app.ai.claude_client import ClaudeClient
from app.ai.client import GeminiClient
from app.ai.errors import (
    AIAuthError,
    AIError,
    AIInvalidOutputError,
    AIQuotaError,
    AIRequestRejected,
    AIUnavailableError,
)
from app.ai.openai_client import OpenAIClient
from app.ai.registry import (
    DEFAULT_PROVIDER,
    PROVIDER_CLAUDE,
    PROVIDER_GEMINI,
    PROVIDER_OPENAI,
    PROVIDERS,
    ProviderSpec,
    build_client,
    daftar_provider,
    provider_valid,
)

__all__ = [
    "AIAuthError",
    "AIError",
    "AIInvalidOutputError",
    "AIQuotaError",
    "AIRequestRejected",
    "AIUnavailableError",
    "DEFAULT_PROVIDER",
    "PROVIDERS",
    "PROVIDER_CLAUDE",
    "PROVIDER_GEMINI",
    "PROVIDER_OPENAI",
    "ClaudeClient",
    "GeminiClient",
    "OpenAIClient",
    "ProviderSpec",
    "build_client",
    "daftar_provider",
    "provider_valid",
]

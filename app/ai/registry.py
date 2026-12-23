"""Daftar penyedia AI yang bisa dipilih pengguna.

Pengguna aplikasi memilih salah satu penyedia di pengaturan, lalu memasukkan
kuncinya sendiri. Modul ini adalah satu-satunya tempat yang tahu:

- penyedia apa saja yang tersedia;
- model bawaan tiap penyedia;
- cara membuat klien untuk penyedia tersebut.

Kunci API **tidak pernah** disimpan di sini. Modul ini hanya menerima kunci
yang sudah ada di tangan pemanggil, lalu membuat klien sementara.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.ai.claude_client import ClaudeClient
from app.ai.client import GeminiClient
from app.ai.openai_client import OpenAIClient

# Id penyedia yang dikenal.
PROVIDER_GEMINI = "gemini"
PROVIDER_CLAUDE = "claude"
PROVIDER_OPENAI = "openai"


@dataclass(frozen=True)
class ProviderSpec:
    """Keterangan satu penyedia AI yang tampil di pengaturan aplikasi."""

    id: str
    label: str
    default_model: str
    key_url: str
    key_hint: str


PROVIDERS: dict[str, ProviderSpec] = {
    PROVIDER_GEMINI: ProviderSpec(
        id=PROVIDER_GEMINI,
        label="Google Gemini",
        default_model="gemini-3.1-flash-lite",
        key_url="https://aistudio.google.com/apikey",
        key_hint="Salin kunci dari Google AI Studio.",
    ),
    PROVIDER_CLAUDE: ProviderSpec(
        id=PROVIDER_CLAUDE,
        label="Claude (Anthropic)",
        default_model="claude-sonnet-4-5",
        key_url="https://console.anthropic.com/settings/keys",
        key_hint="Salin kunci dari halaman Anthropic Console.",
    ),
    PROVIDER_OPENAI: ProviderSpec(
        id=PROVIDER_OPENAI,
        label="ChatGPT (OpenAI)",
        default_model="gpt-4o-mini",
        key_url="https://platform.openai.com/api-keys",
        key_hint="Salin kunci dari dashboard API OpenAI.",
    ),
}

# Provider yang dipakai kalau pengguna belum memilih apa pun.
DEFAULT_PROVIDER = PROVIDER_GEMINI


def daftar_provider() -> list[ProviderSpec]:
    """Semua penyedia yang bisa dipilih, dalam urutan tampil di aplikasi."""
    return list(PROVIDERS.values())


def provider_valid(provider_id: str) -> bool:
    """True kalau id penyedia dikenal."""
    return provider_id.strip().lower() in PROVIDERS


def build_client(
    provider_id: str,
    api_key: str,
    *,
    model: str | None = None,
    timeout_seconds: float = 15.0,
    transport: Any | None = None,
) -> GeminiClient | ClaudeClient | OpenAIClient:
    """Buat klien AI untuk satu penyedia.

    Id penyedia yang tidak dikenal dianggap ``gemini`` — supaya permintaan
    yang agak rusak tidak membuat aplikasi mati, tapi tetap memakai default
    yang memang paling mungkin benar.
    """
    kunci = provider_id.strip().lower()
    if kunci not in PROVIDERS:
        kunci = DEFAULT_PROVIDER

    model_terpilih = (model or "").strip() or PROVIDERS[kunci].default_model

    if kunci == PROVIDER_CLAUDE:
        return ClaudeClient(
            api_key=api_key,
            model=model_terpilih,
            timeout_seconds=timeout_seconds,
            transport=transport,
        )
    if kunci == PROVIDER_OPENAI:
        return OpenAIClient(
            api_key=api_key,
            model=model_terpilih,
            timeout_seconds=timeout_seconds,
            transport=transport,
        )
    return GeminiClient(
        api_key=api_key,
        model=model_terpilih,
        timeout_seconds=timeout_seconds,
        transport=transport,
    )


__all__ = [
    "DEFAULT_PROVIDER",
    "PROVIDERS",
    "PROVIDER_CLAUDE",
    "PROVIDER_GEMINI",
    "PROVIDER_OPENAI",
    "ProviderSpec",
    "build_client",
    "daftar_provider",
    "provider_valid",
]

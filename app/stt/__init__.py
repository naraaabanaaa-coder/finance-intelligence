"""Speech-to-text (STT) — ubah suara menjadi teks.

Paket ini berisi pembungkus untuk dua penyedia:

- ``whisper_local`` — faster-whisper, berjalan lokal (default, offline);
- ``gemini_stt`` — Gemini, online dan opsional.

Aturan yang berlaku di semua penyedia:

- audio **tidak pernah** disimpan ke database;
- teks hasil transkripsi selalu dikembalikan apa adanya untuk dikoreksi
  pengguna;
- kegagalan dibungkus menjadi ``STTError`` dengan pesan bahasa Indonesia.
"""

from __future__ import annotations

from app.core.config import Settings, get_settings
from app.stt.base import SpeechToText, STTError, TranscriptionResult
from app.stt.gemini_stt import GeminiSTT
from app.stt.whisper_local import LocalWhisperSTT, muat_model, reset_cache_model

# Nama penyedia yang dikenal.
PROVIDER_LOCAL = "local"
PROVIDER_GEMINI = "gemini"


def buat_stt(settings: Settings | None = None) -> SpeechToText:
    """Buat penyedia STT sesuai konfigurasi aplikasi.

    Default-nya adalah mode lokal. Mode Gemini hanya dipakai kalau diminta
    lewat ``STT_PROVIDER=gemini``.
    """
    konfigurasi = settings or get_settings()
    penyedia = (konfigurasi.stt_provider or PROVIDER_LOCAL).strip().lower()

    if penyedia == PROVIDER_LOCAL:
        return LocalWhisperSTT(
            model_size=konfigurasi.stt_model,
            language=konfigurasi.stt_language,
            device=konfigurasi.stt_device,
            compute_type=konfigurasi.stt_compute_type,
        )

    if penyedia == PROVIDER_GEMINI:
        return GeminiSTT(
            api_key=konfigurasi.gemini_api_key,
            model=konfigurasi.gemini_model,
            timeout_seconds=konfigurasi.stt_timeout_seconds,
        )

    raise STTError(
        f"Penyedia suara '{penyedia}' tidak dikenal. "
        "Pilihan yang tersedia: local (faster-whisper) atau gemini.",
        status_code=503,
    )


__all__ = [
    "PROVIDER_GEMINI",
    "PROVIDER_LOCAL",
    "GeminiSTT",
    "LocalWhisperSTT",
    "STTError",
    "SpeechToText",
    "TranscriptionResult",
    "buat_stt",
    "muat_model",
    "reset_cache_model",
]

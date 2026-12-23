"""Transkripsi suara lewat Gemini (opsional).

Penyedia ini **tidak** dipakai secara bawaan. Mode lokal (faster-whisper)
adalah default karena berjalan offline dan tidak mengirim apa pun ke luar
perangkat.

Kalau mode Gemini dipakai, berkasnya diunggah ke layanan Google. Aplikasi
harus memberi tahu pengguna bahwa berkasnya keluar dari perangkat — itu
kewajiban dari prinsip privasi proyek ini, bukan pilihan teknis.

Hasil transkripsi tetap dikembalikan apa adanya untuk dikoreksi pengguna.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import httpx

from app.core.errors import ErrorCode
from app.stt.base import STTError, TranscriptionResult

# Alamat API berkas dan generasi konten Gemini.
URL_UPLOAD = "https://generativelanguage.googleapis.com/upload/v1beta/files"
URL_GENERATE = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

# Instruksi transkripsi. Fokusnya: apa adanya, termasuk angka yang salah
# dengar. Koreksi dikerjakan pengguna, bukan model.
PROMPT_TRANSKRIPSI = (
    "Transkripsikan audio ini apa adanya dalam bahasa yang terdengar. "
    "Jangan merapikan, jangan menebak angka yang tidak jelas, dan jangan "
    "menambah kata yang tidak ada. Balas hanya teks transkripsinya."
)


_AUDIO_MIME_TYPES: dict[str, str] = {
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
    ".ogg": "audio/ogg",
    ".oga": "audio/ogg",
    ".opus": "audio/opus",
    ".webm": "audio/webm",
    ".flac": "audio/flac",
}


def _mime_type_for(filename: str) -> str:
    """Tentukan MIME type audio berdasarkan ekstensi berkas."""
    return _AUDIO_MIME_TYPES.get(Path(filename).suffix.lower(), "application/octet-stream")


class GeminiSTT:
    """Penyedia STT online lewat Gemini."""

    provider = "gemini"

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "gemini-3.1-flash-lite",
        timeout_seconds: float = 60.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.timeout_seconds = timeout_seconds
        self._transport = transport

    def transcribe(self, audio: bytes, *, filename: str = "rekaman.wav") -> TranscriptionResult:
        """Unggah audio ke Gemini lalu minta transkripsinya.

        Kegagalan apa pun diterjemahkan menjadi ``STTError`` dengan pesan
        bahasa Indonesia — server tidak boleh berhenti karena satu berkas
        bermasalah.
        """
        if not audio:
            raise STTError("Berkas audio kosong.")

        if not self.api_key.strip():
            raise STTError(
                "GEMINI_API_KEY belum diisi, jadi mode suara online belum bisa dipakai. "
                "Mohon isi kuncinya atau pakai mode lokal.",
                code=ErrorCode.AI_UNAVAILABLE,
                status_code=503,
            )

        nama = filename or "rekaman.wav"
        mime_type = _mime_type_for(nama)
        try:
            with httpx.Client(timeout=self.timeout_seconds, transport=self._transport) as klien:
                file_uri = self._unggah(klien, audio, mime_type=mime_type)
                hasil = self._minta_transkripsi(klien, file_uri, mime_type=mime_type)
        except STTError:
            raise
        except httpx.HTTPError as exc:
            raise STTError(
                "Layanan suara online sedang tidak bisa dihubungi. "
                "Mohon coba lagi, atau pakai mode lokal.",
                code=ErrorCode.AI_UNAVAILABLE,
                status_code=503,
            ) from exc

        return TranscriptionResult(
            text=hasil,
            provider=self.provider,
            model=self.model,
            language="id",
        )

    def _unggah(self, klien: httpx.Client, audio: bytes, *, mime_type: str) -> str:
        """Unggah berkas audio biner mentah dan kembalikan URI lengkapnya."""
        headers = {
            "X-Goog-Api-Key": self.api_key,
            "Content-Type": mime_type,
        }
        params = {"uploadType": "media"}

        respons = klien.post(URL_UPLOAD, params=params, headers=headers, content=audio)
        if respons.status_code >= 400:
            raise STTError(
                "Berkas audio tidak bisa diunggah ke layanan suara online. "
                "Mohon coba lagi atau pakai mode lokal.",
                code=ErrorCode.AI_UNAVAILABLE,
                status_code=503,
            )

        data = respons.json()
        file_uri = str(((data.get("file") or {}).get("uri")) or "").strip()
        if not file_uri:
            raise STTError(
                "Layanan suara online tidak mengembalikan berkas. "
                "Mohon coba lagi atau pakai mode lokal.",
                code=ErrorCode.AI_UNAVAILABLE,
                status_code=503,
            )
        return file_uri

    def _minta_transkripsi(self, klien: httpx.Client, file_uri: str, *, mime_type: str) -> str:
        """Minta transkripsi isi berkas yang sudah diunggah."""
        headers = {"X-Goog-Api-Key": self.api_key}
        muatan: dict[str, Any] = {
            "contents": [
                {
                    "parts": [
                        {"text": PROMPT_TRANSKRIPSI},
                        {"file_data": {"mime_type": mime_type, "file_uri": file_uri}},
                    ]
                }
            ]
        }

        respons = klien.post(
            URL_GENERATE.format(model=self.model),
            headers=headers,
            json=muatan,
        )
        if respons.status_code >= 400:
            raise STTError(
                "Layanan suara online sedang tidak bisa dipakai. "
                "Mohon coba lagi, atau pakai mode lokal.",
                code=ErrorCode.AI_UNAVAILABLE,
                status_code=503,
            )

        try:
            data = respons.json()
            bagian = data["candidates"][0]["content"]["parts"]
            teks = "".join(item.get("text", "") for item in bagian).strip()
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
            raise STTError(
                "Jawaban layanan suara online tidak bisa dibaca. "
                "Mohon coba lagi, atau pakai mode lokal.",
                code=ErrorCode.AI_UNAVAILABLE,
                status_code=503,
            ) from exc

        return teks


def tunggu_siap(klien: httpx.Client, id_berkas: str, *, maksimal: int = 60) -> None:
    """Tunggu sampai berkas selesai diproses oleh layanan.

    Gemini butuh beberapa detik memproses berkas yang baru diunggah. Modul ini
    sengaja **tidak** dipakai di alur default supaya transkripsi online tidak
    menambah latensi; ini dipakai kalau alurnya butuh berkas yang siap.
    """
    headers = {"X-Goog-Api-Key": klien.headers.get("X-Goog-Api-Key", "")}
    url = (
        id_berkas
        if id_berkas.startswith("https://")
        else f"https://generativelanguage.googleapis.com/v1beta/{id_berkas.lstrip('/')}"
    )
    for _ in range(maksimal):
        respons = klien.get(url, headers=headers)
        if respons.status_code >= 400:
            return
        data = respons.json()
        keadaan = ((data.get("file") or {}).get("state")) or ""
        if keadaan in {"ACTIVE", "FAILED", "STATE_UNSPECIFIED"}:
            return
        time.sleep(1)


__all__ = ["GeminiSTT", "PROMPT_TRANSKRIPSI"]

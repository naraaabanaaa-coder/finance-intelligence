"""Bentuk data untuk transkripsi suara.

Bentuk jawaban ini sengaja **tidak** memuat transaksi apa pun. Hasil
transkripsi hanya teks — pengguna yang memutuskan apa yang terjadi
selainnya.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class TranscriptionResponse(BaseModel):
    """Jawaban endpoint ``POST /transactions/transcribe``."""

    text: str = Field(description="Hasil transkripsi apa adanya, untuk dikoreksi pengguna")
    provider: str = Field(description="Penyedia yang dipakai: local atau gemini")
    model: str = Field(description="Model yang dipakai")
    language: str = Field(description="Bahasa yang dikenali model")
    duration_seconds: float | None = Field(default=None, description="Durasi rekaman, dalam detik")
    filename: str = Field(description="Nama berkas yang dikirim")
    saved: bool = Field(
        default=False,
        description="Selalu false: transkripsi tidak pernah langsung disimpan sebagai transaksi",
    )
    message: str = Field(description="Kabar singkat: teks hasil transkripsi harus diperiksa dulu")


__all__ = ["TranscriptionResponse"]

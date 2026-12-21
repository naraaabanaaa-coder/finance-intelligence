"""Bentuk dasar untuk speech-to-text (STT).

Modul ini **tidak** memanggil model apa pun. Isinya cuma:

- ``TranscriptionResult`` — hasil transkripsi apa adanya;
- ``STTError`` — kegagalan yang pesannya aman untuk pengguna;
- ``SpeechToText`` — protokol yang harus dipenuhi tiap penyedia.

Prinsip proyek yang berlaku di sini: **STT hanya mengubah suara menjadi teks.**
Teks yang dihasilkan selalu dikembalikan ke pengguna untuk dikoreksi sebelum
diproses lebih lanjut. Tidak ada angka yang ditebak, dan tidak ada transaksi
yang disimpan oleh modul ini.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from app.core.errors import ErrorCode


@dataclass(frozen=True)
class TranscriptionResult:
    """Hasil transkripsi satu berkas audio.

    ``text`` adalah hasil apa adanya dari model — **tanpa** dirapikan, tanpa
    ditebak. Aplikasi menampilkannya ke pengguna supaya bisa dikoreksi.
    """

    text: str
    provider: str
    model: str
    language: str
    duration_seconds: float | None = None

    @property
    def is_empty(self) -> bool:
        """True kalau tidak ada suara yang bisa dikenali."""
        return not self.text.strip()


class STTError(Exception):
    """Kegagalan transkripsi, dengan pesan aman untuk pengguna."""

    def __init__(
        self,
        message: str,
        *,
        code: ErrorCode = ErrorCode.VALIDATION_ERROR,
        status_code: int = 422,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code


@runtime_checkable
class SpeechToText(Protocol):
    """Yang harus bisa dilakukan sebuah penyedia STT."""

    provider: str

    def transcribe(self, audio: bytes, *, filename: str) -> TranscriptionResult:
        """Ubah isi berkas audio menjadi teks.

        ``audio`` adalah isi berkas apa adanya. Penyedia yang tidak bisa
        membacanya harus melempar ``STTError`` dengan pesan bahasa Indonesia.
        """
        ...


__all__ = [
    "STTError",
    "SpeechToText",
    "TranscriptionResult",
]

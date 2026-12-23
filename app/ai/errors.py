"""Kegagalan AI.

Error ini dipisah dari ``app.ai.client`` supaya semua penyedia AI — Gemini,
Claude, dan ChatGPT (OpenAI) — memakai satu daftar error yang sama. Lapisan di
atas hanya perlu membedakan "AI mati" dari "kunci salah" dari "keluarannya
rusak".

Aturan yang berlaku untuk semua subclass:

- pesannya aman untuk ditampilkan ke pengguna (bahasa Indonesia);
- tidak pernah memuat kunci API atau isi transaksi;
- kegagalan AI **tidak pernah** dijadikan error 500 di luar lapisan ini.
"""

from __future__ import annotations


class AIError(Exception):
    """Kegagalan umum saat memanggil AI.

    Pesannya aman untuk ditampilkan ke pengguna.
    """

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class AIAuthError(AIError):
    """Kunci API ditolak (salah, sudah dicabut, atau belum diisi)."""


class AIQuotaError(AIError):
    """Kuota pemakaian habis atau permintaan dibatasi provider."""


class AIUnavailableError(AIError):
    """AI tidak bisa dihubungi (jaringan, layanan mati, model tak ada)."""


class AIInvalidOutputError(AIError):
    """AI menjawab, tapi jawabannya tidak bisa dipakai."""


class AIRequestRejected(AIUnavailableError):
    """Permintaannya ditolak API (misalnya skema keluaran tidak didukung).

    Berkaitan dengan ``AIUnavailableError`` supaya lapisan di atas tetap
    memperlakukannya sebagai "AI tidak bisa dipakai", tapi pemanggil boleh
    mencoba bentuk permintaan yang lebih sederhana.
    """


__all__ = [
    "AIAuthError",
    "AIError",
    "AIInvalidOutputError",
    "AIQuotaError",
    "AIRequestRejected",
    "AIUnavailableError",
]

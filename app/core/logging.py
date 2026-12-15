"""Logging aplikasi.

Log ditulis ke keluaran standar (stdout) dalam bentuk JSON sederhana supaya
mudah dibaca manusia dan mudah diproses alat lain.

Aturan proyek: log TIDAK PERNAH memuat kata sandi, token, kunci API, atau isi
transaksi. Gunakan ``redact()`` sebelum menulis nilai yang mungkin sensitif.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any

# Nama field yang isinya tidak boleh pernah masuk log.
_SENSITIVE_KEYS = frozenset(
    {
        "password",
        "password_hash",
        "new_password",
        "old_password",
        "token",
        "access_token",
        "refresh_token",
        "secret",
        "secret_key",
        "api_key",
        "gemini_api_key",
        "authorization",
    }
)

_REDACTED = "[disunting]"


def redact(data: dict[str, Any]) -> dict[str, Any]:
    """Kembalikan salinan ``data`` dengan nilai sensitif diganti penanda.

    Dipakai sebelum menulis apa pun ke log. Fungsi ini sengaja tidak menyentuh
    kamus bersarang supaya tetap sederhana dan mudah diprediksi.
    """
    return {
        key: (_REDACTED if key.lower() in _SENSITIVE_KEYS else value) for key, value in data.items()
    }


class JsonFormatter(logging.Formatter):
    """Format log sebagai satu baris JSON per catatan."""

    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, Any] = {
            "waktu": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "tingkat": record.levelname,
            "pesan": record.getMessage(),
            "logger": record.name,
        }

        # Field tambahan yang dikirim lewat `extra=...` ikut ditulis,
        # setelah disaring dari nilai sensitif.
        extra = {
            key: value
            for key, value in record.__dict__.items()
            if key not in logging.LogRecord.__dict__
            and not key.startswith("_")
            and key
            not in {
                "name",
                "msg",
                "args",
                "levelname",
                "levelno",
                "pathname",
                "filename",
                "module",
                "exc_info",
                "exc_text",
                "stack_info",
                "lineno",
                "funcName",
                "created",
                "msecs",
                "relativeCreated",
                "thread",
                "threadName",
                "processName",
                "process",
                "taskName",
                "message",
                "asctime",
            }
        }
        if extra:
            entry["data"] = redact(extra)

        if record.exc_info:
            # Jejak error disimpan, tetapi hanya jenis dan pesannya — bukan
            # seluruh isi variabel, supaya data pengguna tidak bocor ke log.
            exc_type, exc_value = record.exc_info[0], record.exc_info[1]
            entry["error"] = {
                "jenis": exc_type.__name__ if exc_type else "Unknown",
                "pesan": str(exc_value),
            }

        return json.dumps(entry, ensure_ascii=False, default=str)


def setup_logging(level: str = "INFO") -> None:
    """Pasang logging untuk seluruh aplikasi.

    Dipanggil sekali saat aplikasi dibuat. Menghapus penangan (handler) lama
    supaya tidak ada log ganda saat aplikasi dibuat berulang kali di dalam tes.
    """
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level.upper())

    # Uvicorn punya penangan sendiri; biarkan menyebar ke penangan kita.
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logger = logging.getLogger(name)
        logger.handlers.clear()
        logger.propagate = True


def get_logger(name: str) -> logging.Logger:
    """Ambil logger bernama."""
    return logging.getLogger(name)

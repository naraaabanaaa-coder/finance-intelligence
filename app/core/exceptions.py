"""Penanganan error seragam untuk seluruh API.

Setiap kegagalan dikembalikan dalam bentuk yang sama, sesuai ARCHITECTURE.md
bagian 6.2:

    {
      "error": {
        "code": "VALIDATION_ERROR",
        "message": "Jumlah transaksi harus lebih dari nol.",
        "fields": {"amount_minor": "harus > 0"},
        "request_id": "req_8f3a91"
      }
    }

Pesan ``message`` ditulis dalam bahasa Indonesia sederhana karena langsung
ditampilkan ke pengguna. Pesan itu tidak pernah memuat jejak kode, nama tabel,
atau nilai rahasia.
"""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.errors import ErrorCode
from app.core.logging import get_logger

logger = get_logger(__name__)

# Pemetaan kode status HTTP ke kode error aplikasi.
_STATUS_TO_CODE: dict[int, ErrorCode] = {
    status.HTTP_400_BAD_REQUEST: ErrorCode.VALIDATION_ERROR,
    status.HTTP_401_UNAUTHORIZED: ErrorCode.UNAUTHORIZED,
    status.HTTP_403_FORBIDDEN: ErrorCode.FORBIDDEN,
    status.HTTP_404_NOT_FOUND: ErrorCode.NOT_FOUND,
    status.HTTP_409_CONFLICT: ErrorCode.CONFLICT,
    # Unggahan terlalu besar dan format yang tidak didukung: kode yang paling
    # tepat tetap VALIDATION_ERROR (masukan pengguna yang bermasalah).
    status.HTTP_413_REQUEST_ENTITY_TOO_LARGE: ErrorCode.VALIDATION_ERROR,
    status.HTTP_415_UNSUPPORTED_MEDIA_TYPE: ErrorCode.VALIDATION_ERROR,
    # Data yang tidak bisa diproses (misalnya rekaman suara yang rusak):
    # tetap masukan pengguna yang bermasalah, bukan kegagalan server.
    status.HTTP_422_UNPROCESSABLE_CONTENT: ErrorCode.VALIDATION_ERROR,
    status.HTTP_429_TOO_MANY_REQUESTS: ErrorCode.RATE_LIMITED,
    # 503 dipakai khusus saat fitur AI tidak bisa dipakai. Kodenya
    # AI_UNAVAILABLE supaya aplikasi tahu harus menawarkan input manual.
    status.HTTP_503_SERVICE_UNAVAILABLE: ErrorCode.AI_UNAVAILABLE,
}


def get_request_id(request: Request) -> str:
    """Ambil id permintaan.

    Kalau aplikasi (atau proxy) sudah mengirim header ``X-Request-ID``, nilai
    itu dipakai supaya bisa dilacak dari sisi pengguna. Kalau tidak ada,
    dibuat baru.
    """
    existing = request.headers.get("X-Request-ID", "").strip()
    if existing:
        return existing[:64]
    return f"req_{uuid.uuid4().hex[:12]}"


def error_response(
    *,
    status_code: int,
    code: ErrorCode,
    message: str,
    request_id: str,
    fields: dict[str, Any] | None = None,
) -> JSONResponse:
    """Bentuk satu jawaban error yang seragam."""
    payload: dict[str, Any] = {"code": code.value, "message": message, "request_id": request_id}
    if fields:
        payload["fields"] = fields
    return JSONResponse(status_code=status_code, content={"error": payload})


async def http_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Tangani HTTPException (termasuk 404 dari FastAPI)."""
    assert isinstance(exc, StarletteHTTPException)  # dijamin oleh pemanggil
    code = _STATUS_TO_CODE.get(exc.status_code, ErrorCode.INTERNAL_ERROR)

    # Detail yang kita kirim sendiri sudah berupa pesan siap tampil.
    # Detail bawaan framework (misalnya "Not Found") diganti pesan Indonesia.
    #
    # Pengecualian untuk 404: kalau pesannya milik kita sendiri (misalnya
    # "Akun tidak ditemukan."), pesannya diteruskan supaya pengguna tahu apa
    # yang sebenarnya tidak ditemukan. Pesan-pesan itu sengaja dibuat sama
    # untuk "tidak ada" dan "milik orang lain", jadi tidak membocorkan data.
    if exc.status_code == status.HTTP_404_NOT_FOUND:
        if isinstance(exc.detail, str) and exc.detail and exc.detail != "Not Found":
            message = exc.detail
        else:
            message = "Alamat yang diminta tidak ditemukan."
    elif isinstance(exc.detail, str) and exc.detail:
        message = exc.detail
    else:
        message = "Permintaan tidak bisa diproses."

    return error_response(
        status_code=exc.status_code,
        code=code,
        message=message,
        request_id=get_request_id(request),
    )


async def validation_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Tangani data masukan yang tidak sesuai bentuk.

    Rincian per kolom dikumpulkan di ``fields`` supaya aplikasi bisa menandai
    kolom mana yang bermasalah. Isi pesannya diringkas — tidak membocorkan
    struktur internal Pydantic.
    """
    assert isinstance(exc, RequestValidationError)  # dijamin oleh pemanggil
    fields: dict[str, str] = {}
    for err in exc.errors():
        # loc contohnya ("body", "amount_minor"); nama kolom diambil yang terakhir.
        location = [
            str(part) for part in err.get("loc", ()) if part not in ("body", "query", "path")
        ]
        name = ".".join(location) or "permintaan"
        fields[name] = "nilai tidak sesuai"

    return error_response(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        code=ErrorCode.VALIDATION_ERROR,
        message="Data yang dikirim tidak sesuai. Mohon periksa kembali isian Anda.",
        request_id=get_request_id(request),
        fields=fields,
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Tangani error tak terduga.

    Jejak kode lengkap hanya masuk log server (untuk penelusuran). Pengguna
    hanya menerima pesan umum — tidak ada nama tabel, jalur berkas, atau
    rincian teknis yang bocor.
    """
    request_id = get_request_id(request)
    logger.exception(
        "error tidak tertangani", extra={"request_id": request_id, "path": request.url.path}
    )
    return error_response(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        code=ErrorCode.INTERNAL_ERROR,
        message="Terjadi gangguan pada server. Mohon coba lagi sebentar lagi.",
        request_id=request_id,
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Pasang seluruh penangan error ke aplikasi."""
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)

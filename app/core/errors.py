"""Kode error yang dipakai di seluruh API.

Daftar ini sesuai ARCHITECTURE.md bagian 6.2. Ditulis sebagai satu tempat
supaya nama kode tidak berbeda-beda antar modul.
"""

from __future__ import annotations

from enum import StrEnum


class ErrorCode(StrEnum):
    """Kode error yang dikirim ke aplikasi.

    ``StrEnum`` membuat nilainya bisa dibandingkan langsung dengan teks biasa,
    sehingga mudah dipakai di JSON dan di dalam tes.
    """

    VALIDATION_ERROR = "VALIDATION_ERROR"
    UNAUTHORIZED = "UNAUTHORIZED"
    FORBIDDEN = "FORBIDDEN"
    NOT_FOUND = "NOT_FOUND"
    CONFLICT = "CONFLICT"
    RATE_LIMITED = "RATE_LIMITED"
    AI_UNAVAILABLE = "AI_UNAVAILABLE"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    INTERNAL_ERROR = "INTERNAL_ERROR"

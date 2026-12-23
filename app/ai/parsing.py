"""Bagian yang dipakai bersama semua penyedia AI.

Tiga hal diletakkan di sini supaya tidak ditulis ulang tiga kali:

1. Pemetaan kode HTTP penyedia menjadi ``AIError`` yang sesuai.
2. Pembersihan dan pembacaan JSON keluaran model.
3. Pembacaan kunci API dari kode HTTP 401/403.

Semua fungsi di sini **tidak** pernah contacted langsung ke jaringan, dan
tidak pernah memuat kunci API di pesan errornya.
"""

from __future__ import annotations

import json
from typing import Any

from app.ai.errors import (
    AIAuthError,
    AIError,
    AIInvalidOutputError,
    AIQuotaError,
    AIRequestRejected,
    AIUnavailableError,
)
from app.ai.schemas import ExtractionCandidate


def petakan_kode_http(kode: int, *, nama_provider: str) -> AIError:
    """Ubah kode HTTP penyedia menjadi error AI yang sesuai.

    Fungsi ini **mengembalikan** error, tidak melemparnya, supaya pemanggil
    bisa menambah konteks sendiri (misalnya nama model) sebelum melempar.
    """
    if kode in (401, 403):
        return AIAuthError(
            f"Kunci API {nama_provider} ditolak. Mohon periksa kembali kunci API "
            "yang Anda masukkan di pengaturan aplikasi."
        )
    if kode == 429:
        return AIQuotaError(
            "Kuota pemakaian AI sudah habis. Mohon coba lagi nanti, "
            "sementara transaksi bisa dicatat lewat input manual."
        )
    if kode == 404:
        return AIUnavailableError(
            f"Model AI {nama_provider} tidak tersedia. "
            "Mohon pilih model lain atau hubungi pengelola server."
        )
    if kode >= 500:
        return AIUnavailableError(
            f"Layanan AI {nama_provider} sedang bermasalah. Mohon coba lagi nanti, "
            "sementara transaksi bisa dicatat lewat input manual."
        )
    return AIRequestRejected(
        "Permintaan ke AI ditolak. Mohon coba lagi atau catat transaksi lewat input manual."
    )


def bersihkan_teks_json(teks: str) -> str:
    """Buang pagar markdown dan spasi berlebih dari keluaran model.

    Beberapa model membungkus JSON dengan ```json ... ```. Pagar itu
    dibuang di sini supaya pemanggil cukup mem-parse JSON biasa.
    """
    bersih = teks.strip()
    if bersih.startswith("```"):
        bersih = bersih.removeprefix("```json").removeprefix("```")
        bersih = bersih.removesuffix("```").strip()
    return bersih


def parse_kandidat_json(teks: str) -> ExtractionCandidate:
    """Ubah teks JSON dari model menjadi objek kandidat.

    Toleran terhadap pagar markdown (```json ... ```) dan spasi berlebih,
    tapi tetap menolak keluaran yang bukan JSON atau tidak sesuai skema.
    """
    bersih = bersihkan_teks_json(teks)

    try:
        data = json.loads(bersih)
    except json.JSONDecodeError as exc:
        raise AIInvalidOutputError(
            "Jawaban AI tidak bisa dibaca. Mohon catat transaksi lewat input manual."
        ) from exc

    if not isinstance(data, dict):
        raise AIInvalidOutputError(
            "Jawaban AI tidak sesuai format. Mohon catat transaksi lewat input manual."
        )

    try:
        return ExtractionCandidate.model_validate(data)
    except ValueError as exc:
        raise AIInvalidOutputError(
            "Jawaban AI tidak sesuai format yang diharapkan. "
            "Mohon catat transaksi lewat input manual."
        ) from exc


def cek_bentuk_respon(data: Any) -> dict[str, Any]:
    """Pastikan respons AI berupa objek JSON.

    Bentuk lain (misalnya daftar atau teks biasa) ditolak dengan pesan yang
    bisa ditampilkan ke pengguna.
    """
    if not isinstance(data, dict):
        raise AIInvalidOutputError(
            "Jawaban AI tidak sesuai format. Mohon catat transaksi lewat input manual."
        )
    return data


__all__ = [
    "bersihkan_teks_json",
    "cek_bentuk_respon",
    "parse_kandidat_json",
    "petakan_kode_http",
]

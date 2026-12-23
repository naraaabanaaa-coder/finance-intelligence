"""Pemanggilan Claude (Anthropic).

Modul ini satu-satunya tempat yang bicara dengan API Anthropic. Bentuknya
meniru ``app.ai.client`` supaya lapisan di atas tidak perlu tahu perbedaan
penyedia:

- ``ClaudeClient.extract_transaction()`` mengembalikan kandidat transaksi;
- ``ClaudeClient.summarize()`` mengembalikan ringkasan naratif.

Claude tidak punya Structured Output bawaan seperti Gemini, jadi skema
dipakai lewat **tool use**: model dipaksa memanggil satu tool yang parameternya
persis.schema kandidat. Hasilnya tetap JSON, dan tetap diperiksa kode.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import date
from typing import Any

import httpx

from app.ai.errors import (
    AIInvalidOutputError,
    AIUnavailableError,
)
from app.ai.parsing import cek_bentuk_respon, parse_kandidat_json, petakan_kode_http
from app.ai.prompts import (
    SYSTEM_EXTRACTION_PROMPT,
    SYSTEM_SUMMARY_PROMPT,
    build_extraction_prompt,
    build_summary_prompt,
)
from app.ai.schemas import GEMINI_RESPONSE_SCHEMA, ExtractionCandidate

# Alamat dasar API Messages Anthropic.
BASE_URL = "https://api.anthropic.com/v1"

# Versi API yang dipakai. Wajib diisi di setiap permintaan.
API_VERSION = "2023-06-01"

# Nama tool yang dipakai untuk structured output.
NAMA_TOOL = "simpan_kandidat_transaksi"

# Batas waktu bawaan untuk satu panggilan.
TIMEOUT_BAWAAN_SATUAN = 15.0


class ClaudeClient:
    """Klien Claude untuk ekstraksi transaksi dan ringkasan.

    Bisa dipakai tanpa kunci API: kalau ``api_key`` kosong, setiap pemanggilan
    gagal dengan ``AIUnavailableError`` dan pesan yang menjelaskan bahwa fitur
    AI belum diaktifkan.
    """

    provider_id = "claude"
    provider_label = "Claude (Anthropic)"

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "claude-sonnet-4-5",
        timeout_seconds: float = TIMEOUT_BAWAAN_SATUAN,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.api_key = api_key.strip()
        self.model = model.strip()
        self.timeout_seconds = timeout_seconds
        self._transport = transport

    # ------------------------------------------------------------------
    # Publik
    # ------------------------------------------------------------------

    def is_enabled(self) -> bool:
        """True kalau ada kunci API yang bisa dipakai."""
        return bool(self.api_key)

    def extract_transaction(
        self,
        *,
        text: str,
        categories: Sequence[dict[str, Any]],
        today: date,
        timezone: str,
    ) -> ExtractionCandidate:
        """Ubah teks bebas menjadi kandidat transaksi (mentah, belum divalidasi)."""
        prompt = build_extraction_prompt(
            text=text, categories=categories, today=today, timezone=timezone
        )
        payload = {
            "model": self.model,
            "max_tokens": 2048,
            "system": SYSTEM_EXTRACTION_PROMPT,
            "messages": [{"role": "user", "content": prompt}],
            "tools": [
                {
                    "name": NAMA_TOOL,
                    "description": "Kembalikan kandidat transaksi hasil ekstraksi.",
                    "input_schema": _skema_tool(),
                }
            ],
            # Model dipaksa memakai tool, jadi keluarannya pasti JSON
            # dengan bentuk yang sudah ditentukan.
            "tool_choice": {"type": "tool", "name": NAMA_TOOL},
        }

        data = self._kirim(payload)
        return parse_kandidat_json(_isi_tool(data))

    def summarize(self, *, facts: str, period_label: str) -> str:
        """Buat ringkasan naratif dari angka yang sudah dihitung kode."""
        prompt = build_summary_prompt(facts=facts, period_label=period_label)
        payload = {
            "model": self.model,
            "max_tokens": 300,
            "system": SYSTEM_SUMMARY_PROMPT,
            "messages": [{"role": "user", "content": prompt}],
        }

        data = self._kirim(payload)
        teks = _teks_dari_blok(data).strip()
        if not teks:
            raise AIInvalidOutputError(
                "AI tidak memberikan ringkasan. Mohon coba lagi atau lihat angkanya langsung."
            )
        return teks

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _kirim(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Kirim satu permintaan ke Claude dan kembalikan JSON jawabannya."""
        if not self.is_enabled():
            raise AIUnavailableError(
                "Fitur AI belum diaktifkan. Mohon isi kunci API di pengaturan aplikasi, "
                "sementara transaksi bisa dicatat lewat input manual."
            )

        url = f"{BASE_URL}/messages"
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": API_VERSION,
            "Content-Type": "application/json",
        }

        try:
            with httpx.Client(timeout=self.timeout_seconds, transport=self._transport) as client:
                respons = client.post(url, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            raise AIUnavailableError(
                "AI terlalu lama menjawab. Mohon coba lagi, "
                "atau catat transaksi lewat input manual."
            ) from exc
        except httpx.HTTPError as exc:
            raise AIUnavailableError(
                "Tidak bisa menghubungi layanan AI. Mohon coba lagi nanti, "
                "atau catat transaksi lewat input manual."
            ) from exc

        if respons.status_code >= 400:
            raise petakan_kode_http(respons.status_code, nama_provider=self.provider_label)

        try:
            data = respons.json()
        except ValueError as exc:
            raise AIInvalidOutputError(
                "Jawaban AI tidak bisa dibaca. Mohon catat transaksi lewat input manual."
            ) from exc

        return cek_bentuk_respon(data)


def _skema_tool() -> dict[str, Any]:
    """Skema JSON untuk tool Claude.

    Skema Gemini memakai gaya OpenAPI (tipe huruf besar). API Anthropic
    memakai JSON Schema biasa (tipe huruf kecil), jadi diturunkan di sini
    dari skema yang sama supaya tidak ada dua definisi yang bisa berbeda.
    """
    return _ke_json_schema(GEMINI_RESPONSE_SCHEMA)


def _ke_json_schema(skema: dict[str, Any]) -> dict[str, Any]:
    """Ubah skema gaya Gemini menjadi JSON Schema biasa."""
    pemetaan_tipe = {
        "OBJECT": "object",
        "STRING": "string",
        "NUMBER": "number",
        "BOOLEAN": "boolean",
        "ARRAY": "array",
        "INTEGER": "integer",
    }

    def ubah(bagian: dict[str, Any]) -> dict[str, Any]:
        hasil: dict[str, Any] = {"type": pemetaan_tipe.get(bagian.get("type", ""), "string")}
        if "enum" in bagian:
            hasil["enum"] = bagian["enum"]
        if "description" in bagian:
            hasil["description"] = bagian["description"]
        if "properties" in bagian:
            hasil["properties"] = {
                nama: ubah(nilai) for nama, nilai in bagian["properties"].items()
            }
        if "items" in bagian:
            hasil["items"] = ubah(bagian["items"])
        if "required" in bagian:
            hasil["required"] = bagian["required"]
        return hasil

    return ubah(skema)


def _isi_tool(data: dict[str, Any]) -> str:
    """Ambil isi tool yang dipanggil model sebagai teks JSON.

    Kalau model tidak memanggil tool (misalnya menolak atau salah paham),
    hasilnya ditolak dengan pesan yang jelas.
    """
    blok = data.get("content")
    if not isinstance(blok, list):
        raise AIInvalidOutputError(
            "Jawaban AI tidak sesuai format. Mohon catat transaksi lewat input manual."
        )

    for bagian in blok:
        if isinstance(bagian, dict) and bagian.get("type") == "tool_use":
            masukan = bagian.get("input")
            if isinstance(masukan, dict):
                return json.dumps(masukan, ensure_ascii=False)

    raise AIInvalidOutputError(
        "AI tidak memberikan jawaban. Mohon catat transaksi lewat input manual."
    )


def _teks_dari_blok(data: dict[str, Any]) -> str:
    """Gabungkan semua blok teks dari respons Claude."""
    blok = data.get("content")
    if not isinstance(blok, list):
        return ""

    return "".join(
        str(bagian.get("text", ""))
        for bagian in blok
        if isinstance(bagian, dict) and bagian.get("type") == "text"
    )


__all__ = ["BASE_URL", "ClaudeClient"]

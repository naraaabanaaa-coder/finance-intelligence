"""Pemanggilan ChatGPT (OpenAI).

Modul ini satu-satunya tempat yang bicara dengan API OpenAI. Bentuknya
meniru ``app.ai.client`` dan ``app.ai.claude_client`` supaya lapisan di atas
tidak perlu tahu perbedaan penyedia:

- ``OpenAIClient.extract_transaction()`` mengembalikan kandidat transaksi;
- ``OpenAIClient.summarize()`` mengembalikan ringkasan naratif.

OpenAI punya Structured Output bawaan lewat ``response_format`` dengan
``json_schema``, jadi keluarannya dijamin JSON dengan bentuk yang diminta.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Any

import httpx

from app.ai.errors import AIInvalidOutputError, AIUnavailableError
from app.ai.parsing import cek_bentuk_respon, parse_kandidat_json, petakan_kode_http
from app.ai.prompts import (
    SYSTEM_EXTRACTION_PROMPT,
    SYSTEM_SUMMARY_PROMPT,
    build_extraction_prompt,
    build_summary_prompt,
)
from app.ai.schemas import GEMINI_RESPONSE_SCHEMA, ExtractionCandidate

# Alamat dasar API Chat Completions OpenAI.
BASE_URL = "https://api.openai.com/v1"

# Batas waktu bawaan untuk satu panggilan.
TIMEOUT_BAWAAN_SATUAN = 15.0


class OpenAIClient:
    """Klien ChatGPT untuk ekstraksi transaksi dan ringkasan.

    Bisa dipakai tanpa kunci API: kalau ``api_key`` kosong, setiap pemanggilan
    gagal dengan ``AIUnavailableError`` dan pesan yang menjelaskan bahwa fitur
    AI belum diaktifkan.
    """

    provider_id = "openai"
    provider_label = "ChatGPT (OpenAI)"

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "gpt-4o-mini",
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
            "temperature": 0,
            "messages": [
                {"role": "system", "content": SYSTEM_EXTRACTION_PROMPT},
                {"role": "user", "content": prompt},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "kandidat_transaksi",
                    "strict": True,
                    "schema": _ke_json_schema(GEMINI_RESPONSE_SCHEMA),
                },
            },
        }

        data = self._kirim(payload)
        return parse_kandidat_json(_teks_dari_pilihan(data))

    def summarize(self, *, facts: str, period_label: str) -> str:
        """Buat ringkasan naratif dari angka yang sudah dihitung kode."""
        prompt = build_summary_prompt(facts=facts, period_label=period_label)
        payload = {
            "model": self.model,
            "temperature": 0.3,
            "max_tokens": 300,
            "messages": [
                {"role": "system", "content": SYSTEM_SUMMARY_PROMPT},
                {"role": "user", "content": prompt},
            ],
        }

        data = self._kirim(payload)
        teks = _teks_dari_pilihan(data).strip()
        if not teks:
            raise AIInvalidOutputError(
                "AI tidak memberikan ringkasan. Mohon coba lagi atau lihat angkanya langsung."
            )
        return teks

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _kirim(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Kirim satu permintaan ke OpenAI dan kembalikan JSON jawabannya."""
        if not self.is_enabled():
            raise AIUnavailableError(
                "Fitur AI belum diaktifkan. Mohon isi kunci API di pengaturan aplikasi, "
                "sementara transaksi bisa dicatat lewat input manual."
            )

        url = f"{BASE_URL}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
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


def _ke_json_schema(skema: dict[str, Any]) -> dict[str, Any]:
    """Ubah skema gaya Gemini menjadi JSON Schema yang diminta OpenAI.

    Structured Output OpenAI (``strict: True``) menuntut dua hal tambahan:
    setiap properti harus ada di ``required``, dan ``additionalProperties``
    harus ``False``. Properti yang boleh ``null`` ditulis dengan tipe
    gabungan (``["string", "null"]``) supaya tetap boleh kosong tanpa
    melanggar aturan ``strict``.
    """
    pemetaan_tipe = {
        "OBJECT": "object",
        "STRING": "string",
        "NUMBER": "number",
        "BOOLEAN": "boolean",
        "ARRAY": "array",
        "INTEGER": "integer",
    }

    def ubah(bagian: dict[str, Any], *, wajib: bool) -> dict[str, Any]:
        tipe = pemetaan_tipe.get(bagian.get("type", ""), "string")
        hasil: dict[str, Any] = {"type": tipe}
        if "enum" in bagian:
            hasil["enum"] = bagian["enum"]
        if "description" in bagian:
            hasil["description"] = bagian["description"]
        if "properties" in bagian:
            hasil["properties"] = {
                nama: ubah(nilai, wajib=nama in bagian.get("required", []))
                for nama, nilai in bagian["properties"].items()
            }
            # Semua properti wajib ada di ``required`` untuk mode strict.
            hasil["required"] = list(bagian["properties"].keys())
            hasil["additionalProperties"] = False
        if "items" in bagian:
            hasil["items"] = ubah(bagian["items"], wajib=False)
        if wajib and tipe != "object" and tipe != "array":
            # Properti yang boleh kosong ditulis sebagai tipe gabungan.
            hasil["type"] = [tipe, "null"]
        return hasil

    return ubah(skema, wajib=False)


def _teks_dari_pilihan(data: dict[str, Any]) -> str:
    """Ambil teks dari pilihan pertama pada respons Chat Completions.

    Teks dikembalikan apa adanya. Untuk ekstraksi, teksnya berupa JSON dan
    diparse oleh ``parse_kandidat_json``; untuk ringkasan, teksnya bahasa
    biasa dan langsung dipakai.
    """
    pilihan = data.get("choices")
    if not isinstance(pilihan, list) or not pilihan:
        raise AIInvalidOutputError(
            "AI tidak memberikan jawaban. Mohon catat transaksi lewat input manual."
        )

    pertama = pilihan[0]
    if not isinstance(pertama, dict):
        raise AIInvalidOutputError(
            "Jawaban AI tidak sesuai format. Mohon catat transaksi lewat input manual."
        )

    pesan = pertama.get("message")
    if not isinstance(pesan, dict):
        raise AIInvalidOutputError("Jawaban AI kosong. Mohon catat transaksi lewat input manual.")

    teks = pesan.get("content")
    if not isinstance(teks, str) or not teks.strip():
        raise AIInvalidOutputError("Jawaban AI kosong. Mohon catat transaksi lewat input manual.")

    return teks


__all__ = ["BASE_URL", "OpenAIClient"]

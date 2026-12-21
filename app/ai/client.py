"""Pemanggilan Gemini.

Modul ini satu-satunya tempat yang bicara dengan jaringan. Isinya:

- ``GeminiClient`` — mengirim prompt, menerima keluaran, mengubahnya menjadi
  objek Python.
- Several error hierarchy — supaya lapisan di atas bisa membedakan
  "AI mati" dari "kunci salah" dari "keluarannya rusak".

Kegagalan AI **tidak pernah** dihacer jadi error 500. Semua kegagalan
ditangkap di sini dan diterjemahkan jadi pesan bahasa Indonesia yang bisa
ditampilkan ke pengguna, plus instruksi untuk memakai input manual.

Yang TIDAK ada di modul ini:parsing jumlah, pemilihan kategori, validasi
tanggal. Semua itu milik kode (lihat ``app/services/extraction_service.py``).
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import date
from typing import Any

import httpx

from app.ai.prompts import (
    SYSTEM_EXTRACTION_PROMPT,
    SYSTEM_SUMMARY_PROMPT,
    build_extraction_prompt,
    build_summary_prompt,
)
from app.ai.schemas import GEMINI_RESPONSE_SCHEMA, ExtractionCandidate

# Alamat dasar API Gemini. Versi ``v1beta`` dipakai karena Structured
# Output (responseSchema) hanya tersedia di sana.
BASE_URL = "https://generativelanguage.googleapis.com/v1beta"

# Batas waktu bawaan untuk satu panggilan. Pendek supaya aplikasi tidak
# menggantung saat jaringan sedang lambat.
TIMEOUT_BAWAAN_SATUAN = 15.0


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
    """Permintaannya ditolak API (misalnya skema Structured Output tidak didukung).

    Berkaitan dengan ``AIUnavailableError`` supaya lapisan di atas tetap
    memperlakukannya sebagai "AI tidak bisa dipakai", tapi pemanggil boleh
    mencoba bentuk permintaan yang lebih sederhana.
    """


class GeminiClient:
    """Klien Gemini untuk ekstraksi transaksi dan ringkasan.

    Klien ini bisa dipakai tanpa kunci API: kalau ``api_key`` kosong, setiap
    pemanggilan langsung gagal dengan ``AIUnavailableError`` dan pesan yang
    menjelaskan bahwa fitur AI belum diaktifkan.
    """

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "gemini-3.5-flash-lite",
        timeout_seconds: float = TIMEOUT_BAWAAN_SATUAN,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.api_key = api_key.strip()
        # "models/gemini-2.0-flash" dan "gemini-2.0-flash" sama saja; simpan
        # bentuk yang polos supaya URL tidak jadi rangkap.
        self.model = model.strip().removeprefix("models/")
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
        """Ubah teks bebas menjadi kandidat transaksi.

        Mengembalikan objek kandidat **mentah** — belum divalidasi. Yang
        memvalidasi adalah ``app/services/extraction_service.py``.
        """
        prompt = build_extraction_prompt(
            text=text, categories=categories, today=today, timezone=timezone
        )
        payload = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "systemInstruction": {"parts": [{"text": SYSTEM_EXTRACTION_PROMPT}]},
            "generationConfig": {
                "temperature": 0,
                "responseMimeType": "application/json",
                "responseSchema": GEMINI_RESPONSE_SCHEMA,
            },
        }

        try:
            data = self._kirim(payload)
        except AIRequestRejected:
            # Sebagian model/versi API menolak ``responseSchema``. Coba sekali
            # lagi tanpa skema: keluaran tetap diminta sebagai JSON dan tetap
            # diperiksa kode, jadi tidak ada aturan yang dilanggar.
            data = self._kirim(
                {
                    **payload,
                    "generationConfig": {
                        "temperature": 0,
                        "responseMimeType": "application/json",
                    },
                }
            )

        teks = self._teks_dari_kandidat(data)
        return self._kandidat_dari_teks(teks)

    def summarize(self, *, facts: str, period_label: str) -> str:
        """Buat ringkasan naratif dari angka yang sudah dihitung kode."""
        prompt = build_summary_prompt(facts=facts, period_label=period_label)
        payload = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "systemInstruction": {"parts": [{"text": SYSTEM_SUMMARY_PROMPT}]},
            "generationConfig": {"temperature": 0.3, "maxOutputTokens": 300},
        }

        data = self._kirim(payload)
        teks = self._teks_dari_kandidat(data).strip()
        if not teks:
            raise AIInvalidOutputError(
                "AI tidak memberikan ringkasan. Mohon coba lagi atau lihat angkanya langsung."
            )
        return teks

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _kirim(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Kirim satu permintaan ke Gemini dan kembalikan JSON jawabannya."""
        if not self.is_enabled():
            raise AIUnavailableError(
                "Fitur AI belum diaktifkan. Mohon isi GEMINI_API_KEY, "
                "sementara transaksi bisa dicatat lewat input manual."
            )

        url = f"{BASE_URL}/models/{self.model}:generateContent"
        headers = {"x-goog-api-key": self.api_key, "Content-Type": "application/json"}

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

        return self._body_dari_respons(respons)

    def _body_dari_respons(self, respons: httpx.Response) -> dict[str, Any]:
        """Ubah respons HTTP menjadi JSON, atau gagal dengan pesan jelas."""
        kode = respons.status_code

        if kode in (401, 403):
            raise AIAuthError(
                "Kunci API AI ditolak. Mohon periksa GEMINI_API_KEY di konfigurasi aplikasi."
            )
        if kode == 429:
            raise AIQuotaError(
                "Kuota pemakaian AI hari ini sudah habis. Mohon coba lagi besok, "
                "atau catat transaksi lewat input manual."
            )
        if kode == 404:
            raise AIUnavailableError(
                f"Model AI '{self.model}' tidak tersedia. "
                "Mohon periksa GEMINI_MODEL di konfigurasi."
            )
        if kode >= 500:
            raise AIUnavailableError(
                "Layanan AI sedang bermasalah. Mohon coba lagi nanti, "
                "atau catat transaksi lewat input manual."
            )
        if kode >= 400:
            raise AIRequestRejected(
                "Permintaan ke AI ditolak. Mohon coba lagi atau catat transaksi lewat input manual."
            )

        try:
            data = respons.json()
        except ValueError as exc:
            raise AIInvalidOutputError(
                "Jawaban AI tidak bisa dibaca. Mohon catat transaksi lewat input manual."
            ) from exc

        if not isinstance(data, dict):
            raise AIInvalidOutputError(
                "Jawaban AI tidak sesuai format. Mohon catat transaksi lewat input manual."
            )
        return data

    @staticmethod
    def _teks_dari_kandidat(data: dict[str, Any]) -> str:
        """Ambil teks keluaran model dari respons Gemini."""
        feedback = data.get("promptFeedback")
        if isinstance(feedback, dict) and feedback.get("blockReason"):
            raise AIInvalidOutputError(
                "AI tidak bisa memproses teks itu. Mohon perbaiki kalimatnya atau "
                "catat transaksi lewat input manual."
            )

        kandidat = data.get("candidates")
        if not isinstance(kandidat, list) or not kandidat:
            raise AIInvalidOutputError(
                "AI tidak memberikan jawaban. Mohon catat transaksi lewat input manual."
            )

        pertama = kandidat[0]
        if not isinstance(pertama, dict):
            raise AIInvalidOutputError(
                "Jawaban AI tidak sesuai format. Mohon catat transaksi lewat input manual."
            )

        alasan = pertama.get("finishReason")
        if alasan in {"SAFETY", "RECITATION", "PROHIBITED_CONTENT"}:
            raise AIInvalidOutputError(
                "AI tidak bisa memproses teks itu. Mohon perbaiki kalimatnya atau "
                "catat transaksi lewat input manual."
            )

        konten = pertama.get("content")
        if not isinstance(konten, dict):
            raise AIInvalidOutputError(
                "Jawaban AI kosong. Mohon catat transaksi lewat input manual."
            )

        bagian = konten.get("parts")
        if not isinstance(bagian, list) or not bagian:
            raise AIInvalidOutputError(
                "Jawaban AI kosong. Mohon catat transaksi lewat input manual."
            )

        teks = "".join(
            str(bagian_item.get("text", ""))
            for bagian_item in bagian
            if isinstance(bagian_item, dict)
        )
        if not teks.strip():
            raise AIInvalidOutputError(
                "Jawaban AI kosong. Mohon catat transaksi lewat input manual."
            )
        return teks

    @staticmethod
    def _kandidat_dari_teks(teks: str) -> ExtractionCandidate:
        """Ubah teks JSON dari model menjadi objek kandidat.

        Toleran terhadap pagar markdown (```json ... ```) dan spasi berlebih,
        tapi tetap menolak keluaran yang bukan JSON atau tidak sesuai skema.
        """
        bersih = teks.strip()
        if bersih.startswith("```"):
            bersih = bersih.removeprefix("```json").removeprefix("```")
            bersih = bersih.removesuffix("```").strip()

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


__all__ = [
    "AIAuthError",
    "AIError",
    "AIInvalidOutputError",
    "AIQuotaError",
    "AIRequestRejected",
    "AIUnavailableError",
    "GeminiClient",
]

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

import logging
import time
from collections.abc import Sequence
from datetime import date
from typing import Any

import httpx

from app.ai.errors import (
    AIAuthError,
    AIError,
    AIInvalidOutputError,
    AIQuotaError,
    AIRequestRejected,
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

# Alamat dasar API Gemini. Versi ``v1beta`` dipakai karena Structured
# Output (responseSchema) hanya tersedia di sana.
BASE_URL = "https://generativelanguage.googleapis.com/v1beta"

logger = logging.getLogger(__name__)

# Batas waktu bawaan untuk satu panggilan. Pendek supaya aplikasi tidak
# menggantung saat jaringan sedang lambat.
TIMEOUT_BAWAAN_SATUAN = 15.0

# Batas waktu per percobaan saat masih ada percobaan cadangan. Panggilan normal
# Gemini Flash-Lite biasanya selesai dalam 0,7–2,5 detik; memotong stall di
# 6 detik mencegah satu koneksi macet menahan pengguna sampai 15 detik penuh.
TIMEOUT_PER_PERCOBAAN = 6.0

# Model cadangan jika model utama sedang mengalami lonjakan beban (503) atau
# terlalu lama menjawab. Urutan dipilih dari hasil uji latensi dan kestabilan.
MODEL_CADANGAN_BAWAAN: tuple[str, ...] = (
    "gemini-3.1-flash-lite",
    "gemini-flash-lite-latest",
    "gemini-3.5-flash-lite",
)


class GeminiClient:
    """Klien Gemini untuk ekstraksi transaksi dan ringkasan.

    Klien ini bisa dipakai tanpa kunci API: kalau ``api_key`` kosong, setiap
    pemanggilan langsung gagal dengan ``AIUnavailableError`` dan pesan yang
    menjelaskan bahwa fitur AI belum diaktifkan.
    """

    provider_id = "gemini"
    provider_label = "Google Gemini"

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "gemini-3.1-flash-lite",
        timeout_seconds: float = TIMEOUT_BAWAAN_SATUAN,
        fallback_models: Sequence[str] | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.api_key = api_key.strip()
        # "models/gemini-2.0-flash" dan "gemini-2.0-flash" sama saja; simpan
        # bentuk yang polos supaya URL tidak jadi rangkap.
        self.model = model.strip().removeprefix("models/")
        self.timeout_seconds = timeout_seconds
        if fallback_models is None:
            self.fallback_models: tuple[str, ...] = tuple(
                m for m in MODEL_CADANGAN_BAWAAN if m != self.model
            )[:2]
        else:
            self.fallback_models = tuple(
                m.strip().removeprefix("models/")
                for m in fallback_models
                if m.strip() and m.strip().removeprefix("models/") != self.model
            )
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
        """Kirim permintaan ke Gemini dengan fallback otomatis untuk gangguan sementara.

        Gangguan sementara yang dicoba ulang: timeout, error jaringan, atau
        HTTP 500/502/503/504 (misalnya lonjakan beban server Google).
        Error permanen seperti 401/403 (kunci salah), 429 (kuota habis), atau
        400 (permintaan ditolak) langsung dikembalikan tanpa percobaan ulang.
        """
        if not self.is_enabled():
            raise AIUnavailableError(
                "Fitur AI belum diaktifkan. Mohon isi GEMINI_API_KEY, "
                "sementara transaksi bisa dicatat lewat input manual."
            )

        headers = {"x-goog-api-key": self.api_key, "Content-Type": "application/json"}
        daftar_model = [self.model, *self.fallback_models]
        batas_total = (
            max(self.timeout_seconds, 18.0) if self.fallback_models else self.timeout_seconds
        )
        tenggat = time.monotonic() + batas_total
        error_terakhir: AIUnavailableError | None = None

        for indeks, nama_model in enumerate(daftar_model):
            masih_ada_cadangan = indeks < len(daftar_model) - 1
            sisa = tenggat - time.monotonic()
            if sisa <= 0.5:
                break
            timeout_percobaan = min(sisa, TIMEOUT_PER_PERCOBAAN) if masih_ada_cadangan else sisa

            url = f"{BASE_URL}/models/{nama_model}:generateContent"
            mulai = time.monotonic()
            try:
                # Klien baru per percobaan agar koneksi TCP/TLS yang macet
                # tidak dipakai ulang saat beralih ke model cadangan.
                with httpx.Client(transport=self._transport) as client:
                    respons = client.post(
                        url,
                        headers=headers,
                        json=payload,
                        timeout=timeout_percobaan,
                    )
            except httpx.TimeoutException as exc:
                durasi = round(time.monotonic() - mulai, 2)
                logger.warning(
                    "gemini timeout, beralih ke cadangan",
                    extra={"data": {"model": nama_model, "durasi_dtk": durasi}},
                )
                error_terakhir = AIUnavailableError(
                    "AI terlalu lama menjawab. Mohon coba lagi, "
                    "atau catat transaksi lewat input manual."
                )
                error_terakhir.__cause__ = exc
                if masih_ada_cadangan:
                    continue
                raise error_terakhir from exc
            except httpx.HTTPError as exc:
                durasi = round(time.monotonic() - mulai, 2)
                logger.warning(
                    "gemini error jaringan, beralih ke cadangan",
                    extra={"data": {"model": nama_model, "durasi_dtk": durasi}},
                )
                error_terakhir = AIUnavailableError(
                    "Tidak bisa menghubungi layanan AI. Mohon coba lagi nanti, "
                    "atau catat transaksi lewat input manual."
                )
                error_terakhir.__cause__ = exc
                if masih_ada_cadangan:
                    if self._transport is None:
                        time.sleep(0.15)
                    continue
                raise error_terakhir from exc

            if respons.status_code in {500, 502, 503, 504} and masih_ada_cadangan:
                durasi = round(time.monotonic() - mulai, 2)
                logger.warning(
                    "gemini membalas status sementara, beralih ke cadangan",
                    extra={
                        "data": {
                            "model": nama_model,
                            "status": respons.status_code,
                            "durasi_dtk": durasi,
                        }
                    },
                )
                error_terakhir = petakan_kode_http(
                    respons.status_code, nama_provider=self.provider_label
                )  # type: ignore[assignment]
                if self._transport is None:
                    time.sleep(0.15)
                continue

            return self._body_dari_respons(respons, model_nama=nama_model)

        if error_terakhir is not None:
            raise error_terakhir
        raise AIUnavailableError(
            "AI terlalu lama menjawab. Mohon coba lagi, "
            "atau catat transaksi lewat input manual."
        )

    def _body_dari_respons(
        self, respons: httpx.Response, *, model_nama: str | None = None
    ) -> dict[str, Any]:
        """Ubah respons HTTP menjadi JSON, atau gagal dengan pesan jelas."""
        kode = respons.status_code
        nama = model_nama or self.model

        if kode >= 400:
            if kode == 404:
                raise AIUnavailableError(
                    f"Model AI '{nama}' tidak tersedia. "
                    "Mohon periksa GEMINI_MODEL di konfigurasi."
                )
            raise petakan_kode_http(kode, nama_provider=self.provider_label)

        try:
            data = respons.json()
        except ValueError as exc:
            raise AIInvalidOutputError(
                "Jawaban AI tidak bisa dibaca. Mohon catat transaksi lewat input manual."
            ) from exc

        return cek_bentuk_respon(data)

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
        return parse_kandidat_json(teks)


__all__ = [
    "AIAuthError",
    "AIError",
    "AIInvalidOutputError",
    "AIQuotaError",
    "AIRequestRejected",
    "AIUnavailableError",
    "GeminiClient",
]

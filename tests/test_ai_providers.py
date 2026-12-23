"""Tes penyedia AI yang bisa dipilih pengguna.

Cakupan tes ini:

- registry memilih klien yang benar untuk tiap penyedia;
- klien Claude dan ChatGPT bisa mengubah keluaran mentah provider各自 menjadi
  kandidat transaksi yang sama;
- header ``X-AI-Provider`` + ``X-AI-Key`` dipakai backend, dan kunci milik
  pengguna **tidak** disimpan di server.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from app.ai.base import AIClient
from app.ai.claude_client import ClaudeClient
from app.ai.client import GeminiClient
from app.ai.errors import AIAuthError, AIQuotaError
from app.ai.openai_client import OpenAIClient
from app.ai.registry import build_client, daftar_provider, provider_valid
from app.core.config import get_settings

HARI_INI = date(2026, 12, 1)

KATEGORI = [{"id": "c_1", "name": "Makanan & Minuman", "kind": "expense"}]

KANDIDAT_CONTOH: dict[str, Any] = {
    "is_transaction": True,
    "type": "expense",
    "amount_text": "5000",
    "currency": "IDR",
    "category_guess": "Makanan & Minuman",
    "date_text": None,
    "merchant": "Warung",
    "description": "Beli bakso",
    "confidence": 0.9,
}


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------


def test_registry_menyediakan_tiga_penyedia() -> None:
    """Ada Gemini, Claude, dan ChatGPT sebagai pilihan."""
    ids = [item.id for item in daftar_provider()]
    assert ids == ["gemini", "claude", "openai"]


def test_registry_memeriksa_provider_valid() -> None:
    """Id yang dikenal dianggap valid, id ngawur tidak."""
    assert provider_valid("gemini") is True
    assert provider_valid("Claude") is True
    assert provider_valid("tidak-ada") is False


def test_registry_membuat_klien_yang_benar() -> None:
    """Setiap id menghasilkan klien dari penyedia yang sesuai."""
    assert isinstance(build_client("gemini", "kunci"), GeminiClient)
    assert isinstance(build_client("claude", "kunci"), ClaudeClient)
    assert isinstance(build_client("openai", "kunci"), OpenAIClient)


def test_registry_memakai_model_bawaan_masing_masing() -> None:
    """Tanpa model yang dipilih, model bawaan penyedia dipakai."""
    assert build_client("claude", "kunci").model == "claude-sonnet-4-5"
    assert build_client("openai", "kunci").model == "gpt-4o-mini"


def test_registry_provider_ngawur_jatuh_ke_default() -> None:
    """Id yang tidak dikenal tidak membuat aplikasi gagal total."""
    klien = build_client("entah", "kunci")
    assert isinstance(klien, GeminiClient)


# ---------------------------------------------------------------------------
# Klien per penyedia
# ---------------------------------------------------------------------------


def test_claude_membaca_kandidat_dari_tool_use() -> None:
    """Keluaran tool_use Claude diubah menjadi kandidat transaksi."""
    respons = {
        "content": [
            {"type": "text", "text": "Siap."},
            {"type": "tool_use", "name": "simpan_kandidat_transaksi", "input": KANDIDAT_CONTOH},
        ]
    }

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=respons)

    klien = ClaudeClient(api_key="kunci-tes", transport=httpx.MockTransport(handler))
    kandidat = klien.extract_transaction(
        text="beli bakso 5000",
        categories=KATEGORI,
        today=HARI_INI,
        timezone="Asia/Jakarta",
    )

    assert kandidat.amount_text == "5000"
    assert kandidat.category_guess == "Makanan & Minuman"
    assert kandidat.type == "expense"


def test_claude_mengirim_tool_dengan_skema_yang_benar() -> None:
    """Permintaan Claude menyertakan tool dan memaksa model memakainya."""
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured.update(json.loads(request.content.decode("utf-8")))
        return httpx.Response(
            200,
            json={"content": [{"type": "tool_use", "input": KANDIDAT_CONTOH}]},
        )

    klien = ClaudeClient(api_key="kunci-tes", transport=httpx.MockTransport(handler))
    klien.extract_transaction(
        text="beli bakso 5000",
        categories=KATEGORI,
        today=HARI_INI,
        timezone="Asia/Jakarta",
    )

    assert captured["tool_choice"] == {"type": "tool", "name": "simpan_kandidat_transaksi"}
    skema = captured["tools"][0]["input_schema"]
    # Skema Claude memakai JSON Schema biasa (tipe huruf kecil).
    assert skema["type"] == "object"
    assert "amount_text" in skema["properties"]
    # Claude membolehkan kolom yang tidak wajib — hanya ``is_transaction``
    # yang wajib, supaya model boleh mengembalikan ``null`` untuk hal yang
    # tidak disebut pengguna.
    assert skema["required"] == ["is_transaction"]


def test_claude_tanpa_tool_ditolak_dengan_pesan_jelas() -> None:
    """Kalau model tidak memanggil tool, jawabannya ditolak."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"content": [{"type": "text", "text": "Maaf"}]})

    klien = ClaudeClient(api_key="kunci-tes", transport=httpx.MockTransport(handler))
    with pytest.raises(Exception) as error_info:
        klien.extract_transaction(
            text="beli bakso 5000",
            categories=KATEGORI,
            today=HARI_INI,
            timezone="Asia/Jakarta",
        )
    assert "manual" in str(error_info.value).lower()


def test_openai_membaca_kandidat_dari_isi_jawaban() -> None:
    """Keluaran ChatGPT diubah menjadi kandidat transaksi."""
    respons = {
        "choices": [{"message": {"content": json.dumps(KANDIDAT_CONTOH, ensure_ascii=False)}}]
    }

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=respons)

    klien = OpenAIClient(api_key="kunci-tes", transport=httpx.MockTransport(handler))
    kandidat = klien.extract_transaction(
        text="beli bakso 5000",
        categories=KATEGORI,
        today=HARI_INI,
        timezone="Asia/Jakarta",
    )

    assert kandidat.amount_text == "5000"
    assert kandidat.merchant == "Warung"


def test_openai_mengirim_json_schema() -> None:
    """Permintaan ChatGPT memakai Structured Output."""
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured.update(json.loads(request.content.decode("utf-8")))
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": json.dumps(KANDIDAT_CONTOH)}}]},
        )

    klien = OpenAIClient(api_key="kunci-tes", transport=httpx.MockTransport(handler))
    klien.extract_transaction(
        text="beli bakso 5000",
        categories=KATEGORI,
        today=HARI_INI,
        timezone="Asia/Jakarta",
    )

    format_respons = captured["response_format"]
    assert format_respons["type"] == "json_schema"
    skema = format_respons["json_schema"]["schema"]
    # Mode strict OpenAI menuntut semua properti ada di ``required``.
    assert "amount_text" in skema["required"]
    assert skema["additionalProperties"] is False


def test_openai_ringkasan_kembali_teks_biasa() -> None:
    """Ringkasan tidak diubah jadi JSON — teksnya dikembalikan apa adanya."""
    respons = {"choices": [{"message": {"content": "Pengeluaranmu sedang naik."}}]}

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=respons)

    klien = OpenAIClient(api_key="kunci-tes", transport=httpx.MockTransport(handler))
    teks = klien.summarize(facts="Pengeluaran Rp 500.000", period_label="Desember")
    assert teks == "Pengeluaranmu sedang naik."


def test_claude_ringkasan_kembali_teks_biasa() -> None:
    """Ringkasan Claude juga teks biasa, bukan JSON."""
    respons = {"content": [{"type": "text", "text": "Pengeluaranmu sedang naik."}]}

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=respons)

    klien = ClaudeClient(api_key="kunci-tes", transport=httpx.MockTransport(handler))
    teks = klien.summarize(facts="Pengeluaran Rp 500.000", period_label="Desember")
    assert teks == "Pengeluaranmu sedang naik."


@pytest.mark.parametrize(
    "kelas_klien",
    [ClaudeClient, OpenAIClient],
)
def test_kunci_salah_ditolak_dengan_pesan_indonesia(kelas_klien: type) -> None:
    """Kode 401 dari provider mana pun jadi pesan yang jelas."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": {"message": "invalid key"}})

    klien = kelas_klien(api_key="kunci-tes", transport=httpx.MockTransport(handler))
    with pytest.raises(AIAuthError) as error_info:
        klien.summarize(facts="apa saja", period_label="Desember")
    assert "kunci" in error_info.value.message.lower()


@pytest.mark.parametrize(
    "kelas_klien",
    [ClaudeClient, OpenAIClient],
)
def test_kuota_habis_ditandai_sebagai_kuota(kelas_klien: type) -> None:
    """Kode 429 jadi error kuota, bukan error umum."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"error": {"message": "quota"}})

    klien = kelas_klien(api_key="kunci-tes", transport=httpx.MockTransport(handler))
    with pytest.raises(AIQuotaError):
        klien.summarize(facts="apa saja", period_label="Desember")


def test_kunci_kosong_menolak_dengan_pesan_jelas() -> None:
    """Tanpa kunci, klien menolak sebelum menghubungi jaringan."""

    def handler(request: httpx.Request) -> httpx.Response:  # pragma: no cover
        raise AssertionError("jaringan tidak boleh dihubungi tanpa kunci")

    for kelas_klien in (ClaudeClient, OpenAIClient):
        klien = kelas_klien(api_key="  ", transport=httpx.MockTransport(handler))
        assert klien.is_enabled() is False
        with pytest.raises(Exception) as error_info:
            klien.summarize(facts="apa saja", period_label="Desember")
        assert "manual" in str(error_info.value).lower()


# ---------------------------------------------------------------------------
# Header per-request
# ---------------------------------------------------------------------------


def _daftar(client: TestClient, email: str = "ai@contoh.com") -> dict[str, Any]:
    respons = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "sandi-panjang-123",
            "timezone": "Asia/Jakarta",
            "currency": "IDR",
        },
    )
    assert respons.status_code == 201, respons.text
    return respons.json()


def test_header_kunci_pengguna_dipakai_backend(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Kunci milik pengguna dipakai untuk ekstraksi, bukan kunci server."""
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()

    dipakai: dict[str, str] = {}

    class _KlienPengguna:
        provider_id = "claude"

        def is_enabled(self) -> bool:
            return True

        def extract_transaction(self, **kwargs: Any):
            dipakai["provider"] = self.provider_id
            from app.ai.schemas import ExtractionCandidate

            return ExtractionCandidate.model_validate(KANDIDAT_CONTOH)

        def summarize(self, *, facts: str, period_label: str) -> str:
            return "Ringkasan."

    monkeypatch.setattr(
        "app.api.deps.build_client",
        lambda provider, api_key, **kwargs: _KlienPengguna(),
    )

    akun = _daftar(client)
    respons = client.post(
        "/api/v1/transactions/parse",
        headers={
            "Authorization": f"Bearer {akun['access_token']}",
            "X-AI-Provider": "claude",
            "X-AI-Key": "kunci-pengguna",
        },
        json={"text": "beli bakso 5000"},
    )

    assert respons.status_code == 200, respons.text
    assert dipakai["provider"] == "claude"


def test_tanpa_header_kunci_ai_masih_tidak_aktif(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Tanpa kunci di server maupun di header, fitur AI tetap mati."""
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()

    akun = _daftar(client, email="tanpa-kunci@contoh.com")
    respons = client.post(
        "/api/v1/transactions/parse",
        headers={"Authorization": f"Bearer {akun['access_token']}"},
        json={"text": "beli bakso 5000"},
    )

    assert respons.status_code == 503, respons.text
    assert respons.json()["error"]["code"] == "AI_UNAVAILABLE"


def test_kunci_tidak_ikut_tersimpan_di_database(
    client: TestClient, engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Kunci API yang dikirim lewat header tidak pernah disimpan."""
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()

    class _KlienPengguna:
        provider_id = "claude"

        def is_enabled(self) -> bool:
            return True

        def extract_transaction(self, **kwargs: Any):
            from app.ai.schemas import ExtractionCandidate

            return ExtractionCandidate.model_validate(KANDIDAT_CONTOH)

        def summarize(self, *, facts: str, period_label: str) -> str:
            return "Ringkasan."

    monkeypatch.setattr(
        "app.api.deps.build_client",
        lambda provider, api_key, **kwargs: _KlienPengguna(),
    )

    akun = _daftar(client, email="simpan@contoh.com")
    respons = client.post(
        "/api/v1/transactions/parse",
        headers={
            "Authorization": f"Bearer {akun['access_token']}",
            "X-AI-Provider": "claude",
            "X-AI-Key": "kunci-rahasia-yang-tidak-boleh-tersimpan",
        },
        json={"text": "beli bakso 5000"},
    )
    assert respons.status_code == 200, respons.text

    # Tidak ada tabel yang menyimpan kunci API.
    with engine.connect() as koneksi:
        nama_tabel = [
            baris[0]
            for baris in koneksi.exec_driver_sql(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        ]
    assert not any("api_key" in nama or "ai_key" in nama for nama in nama_tabel)

    # Isi database juga tidak boleh memuat kunci itu.
    db_path = Path(engine.url.database)  # type: ignore[arg-type]
    assert "kunci-rahasia-yang-tidak-boleh-tersimpan" not in db_path.read_bytes().decode(
        "utf-8", errors="ignore"
    )


def test_kunci_tidak_masuk_log(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Kunci API tidak boleh masuk catatan log."""
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()

    class _KlienPengguna:
        provider_id = "claude"

        def is_enabled(self) -> bool:
            return True

        def extract_transaction(self, **kwargs: Any):
            from app.ai.schemas import ExtractionCandidate

            return ExtractionCandidate.model_validate(KANDIDAT_CONTOH)

        def summarize(self, *, facts: str, period_label: str) -> str:
            return "Ringkasan."

    monkeypatch.setattr(
        "app.api.deps.build_client",
        lambda provider, api_key, **kwargs: _KlienPengguna(),
    )

    akun = _daftar(client, email="log@contoh.com")
    with caplog.at_level("DEBUG"):
        client.post(
            "/api/v1/transactions/parse",
            headers={
                "Authorization": f"Bearer {akun['access_token']}",
                "X-AI-Provider": "claude",
                "X-AI-Key": "kunci-yang-tidak-boleh-muncul-di-log",
            },
            json={"text": "beli bakso 5000"},
        )

    assert "kunci-yang-tidak-boleh-muncul-di-log" not in caplog.text


def test_klien_mematuhi_kontrak_aiclient() -> None:
    """Semua klien memenuhi kontrak AIClient yang dipakai service."""
    for kelas_klien in (GeminiClient, ClaudeClient, OpenAIClient):
        klien = kelas_klien(api_key="kunci")
        assert isinstance(klien, AIClient)
        assert klien.is_enabled() is True
        assert klien.provider_id in {"gemini", "claude", "openai"}


# ---------------------------------------------------------------------------
# Suara online memakai kunci milik pengguna
# ---------------------------------------------------------------------------


def test_mode_suara_online_memakai_kunci_gemini_pengguna(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Kunci Gemini milik pengguna dipakai untuk mode suara online."""
    monkeypatch.setenv("STT_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()

    dipanggil: dict[str, Any] = {}

    class _GeminiSTTTiruan:
        def __init__(self, *, api_key: str, model: str, timeout_seconds: float) -> None:
            dipanggil["api_key"] = api_key
            dipanggil["model"] = model

        def transcribe(self, audio: bytes, *, filename: str):
            from app.stt.base import TranscriptionResult

            return TranscriptionResult(
                text="beli bakso 5000",
                provider="gemini",
                model="model-uji",
                language="id",
                duration_seconds=1.0,
            )

    monkeypatch.setattr(
        "app.api.v1.transactions.GeminiSTT",
        _GeminiSTTTiruan,
    )

    akun = _daftar(client, email="suara@contoh.com")
    respons = client.post(
        "/api/v1/transactions/transcribe",
        headers={
            "Authorization": f"Bearer {akun['access_token']}",
            "X-AI-Provider": "gemini",
            "X-AI-Key": "kunci-suara-pengguna",
        },
        files={"file": ("rekaman.wav", b"RIFF\x00\x00\x00\x00WAVE", "audio/wav")},
    )

    assert respons.status_code == 200, respons.text
    assert dipanggil["api_key"] == "kunci-suara-pengguna"


def test_mode_suara_lokal_tidak_pernah_memakai_kunci(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Mode lokal tetap offline — kunci AI tidak dipakai sama sekali."""
    monkeypatch.setenv("STT_PROVIDER", "local")
    get_settings.cache_clear()

    dipanggil: dict[str, Any] = {}

    class _PenyediaTiruan:
        provider = "local"

        def transcribe(self, audio: bytes, *, filename: str):
            from app.stt.base import TranscriptionResult

            return TranscriptionResult(
                text="beli bakso 5000",
                provider="local",
                model="tiruan",
                language="id",
                duration_seconds=1.0,
            )

    monkeypatch.setattr(
        "app.api.v1.transactions.buat_stt",
        lambda pengaturan=None: _PenyediaTiruan(),
    )
    monkeypatch.setattr(
        "app.api.v1.transactions.GeminiSTT",
        lambda **kwargs: dipanggil.update(kwargs),
    )

    akun = _daftar(client, email="lokal@contoh.com")
    respons = client.post(
        "/api/v1/transactions/transcribe",
        headers={
            "Authorization": f"Bearer {akun['access_token']}",
            "X-AI-Provider": "gemini",
            "X-AI-Key": "kunci-suara-pengguna",
        },
        files={"file": ("rekaman.wav", b"RIFF\x00\x00\x00\x00WAVE", "audio/wav")},
    )

    assert respons.status_code == 200, respons.text
    # GeminiSTT tidak pernah dibuat untuk mode lokal.
    assert dipanggil == {}


# ---------------------------------------------------------------------------
# Fallback otomatis model Gemini
# ---------------------------------------------------------------------------


def test_gemini_fallback_saat_model_utama_503() -> None:
    """Jika model utama membalas 503, klien langsung beralih ke model cadangan."""
    model_dipanggil: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        model_dipanggil.append(str(request.url))
        if "gemini-3.1-flash-lite" in str(request.url):
            return httpx.Response(503, json={"error": {"message": "high demand"}})
        return httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": json.dumps(KANDIDAT_CONTOH)}]}}]},
        )

    klien = GeminiClient(
        api_key="kunci-tes",
        model="gemini-3.1-flash-lite",
        transport=httpx.MockTransport(handler),
    )
    kandidat = klien.extract_transaction(
        text="beli bakso 5000",
        categories=KATEGORI,
        today=HARI_INI,
        timezone="Asia/Jakarta",
    )

    assert kandidat.amount_text == "5000"
    assert len(model_dipanggil) == 2
    assert "gemini-3.1-flash-lite" in model_dipanggil[0]
    assert "gemini-flash-lite-latest" in model_dipanggil[1]


def test_gemini_fallback_saat_model_utama_timeout() -> None:
    """Jika model utama timeout, klien langsung mencoba model cadangan."""
    model_dipanggil: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        model_dipanggil.append(str(request.url))
        if len(model_dipanggil) == 1:
            raise httpx.ReadTimeout("timeout simulasi", request=request)
        return httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": json.dumps(KANDIDAT_CONTOH)}]}}]},
        )

    klien = GeminiClient(
        api_key="kunci-tes",
        model="gemini-3.1-flash-lite",
        transport=httpx.MockTransport(handler),
    )
    kandidat = klien.extract_transaction(
        text="beli bakso 5000",
        categories=KATEGORI,
        today=HARI_INI,
        timezone="Asia/Jakarta",
    )

    assert kandidat.amount_text == "5000"
    assert len(model_dipanggil) == 2


def test_gemini_tidak_fallback_saat_auth_error() -> None:
    """Error 401 langsung gagal tanpa menghabiskan percobaan ke model cadangan."""
    model_dipanggil: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        model_dipanggil.append(str(request.url))
        return httpx.Response(401, json={"error": {"message": "invalid key"}})

    klien = GeminiClient(
        api_key="kunci-salah",
        model="gemini-3.1-flash-lite",
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(AIAuthError):
        klien.extract_transaction(
            text="beli bakso 5000",
            categories=KATEGORI,
            today=HARI_INI,
            timezone="Asia/Jakarta",
        )

    assert len(model_dipanggil) == 1


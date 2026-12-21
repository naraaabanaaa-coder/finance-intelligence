"""Tes transkripsi suara (STT).

Yang diuji:

- berkas dengan format salah ditolak dengan pesan bahasa Indonesia;
- berkas terlalu besar ditolak;
- berkas rusak tidak membuat server berhenti;
- model **dimuat sekali**, bukan setiap permintaan;
- teks hasil transkripsi **tidak pernah** langsung disimpan sebagai transaksi;
- mode Gemini (opsional) memakai transport tiruan, jadi tes tidak butuh
  internet maupun kunci API.

Tuas model sungguhan (faster-whisper) dipakai di satu tes integrasi yang
hanya jalan kalau modelnya sudah ada di cache atau ``STT_RUN_MODEL_TEST=1``
diatur. Tes integrasi itulah yang downloading model ``tiny`` (sekitar 75 MB)
kalau belum ada di cache.

Berkas audio contoh ada di ``tests/fixtures/audio/*.wav`` — rekaman berbahasa
Indonesia dari dataset FLEURS (lisensi CC BY 4.0).
"""

from __future__ import annotations

import os
import sys
import types
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.services import stt_service
from app.stt import buat_stt, muat_model, reset_cache_model
from app.stt.base import STTError, TranscriptionResult
from app.stt.gemini_stt import GeminiSTT
from app.stt.whisper_local import LocalWhisperSTT, perangkat_default
from tests.conftest import PASSWORD_CONTOH

# Folder berkas audio contoh.
FOLDER_AUDIO = Path(__file__).parent / "fixtures" / "audio"

# Berkas contoh: rekaman bahasa Indonesia yang menyebut uang.
BERKAS_UANG = FOLDER_AUDIO / "rekaman_uang.wav"

# Berkas contoh: rekaman yang menyebut angka (delapan dan tiga puluh).
BERKAS_ANGKA = FOLDER_AUDIO / "rekaman_angka.wav"

# Teks yang dipakai model tiruan.
TEKS_TIRUAN = "makan bakso lima puluh ribu"


# ---------------------------------------------------------------------------
# Model dan penyedia tiruan
# ---------------------------------------------------------------------------


@dataclass
class SegmenTiruan:
    """Segmen transkripsi tiruan."""

    text: str


class InfoTiruan:
    """Informasi hasil transkripsi tiruan."""

    def __init__(self, language: str = "id", duration: float = 3.5) -> None:
        self.language = language
        self.duration = duration


class ModelTiruan:
    """Model tiruan yang menirukan ``faster_whisper.WhisperModel``.

    ``gagal=True`` membuat pemanggilan model melempar kesalahan, untuk menguji
    bahwa berkas yang rusak tidak membuat server berhenti.
    """

    def __init__(self, teks: str = TEKS_TIRUAN, *, gagal: bool = False) -> None:
        self.teks = teks
        self.gagal = gagal
        self.panggilan: list[Any] = []

    def transcribe(
        self,
        audio: Any,
        language: str | None = None,
        beam_size: int = 5,
        vad_filter: bool = True,
    ) -> tuple[list[SegmenTiruan], InfoTiruan]:
        self.panggilan.append(audio)
        if self.gagal:
            raise RuntimeError("berkas audio rusak")
        return [SegmenTiruan(self.teks)], InfoTiruan()


class PenyediaTiruan:
    """Penyedia STT tiruan yang dipakai di endpoint."""

    provider = "local"

    def __init__(self, teks: str = TEKS_TIRUAN) -> None:
        self.teks = teks

    def transcribe(self, audio: bytes, *, filename: str) -> TranscriptionResult:
        return TranscriptionResult(
            text=self.teks,
            provider=self.provider,
            model="tiruan",
            language="id",
            duration_seconds=3.5,
        )


def _loader_tiruan(model: ModelTiruan, hitungan: list[str]):
    """Buat fungsi pemuat model tiruan yang mencatat pemanggilannya."""

    def loader(*, nama_model: str, perangkat: str, tipe_komputasi: str):
        hitungan.append(f"{nama_model}|{perangkat}|{tipe_komputasi}")
        return model

    return loader


# ---------------------------------------------------------------------------
# Validasi berkas
# ---------------------------------------------------------------------------


def test_format_bukan_audio_ditolak() -> None:
    """Berkas dengan ekstensi yang tidak didukung ditolak."""
    with pytest.raises(STTError) as error_info:
        stt_service.periksa_format("catatan.txt", settings=get_settings())

    assert error_info.value.status_code == 415
    assert "Format berkas" in error_info.value.message


def test_nama_berkas_tanpa_ekstensi_ditolak() -> None:
    """Berkas tanpa ekstensi ditolak, bukan dianggap bebas."""
    with pytest.raises(STTError) as error_info:
        stt_service.periksa_format("rekaman", settings=get_settings())

    assert error_info.value.status_code == 415


def test_ukuran_terlalu_besar_ditolak() -> None:
    """Berkas di atas batas ukuran ditolak."""
    pengaturan = get_settings()
    with pytest.raises(STTError) as error_info:
        stt_service.periksa_ukuran(pengaturan.stt_max_upload_bytes + 1, settings=pengaturan)

    assert error_info.value.status_code == 413
    assert "terlalu besar" in error_info.value.message


def test_berkas_kosong_ditolak() -> None:
    """Berkas kosong ditolak."""
    with pytest.raises(STTError) as error_info:
        stt_service.periksa_ukuran(0, settings=get_settings())

    assert error_info.value.status_code == 422
    assert "kosong" in error_info.value.message


# ---------------------------------------------------------------------------
# Penyedia lokal
# ---------------------------------------------------------------------------


def test_transkripsi_dengan_model_tiruan() -> None:
    """Teks hasil transkripsi dikembalikan apa adanya."""
    model = ModelTiruan()
    penyedia = LocalWhisperSTT(model_size="tiny", device="cpu", loader=_loader_tiruan(model, []))

    hasil = penyedia.transcribe(BERKAS_UANG.read_bytes(), filename="rekaman_uang.wav")

    assert hasil.text == TEKS_TIRUAN
    assert hasil.provider == "local"
    assert hasil.language == "id"
    assert hasil.duration_seconds == 3.5


def test_teks_kosong_ditolak_oleh_layanan() -> None:
    """Rekaman tanpa suara yang dikenali ditolak dengan pesan jelas."""

    class PenyediaKosong:
        provider = "local"

        def transcribe(self, audio: bytes, *, filename: str) -> TranscriptionResult:
            return TranscriptionResult(
                text="   ",
                provider="local",
                model="tiruan",
                language="id",
            )

    with pytest.raises(STTError) as error_info:
        stt_service.transkripsi(b"data", nama_berkas="rekaman.wav", penyedia=PenyediaKosong())

    assert error_info.value.status_code == 422
    assert "Tidak ada suara" in error_info.value.message


def test_berkas_rusak_ditangani_bukan_menggagalkan_server() -> None:
    """Model yang melempar kesalahan tidak boleh membuat server berhenti."""
    model = ModelTiruan(gagal=True)
    penyedia = LocalWhisperSTT(model_size="tiny", device="cpu", loader=_loader_tiruan(model, []))

    with pytest.raises(STTError) as error_info:
        penyedia.transcribe(b"bukan audio", filename="rusak.wav")

    assert error_info.value.status_code == 422
    assert "tidak bisa dibaca" in error_info.value.message


def test_model_dimuat_sekali_saja(monkeypatch: pytest.MonkeyPatch) -> None:
    """Model dimuat sekali lalu dipakai bersama, bukan setiap permintaan."""
    reset_cache_model()

    modul_tiruan = types.ModuleType("faster_whisper")

    class WhisperModelTiruan:
        """Model tiruan yang mencatat kapan ia dibuat."""

        dibuat: list[str] = []

        def __init__(self, nama: str, device: str, compute_type: str) -> None:
            WhisperModelTiruan.dibuat.append(f"{nama}|{device}|{compute_type}")

    modul_tiruan.WhisperModel = WhisperModelTiruan  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "faster_whisper", modul_tiruan)

    try:
        pertama = muat_model(nama_model="tiny", perangkat="cpu", tipe_komputasi="int8")
        kedua = muat_model(nama_model="tiny", perangkat="cpu", tipe_komputasi="int8")

        assert pertama is kedua
        assert len(WhisperModelTiruan.dibuat) == 1
    finally:
        reset_cache_model()


def test_perangkat_default_cpu_kalau_tanpa_cuda() -> None:
    """Tanpa CUDA, model dijalankan di CPU."""
    assert perangkat_default("auto") == "cpu"
    assert perangkat_default("cpu") == "cpu"


def test_penyedia_asing_dikenal_dan_ditolak() -> None:
    """Penyedia yang tidak dikenal ditolak dengan pesan jelas."""
    pengaturan = get_settings().model_copy(update={"stt_provider": "tidak-dikenal"})

    with pytest.raises(STTError) as error_info:
        buat_stt(pengaturan)

    assert error_info.value.status_code == 503


# ---------------------------------------------------------------------------
# Gemini (opsional, memakai transport tiruan)
# ---------------------------------------------------------------------------


def test_gemini_mengembalikan_teks() -> None:
    """Mode Gemini mengirim biner mentah, URI penuh, dan MIME sesuai ekstensi."""
    import json

    captured: dict[str, Any] = {}
    jawaban_upload = {
        "file": {"uri": "https://generativelanguage.googleapis.com/v1beta/files/abc123"}
    }
    jawaban_generate = {"candidates": [{"content": {"parts": [{"text": TEKS_TIRUAN}]}}]}

    def handler(request: httpx.Request) -> httpx.Response:
        if "/upload" in request.url.path:
            captured["upload_content_type"] = request.headers.get("content-type")
            captured["upload_body"] = request.content
            return httpx.Response(200, json=jawaban_upload)
        captured["generate_body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json=jawaban_generate)

    transporter = httpx.MockTransport(handler)
    penyedia = GeminiSTT(api_key="kunci-uji", transport=transporter)

    hasil = penyedia.transcribe(b"ID3\x00\x00", filename="rekaman.mp3")

    assert hasil.text == TEKS_TIRUAN
    assert hasil.provider == "gemini"
    assert captured["upload_content_type"] == "audio/mpeg"
    assert captured["upload_body"] == b"ID3\x00\x00"
    file_data = captured["generate_body"]["contents"][0]["parts"][1]["file_data"]
    assert file_data["mime_type"] == "audio/mpeg"
    assert file_data["file_uri"] == "https://generativelanguage.googleapis.com/v1beta/files/abc123"


def test_gemini_tanpa_kunci_menolak_dengan_pesan_jelas() -> None:
    """Tanpa kunci API, mode online ditolak dengan pesan Indonesia."""
    penyedia = GeminiSTT(api_key="   ")

    with pytest.raises(STTError) as error_info:
        penyedia.transcribe(b"RIFF\x00\x00", filename="rekaman.wav")

    assert error_info.value.status_code == 503
    assert "GEMINI_API_KEY" in error_info.value.message


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------


def _daftar(client: TestClient) -> dict[str, str]:
    """Daftarkan pengguna dan kembalikan token-nya."""
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "sari@contoh.com", "password": PASSWORD_CONTOH, "display_name": "Sari"},
    )
    assert response.status_code == 201, response.text
    return {"access_token": response.json()["access_token"]}


def _header(token: str) -> dict[str, str]:
    """Header Authorization."""
    return {"Authorization": f"Bearer {token}"}


def test_endpoint_transkripsi_mengembalikan_teks(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Endpoint mengembalikan teks dan menandai bahwa teks belum disimpan."""
    monkeypatch.setattr(
        "app.api.v1.transactions.buat_stt", lambda pengaturan=None: PenyediaTiruan()
    )
    token = _daftar(client)["access_token"]

    response = client.post(
        "/api/v1/transactions/transcribe",
        headers=_header(token),
        files={"file": ("rekaman.wav", BERKAS_UANG.read_bytes(), "audio/wav")},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["text"] == TEKS_TIRUAN
    assert body["provider"] == "local"
    assert body["saved"] is False
    assert "koreksi" in body["message"].lower()


def test_endpoint_transkripsi_tidak_menyimpan_transaksi(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Hasil transkripsi tidak pernah langsung jadi transaksi."""
    monkeypatch.setattr(
        "app.api.v1.transactions.buat_stt", lambda pengaturan=None: PenyediaTiruan()
    )
    token = _daftar(client)["access_token"]

    client.post(
        "/api/v1/transactions/transcribe",
        headers=_header(token),
        files={"file": ("rekaman.wav", BERKAS_UANG.read_bytes(), "audio/wav")},
    )

    daftar = client.get("/api/v1/transactions", headers=_header(token))
    assert daftar.status_code == 200, daftar.text
    assert daftar.json()["items"] == []


def test_endpoint_menolak_format_salah(client: TestClient) -> None:
    """Berkas dengan format salah ditolak dengan pesan bahasa Indonesia."""
    token = _daftar(client)["access_token"]

    response = client.post(
        "/api/v1/transactions/transcribe",
        headers=_header(token),
        files={"file": ("catatan.txt", b"ini bukan audio", "text/plain")},
    )

    assert response.status_code == 415, response.text
    assert "Format berkas" in response.json()["error"]["message"]


def test_endpoint_menolak_berkas_terlalu_besar(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Berkas di atas batas ukuran ditolak."""
    monkeypatch.setenv("STT_MAX_UPLOAD_BYTES", "1000")
    get_settings.cache_clear()
    token = _daftar(client)["access_token"]

    response = client.post(
        "/api/v1/transactions/transcribe",
        headers=_header(token),
        files={"file": ("besar.wav", b"0" * 5000, "audio/wav")},
    )

    assert response.status_code == 413, response.text
    assert "terlalu besar" in response.json()["error"]["message"]


def test_endpoint_menolak_tanpa_login(client: TestClient) -> None:
    """Endpoint transkripsi hanya untuk pengguna yang sudah masuk."""
    response = client.post(
        "/api/v1/transactions/transcribe",
        files={"file": ("rekaman.wav", BERKAS_UANG.read_bytes(), "audio/wav")},
    )

    assert response.status_code == 401, response.text


# ---------------------------------------------------------------------------
# Integrasi dengan model sungguhan
# ---------------------------------------------------------------------------


@pytest.mark.skipif(
    not os.getenv("STT_RUN_MODEL_TEST"),
    reason="Butuh model faster-whisper (atur STT_RUN_MODEL_TEST=1 untuk menjalankan)",
)
def test_transkripsi_bahasa_indonesia_dengan_model_asli() -> None:
    """Rekaman contoh bahasa Indonesia menghasilkan teks yang bisa dibaca.

    Model yang dipakai ``base`` (sekitar 145 MB). Model ``small`` yang jadi
    bawaan aplikasi lebih akurat, tapi ``base`` cukup untuk membuktikan alur
    local benar-benar bekerja tanpa internet.
    """
    reset_cache_model()
    penyedia = LocalWhisperSTT(model_size="base", language="id", device="cpu")

    hasil = penyedia.transcribe(BERKAS_UANG.read_bytes(), filename="rekaman_uang.wav")

    assert hasil.text
    # "Uang dapat ditukar di satu-satunya bank ..." — yang diperiksa adalah
    # kata yang paling konsisten dari model whisper apa pun.
    assert "ditukar" in hasil.text.lower()
    assert hasil.language.startswith("id")


@pytest.mark.skipif(
    not os.getenv("STT_RUN_MODEL_TEST"),
    reason="Butuh model faster-whisper (atur STT_RUN_MODEL_TEST=1 untuk menjalankan)",
)
def test_angka_dalam_rekaman_ditemukan() -> None:
    """Angka yang diucapkan di rekaman ikut terbaca sebagai teks."""
    reset_cache_model()
    penyedia = LocalWhisperSTT(model_size="base", language="id", device="cpu")

    hasil = penyedia.transcribe(BERKAS_ANGKA.read_bytes(), filename="rekaman_angka.wav")

    assert hasil.text
    # Rekaman menyebut "hingga 30 orang".
    assert "30" in hasil.text

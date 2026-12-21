"""Transkripsi suara lokal dengan faster-whisper.

Ini penyedia STT **default**: berjalan di komputer sendiri, tanpa internet
setelah model terunduh sekali, dan tanpa biaya.

Yang dijaga modul ini:

- model **dimuat sekali** lalu dipakai bersama (bukan diunduh ulang setiap
  permintaan);
- model yang belum ada di cache akan diunduh dari Hugging Face pada pemakaian
  pertama — setelah itu bisa dijalankan **tanpa internet**;
- berkas audio yang rusak tidak membuat server berhenti: errornya ditangkap
  dan diterjemahkan menjadi pesan bahasa Indonesia;
- hasilnya apa adanya. Tidak ada angka yang ditebak, dan tidak ada transaksi
  yang disimpan di sini.
"""

from __future__ import annotations

import tempfile
import threading
from pathlib import Path
from typing import Any, Protocol

from app.stt.base import STTError, TranscriptionResult


class ModelLoader(Protocol):
    """Tipe fungsi pemuat model.

    Dipisah supaya tes bisa memakai model tiruan tanpa mengunduh apa pun.
    """

    def __call__(self, *, nama_model: str, perangkat: str, tipe_komputasi: str) -> Any: ...


# Cache model yang sudah dimuat: (nama_model, perangkat, tipe_komputasi).
# Kunci penting, supaya permintaan dengan model berbeda tidak saling menimpa.
_CACHE_MODEL: dict[tuple[str, str, str], Any] = {}
_CACHE_LOCK = threading.Lock()


def reset_cache_model() -> None:
    """Kosongkan cache model. Dipakai tes."""
    with _CACHE_LOCK:
        _CACHE_MODEL.clear()


def perangkat_default(permintaan: str) -> str:
    """Ubah permintaan perangkat menjadi nilai yang diterima ctranslate2.

    ``auto`` berarti: pakai CUDA kalau ada, kalau tidak pakai CPU.
    """
    nilai = (permintaan or "auto").strip().lower()
    if nilai in {"", "auto"}:
        try:
            import ctranslate2

            if ctranslate2.get_cuda_device_count() > 0:
                return "cuda"
        except Exception:  # noqa: BLE001 - tanpa CUDA berarti CPU
            return "cpu"
        return "cpu"
    if nilai == "cuda":
        return "cuda"
    return "cpu"


def muat_model(
    *,
    nama_model: str,
    perangkat: str = "cpu",
    tipe_komputasi: str = "int8",
) -> Any:
    """Muat (atau ambil dari cache) model faster-whisper.

    Model dimuat **sekali** per kombinasi nama/perangkat/tipe. Permintaan
    berikutnya memakai objek yang sama, jadi tidak ada biaya memuat berulang.
    """
    kunci = (nama_model, perangkat, tipe_komputasi)
    model = _CACHE_MODEL.get(kunci)
    if model is not None:
        return model

    with _CACHE_LOCK:
        model = _CACHE_MODEL.get(kunci)
        if model is not None:
            return model

        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise STTError(
                "Paket faster-whisper belum terpasang, jadi suara lokal belum bisa diproses. "
                "Mohon jalankan: pip install faster-whisper",
                status_code=503,
            ) from exc

        try:
            model = WhisperModel(
                nama_model,
                device=perangkat,
                compute_type=tipe_komputasi,
            )
        except Exception as exc:  # noqa: BLE001 - pesan disiapkan di bawah
            raise STTError(
                f"Model suara '{nama_model}' belum bisa dimuat. "
                "Periksa koneksi internet untuk sekali unduhan, "
                "atau ganti STT_MODEL di konfigurasi.",
                status_code=503,
            ) from exc

        _CACHE_MODEL[kunci] = model
        return model


def _decode_audio(berkas: Path) -> Any:
    """Ubah berkas audio menjadi larik suara 16 kHz mono.

    Decode dilakukan di sini, bukan di dalam faster-whisper, karena
    faster-whisper 1.2.1 memakai parameter ``metadata_errors`` yang sudah
    dihapus pada versi ``av`` yang lebih baru. Dengan decode sendiri, backend
    tidak bergantung pada satu versi ``av`` tertentu.

    Hasilnya larik ``float32`` mono 16 kHz — bentuk yang diharapkan
    faster-whisper kalau diberi larik, bukan nama berkas.
    """
    import av
    import numpy as np

    wadah = av.open(str(berkas), mode="r")
    try:
        resampler = av.audio.resampler.AudioResampler(format="s16", layout="mono", rate=16000)
        potongan: list[Any] = []
        for bingkai in wadah.decode(audio=0):
            for bingkai_baru in resampler.resample(bingkai):
                potongan.append(bingkai_baru.to_ndarray())
        # Bingkai terakhir bisa tertinggal kalau jumlahnya tidak habis dibagi
        # kelipatan ukuran resampler.
        for bingkai_baru in resampler.resample(None):
            potongan.append(bingkai_baru.to_ndarray())
    finally:
        wadah.close()

    if not potongan:
        return np.zeros(0, dtype=np.float32)

    gabungan = np.concatenate([bagian.reshape(-1) for bagian in potongan])
    return gabungan.astype(np.float32) / 32768.0


class LocalWhisperSTT:
    """Penyedia STT lokal berbasis faster-whisper."""

    provider = "local"

    def __init__(
        self,
        *,
        model_size: str = "small",
        language: str = "id",
        device: str = "auto",
        compute_type: str = "int8",
        loader: ModelLoader | None = None,
    ) -> None:
        self.model_size = model_size
        self.language = language
        self.device = perangkat_default(device)
        self.compute_type = compute_type
        self._loader = loader or muat_model

    def _ambil_model(self) -> Any:
        """Ambil model dari cache (dimuat sekali saja)."""
        return self._loader(
            nama_model=self.model_size,
            perangkat=self.device,
            tipe_komputasi=self.compute_type,
        )

    def transcribe(self, audio: bytes, *, filename: str = "rekaman.wav") -> TranscriptionResult:
        """Transkripsikan isi berkas audio menjadi teks.

        Hasilnya dikembalikan apa adanya. Tidak ada yang disimpan ke database.
        """
        if not audio:
            raise STTError("Berkas audio kosong.")

        model = self._ambil_model()

        suffix = Path(filename).suffix.lower() or ".wav"
        with tempfile.TemporaryDirectory(prefix="stt-") as folder:
            berkas = Path(folder) / f"audio{suffix}"
            berkas.write_bytes(audio)
            try:
                suara = _decode_audio(berkas)
                segmen, info = model.transcribe(
                    suara,
                    language=self.language or None,
                    beam_size=5,
                    vad_filter=True,
                )
                bagian = list(segmen)
            except STTError:
                raise
            except Exception as exc:  # noqa: BLE001 - pesan disiapkan di bawah
                raise STTError(
                    "Berkas audio tidak bisa dibaca. Mohon pastikan berkasnya "
                    "adalah rekaman suara yang tidak rusak.",
                    status_code=422,
                ) from exc

        teks = " ".join((item.text or "").strip() for item in bagian).strip()
        durasi = getattr(info, "duration", None)

        return TranscriptionResult(
            text=teks,
            provider=self.provider,
            model=self.model_size,
            language=getattr(info, "language", None) or self.language,
            duration_seconds=float(durasi) if durasi else None,
        )


__all__ = [
    "LocalWhisperSTT",
    "ModelLoader",
    "muat_model",
    "perangkat_default",
    "reset_cache_model",
]

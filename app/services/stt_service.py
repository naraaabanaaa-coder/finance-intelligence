"""Aturan bisnis untuk transkripsi suara.

Modul ini yang menentukan **berkas apa yang boleh** masuk:

- format berkas audio yang diterima;
- batas ukuran unggahan;
- apa yang terjadi kalau berkasnya rusak atau kosong.

Yang **tidak** ada di sini: pemanggilan model. Transkripsinya dilakukan oleh
paket ``app/stt/``, dan hasilnya selalu dikembalikan ke pengguna untuk
dikoreksi — modul ini tidak pernah menyimpan apa pun.
"""

from __future__ import annotations

from pathlib import Path

from app.core.config import Settings, get_settings
from app.core.errors import ErrorCode
from app.stt.base import SpeechToText, STTError, TranscriptionResult

# Toleransi ukuran: berkas dibaca sedikit lebih besar dari batas, supaya
# berkas yang persis di atas batas bisa ditolak dengan jelas, bukan karena
# pemotongan diam-diam.
TOLERANSI_BACA = 1


def periksa_format(nama_berkas: str, *, settings: Settings | None = None) -> str:
    """Periksa ekstensi berkas audio dan kembalikan ekstensinya.

    Format yang diterima diatur lewat ``STT_ALLOWED_EXTENSIONS``.
    """
    konfigurasi = settings or get_settings()
    boleh = ", ".join(sorted(konfigurasi.stt_allowed_extension_set))
    suffix = Path(nama_berkas or "").suffix.lower()
    if not suffix:
        raise STTError(
            f"Nama berkas harus punya ekstensi format audio ({boleh}).",
            code=ErrorCode.VALIDATION_ERROR,
            status_code=415,
        )
    if suffix not in konfigurasi.stt_allowed_extension_set:
        raise STTError(
            f"Format berkas '{suffix}' belum didukung. Format yang bisa dipakai: {boleh}.",
            code=ErrorCode.VALIDATION_ERROR,
            status_code=415,
        )
    return suffix


def periksa_ukuran(ukuran: int, *, settings: Settings | None = None) -> None:
    """Periksa ukuran berkas audio terhadap batas unggahan."""
    konfigurasi = settings or get_settings()
    if ukuran <= 0:
        raise STTError("Berkas audio kosong.")
    if ukuran > konfigurasi.stt_max_upload_bytes:
        maks_mb = konfigurasi.stt_max_upload_bytes / 1_000_000
        raise STTError(
            f"Berkas audio terlalu besar. Maksimal {maks_mb:.0f} MB per rekaman. "
            "Mohon rekam durasi yang lebih pendek.",
            code=ErrorCode.VALIDATION_ERROR,
            status_code=413,
        )


def periksa_berkas(nama_berkas: str, ukuran: int, *, settings: Settings | None = None) -> str:
    """Periksa format dan ukuran berkas sekaligus.

    Mengembalikan ekstensi berkas kalau semuanya benar.
    """
    suffix = periksa_format(nama_berkas, settings=settings)
    periksa_ukuran(ukuran, settings=settings)
    return suffix


def transkripsi(
    audio: bytes,
    *,
    nama_berkas: str,
    penyedia: SpeechToText,
) -> TranscriptionResult:
    """Transkripsikan isi berkas audio dan kembalikan hasilnya apa adanya.

    Tidak ada yang disimpan. Hasilnya dikembalikan ke pengguna supaya bisa
    dikoreksi sebelum dipakai.
    """
    if not audio:
        raise STTError("Berkas audio kosong.")

    hasil = penyedia.transcribe(audio, filename=nama_berkas)

    if hasil.is_empty:
        raise STTError(
            "Tidak ada suara yang bisa dikenali dalam rekaman ini. "
            "Mohon periksa mikrofon, atau catat transaksi secara teks.",
            status_code=422,
        )

    return hasil


__all__ = [
    "TOLERANSI_BACA",
    "periksa_berkas",
    "periksa_format",
    "periksa_ukuran",
    "transkripsi",
]

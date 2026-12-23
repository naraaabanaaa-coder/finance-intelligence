"""Konfigurasi aplikasi.

Semua nilai dibaca dari variabel lingkungan (berkas ``.env``). Berkas ``.env``
tidak pernah di-commit; contohnya ada di ``.env.example``.

Aturan proyek: rahasia hanya boleh berada di ``.env``. Jangan menuliskan nilai
rahasia di dalam kode, di dalam berkas ini, atau di dalam tes.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Panjang minimum SECRET_KEY, dalam byte. Standar yang umum dipakai untuk
# HMAC-SHA256 adalah kunci minimal 32 byte.
MIN_SECRET_KEY_BYTES = 32


class Settings(BaseSettings):
    """Nilai konfigurasi aplikasi.

    Setiap kolom di bawah ini punya padanan nama di ``.env``. Nama variabel
    lingkungan ditulis dengan huruf besar, contoh ``APP_PORT`` untuk ``app_port``.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Aplikasi ---
    app_name: str = "Finance Intelligence AI"
    app_env: str = "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    app_timezone: str = "Asia/Jakarta"

    # --- Database ---
    # Belum dipakai pada Tahap 2 (belum ada model). Sudah dibaca sekarang supaya
    # berkas .env yang sama tetap berlaku saat Tahap 3 dimulai.
    database_url: str = "sqlite:///./data/finance.db"
    # Opsional: URL langsung (tanpa PgBouncer pooler) untuk migrasi Alembic di Neon.
    database_url_unpooled: str = ""

    # --- Keamanan ---
    # Nilai contoh dari .env.example sengaja dikenali supaya aplikasi memberi
    # peringatan kalau pengguna lupa menggantinya. Nilainya sama persis dengan
    # yang tertulis di .env.example.
    secret_key: str = "ubah-dengan-nilai-acak-panjang-minimal-32-byte"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 14

    # --- AI (LLM) ---
    # Hanya untuk ekstraksi teks dan ringkasan. Tidak untuk menghitung uang.
    # Kosong berarti fitur AI dimatikan; aplikasi tetap berjalan dengan input manual.
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.1-flash-lite"
    llm_max_requests_per_day: int = Field(default=200, ge=0)
    # Batas waktu satu panggilan AI, dalam detik. Pendek supaya aplikasi
    # tidak menggantung saat jaringan lambat.
    llm_timeout_seconds: float = Field(default=15.0, gt=0, le=120)
    # Panjang maksimum teks yang boleh dikirim ke AI. Mencegah prompt injecting
    # yang sangat panjang dan menghemat biaya.
    llm_max_text_length: int = Field(default=500, ge=10, le=4000)

    # --- Speech-to-text ---
    # Penyedia transkripsi: "local" (faster-whisper, offline, default) atau
    # "gemini" (online, opsional).
    stt_provider: str = "local"
    # Ukuran model faster-whisper: tiny, base, small, medium, large-v3.
    # Ukuran unduhannya berbeda-beda; tiny sekitar 75 MB, small sekitar 486 MB.
    stt_model: str = "small"
    # Bahasa yang dikenali model. Default bahasa Indonesia.
    stt_language: str = "id"
    # Perangkat yang dipakai: "cpu" atau "cuda". "auto" mencoba CUDA lalu CPU.
    stt_device: str = "auto"
    # Tipe komputasi: "int8" (ringan untuk CPU), "float16", "float32".
    stt_compute_type: str = "int8"
    # Batas ukuran berkas audio yang boleh diunggah, dalam byte.
    stt_max_upload_bytes: int = Field(default=15_000_000, ge=1000)
    # Format berkas audio yang diterima, dipisah tanda koma.
    stt_allowed_extensions: str = ".wav,.mp3,.m4a,.ogg,.oga,.opus,.webm,.flac"
    # Batas waktu satu proses transkripsi, dalam detik.
    stt_timeout_seconds: float = Field(default=120.0, gt=0, le=1800)

    @property
    def stt_allowed_extension_set(self) -> set[str]:
        """Format berkas audio yang diterima, dalam huruf kecil dan ber titik."""
        return {
            item.strip().lower() for item in self.stt_allowed_extensions.split(",") if item.strip()
        }

    @property
    def is_development(self) -> bool:
        """True kalau aplikasi berjalan di mode pengembangan."""
        return self.app_env.lower() in {"development", "dev", "local"}

    @property
    def is_placeholder_secret(self) -> bool:
        """True kalau SECRET_KEY masih berisi nilai contoh dari .env.example.

        Dipakai untuk memperingatkan pengguna. Belum menghentikan aplikasi,
        karena Tahap 2 belum memakai token apa pun.
        """
        return self.secret_key.strip() in {"", "ubah-dengan-nilai-acak-panjang-minimal-32-byte"}

    @property
    def secret_key_too_short(self) -> bool:
        """True kalau SECRET_KEY lebih pendek dari yang aman.

        Standar yang umum dipakai untuk HMAC-SHA256 adalah kunci minimal 32
        byte. Kunci yang lebih pendek tidak otomatis tidak aman, tapi yang
        direkomendasikan adalah minimal 32 byte, jadi kami sarankan yang sama.
        """
        return len(self.secret_key.encode("utf-8")) < MIN_SECRET_KEY_BYTES


@lru_cache
def get_settings() -> Settings:
    """Ambil konfigurasi (dibuat sekali, lalu disimpan di memori).

    Dibuat sekali supaya berkas ``.env`` tidak dibaca ulang berulang kali dan
    supaya seluruh aplikasi memakai nilai yang sama. Di dalam tes, panggil
    ``get_settings.cache_clear()`` kalau perlu memuat ulang konfigurasi.
    """
    return Settings()

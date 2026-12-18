"""Bentuk data untuk transaksi keuangan.

Semua validasi uang yang bisa diperiksa secara deterministik ada di lapisan
layanan (``app/services/transaction_service.py``), bukan di sini. Alasannya:
pesan error yang sampai ke pengguna harus dalam bahasa Indonesia yang jelas,
misalnya "Jumlah transaksi harus lebih dari nol."
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class TransactionType(StrEnum):
    """Jenis transaksi: pemasukan atau pengeluaran."""

    INCOME = "income"
    EXPENSE = "expense"


class InputMethod(StrEnum):
    """Cara transaksi dimasukkan."""

    TEXT = "text"
    VOICE = "voice"
    MANUAL = "manual"


# Label dalam bahasa Indonesia. Ditaruh di luar kelas enum dengan sengaja:
# sejak Python 3.13, dict di dalam body enum dianggap sebagai namespace anggota
# baru, bukan nilai biasa.
TRANSACTION_TYPE_LABELS_ID: dict[str, str] = {
    "income": "Pemasukan",
    "expense": "Pengeluaran",
}

# Label status transaksi untuk ditampilkan ke pengguna.
TRANSACTION_STATUS_LABELS_ID: dict[str, str] = {
    "draft": "Belum disimpan",
    "needs_clarification": "Perlu ditanyakan",
    "confirmed": "Sudah dikonfirmasi",
    "saved": "Tersimpan",
}


class TransactionCreate(BaseModel):
    """Data saat membuat transaksi baru.

    ``confirm`` menentukan status akhir. Tanpa ``confirm: true`` transaksi
    hanya berstatus ``draft`` — belum dihitung di dashboard, analisis, maupun
    prediksi.
    """

    account_id: str = Field(max_length=40, description="Akun asal/tujuan transaksi")
    category_id: str | None = Field(
        default=None, max_length=40, description="Kategori (boleh kosong untuk draft)"
    )
    type: TransactionType = Field(description="Pemasukan atau pengeluaran")
    amount_minor: int = Field(description="Jumlah dalam satuan terkecil, contoh 5000 = Rp 5.000")
    currency: str = Field(default="IDR", min_length=3, max_length=3)
    occurred_at: datetime = Field(description="Waktu transaksi terjadi (waktu lokal pengguna)")
    timezone: str | None = Field(
        default=None,
        max_length=64,
        description="Zona waktu transaksi. Kalau kosong, pakai zona waktu pengguna.",
    )
    description: str | None = Field(default=None, max_length=255)
    merchant: str | None = Field(default=None, max_length=120)
    raw_input: str | None = Field(default=None, description="Teks asli dari pengguna (kalau ada)")
    input_method: InputMethod = Field(default=InputMethod.MANUAL)
    confirm: bool = Field(
        default=False,
        description="True kalau pengguna sudah mengonfirmasi. Tanpa ini statusnya draft.",
    )


class TransactionUpdate(BaseModel):
    """Data saat mengubah transaksi. Semua kolom opsional.

    Kolom yang tidak dikirim tidak berubah.
    """

    account_id: str | None = Field(default=None, max_length=40)
    category_id: str | None = Field(default=None, max_length=40)
    type: TransactionType | None = None
    amount_minor: int | None = None
    occurred_at: datetime | None = None
    timezone: str | None = Field(default=None, max_length=64)
    description: str | None = Field(default=None, max_length=255)
    merchant: str | None = Field(default=None, max_length=120)


class TransactionConfirm(BaseModel):
    """Data saat mengonfirmasi transaksi yang masih draft."""

    save: bool = Field(
        default=True,
        description="True = langsung tersimpan (status saved). False = status confirmed.",
    )


class TransactionRef(BaseModel):
    """Ringkasan singkat akun atau kategori."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str


class TransactionResponse(BaseModel):
    """Data transaksi yang dikirim ke aplikasi."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    status: str
    status_label: str = Field(description="Status dalam bahasa Indonesia")
    type: str
    type_label: str
    amount_minor: int
    currency: str
    occurred_at: datetime = Field(description="Waktu lokal pengguna")
    occurred_at_utc: datetime = Field(description="Waktu UTC, dihitung backend")
    timezone: str
    description: str | None
    merchant: str | None
    raw_input: str | None
    input_method: str
    confirmed_at: datetime | None
    is_counted: bool = Field(
        description="True kalau transaksi ini dihitung di dashboard, analisis, dan prediksi"
    )
    account: TransactionRef
    category: TransactionRef | None
    created_at: datetime
    updated_at: datetime


class TransactionListResponse(BaseModel):
    """Daftar transaksi dengan informasi paginasi."""

    items: list[TransactionResponse]
    total: int
    limit: int
    offset: int

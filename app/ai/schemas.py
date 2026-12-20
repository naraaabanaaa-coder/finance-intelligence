"""Bentuk kandidat hasil ekstraksi AI.

Modul ini hanya BENTUK data. Belum ada validasi bisnis di sini — validasi
deterministik (kategori milik pengguna, batas jumlah, tanggal) ada di
``app/services/extraction_service.py``.

Dua hal penting yang dijaga modul ini:

1. **Jumlah uang selalu berupa TEKS** (``amount_text``), bukan angka. Jadi
   model AI tidak pernah melakukan aritmetika. Parsing-nya dilakukan kode di
   ``app/services/money_parser.py``.
2. Kolom yang boleh kosong harus boleh kosong. AI boleh mengembalikan
   ``null`` untuk hal yang tidak disebut pengguna (misalnya tanggal). Aturan
   "jangan menebak" ada di prompt, tapi kode tetap harus siap menerima
   ``null``.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

# Nilai ``type`` yang sah untuk jenis transaksi.
TIPE_PEMASUKAN = "income"
TIPE_PENGELUARAN = "expense"

# Nilai ``type`` yang dipakai kalau AI tidak bisa menentukan jenis transaksi.
# Dengan begitu kode tidak perlu membedakan "tidak ada" dan "salah".
TIPE_TIDAK_DIKETAHUI = "unknown"


class TransactionPart(BaseModel):
    """Satu transaksi di dalam teks yang memuat **lebih dari satu** transaksi.

    Bentuknya sama dengan kandidat tunggal, hanya tanpa ``is_transaction``:
    yang di sini sudah pasti transaksi.
    """

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    type: str | None = Field(default=None, description="income atau expense")
    amount_text: str | None = Field(
        default=None,
        description="Jumlah SEBAGAI TEKS, apa adanya seperti yang ditulis pengguna",
    )
    currency: str | None = Field(default="IDR", description="Kode mata uang, IDR saja")
    category_guess: str | None = Field(default=None, description="Nama kategori dari daftar")
    date_text: str | None = Field(default=None, description="Tanggal SEBAGAI TEKS")
    merchant: str | None = Field(default=None, description="Toko atau penerima")
    description: str | None = Field(default=None, description="Ringkasan singkat transaksi")
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)


class ExtractionCandidate(BaseModel):
    """Satu kandidat transaksi hasil ekstraksi AI.

    Semua isinya **belum dipercaya**. Kandidat ini nanti diperiksa kode
    sebelum boleh dipakai, dan tetap harus dikonfirmasi pengguna.
    """

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    is_transaction: bool = Field(
        default=True,
        description="False kalau teks user bukan transaksi (misalnya hanya tanyaCuaca)",
    )
    type: str | None = Field(
        default=None,
        description="income atau expense. Null kalau tidak bisa ditentukan.",
    )
    amount_text: str | None = Field(
        default=None,
        description=(
            "Jumlah SEBAGAI TEKS, apa adanya seperti yang ditulis pengguna "
            "('5rb', '50.000', '5 juta'). Tidak boleh dihitung atau diubah AI."
        ),
    )
    currency: str | None = Field(default="IDR", description="Kode mata uang, IDR saja")
    category_guess: str | None = Field(
        default=None,
        description="Nama kategori dari daftar yang diberikan. Null kalau tidak ada yang cocok.",
    )
    date_text: str | None = Field(
        default=None,
        description=(
            "Tanggal SEBAGAI TEKS seperti yang ditulis ('2025-03-14', 'kemarin', "
            "'14/03/2025'). Null kalau tanggal tidak disebut."
        ),
    )
    merchant: str | None = Field(default=None, description="Toko atau penerima")
    description: str | None = Field(default=None, description="Ringkasan singkat transaksi")
    confidence: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description=(
            "Keyainan model (0-1). Hanya dipakai untuk mengurutkan pertanyaan "
            "klarifikasi, BUKAN untuk memutuskan secara otomatis."
        ),
    )
    # Kalau teks memuat lebih dari satu transaksi, semuanya dikembalikan di
    # sini. Kolom di atas dipakai untuk kasus satu transaksi saja.
    transactions: list[TransactionPart] = Field(
        default_factory=list,
        description="Semua transaksi yang ada di teks, kalau lebih dari satu",
    )


# Skema keluaran yang diminta ke Gemini. Mengguna gaya OpenAPI yang dipakai
# API Gemini untuk ``responseSchema``.
#
# Perhatikan: ``required`` sengaja hanya berisi ``is_transaction``. Semua
# kolom lain boleh hilang — supaya model bisa mengembalikan ``null`` untuk
# hal yang tidak disebut, bukan mengarang isinya.
GEMINI_RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "is_transaction": {"type": "BOOLEAN"},
        "type": {"type": "STRING", "enum": [TIPE_PEMASUKAN, TIPE_PENGELUARAN]},
        "amount_text": {"type": "STRING"},
        "currency": {"type": "STRING"},
        "category_guess": {"type": "STRING"},
        "date_text": {"type": "STRING"},
        "merchant": {"type": "STRING"},
        "description": {"type": "STRING"},
        "confidence": {"type": "NUMBER"},
        "transactions": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "type": {"type": "STRING", "enum": [TIPE_PEMASUKAN, TIPE_PENGELUARAN]},
                    "amount_text": {"type": "STRING"},
                    "currency": {"type": "STRING"},
                    "category_guess": {"type": "STRING"},
                    "date_text": {"type": "STRING"},
                    "merchant": {"type": "STRING"},
                    "description": {"type": "STRING"},
                    "confidence": {"type": "NUMBER"},
                },
            },
        },
    },
    "required": ["is_transaction"],
}


__all__ = [
    "GEMINI_RESPONSE_SCHEMA",
    "TIPE_PEMASUKAN",
    "TIPE_PENGELUARAN",
    "TIPE_TIDAK_DIKETAHUI",
    "ExtractionCandidate",
    "TransactionPart",
]

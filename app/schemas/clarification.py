"""Bentuk data untuk klarifikasi, peringatan duplikat, dan draf dari teks.

Modul ini cuma bentuk jawaban API. Aturan bisnisnya ada di
``app/services/clarification_service.py`` dan ``app/services/duplicate_service.py``.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.duplicate import DuplicateWarningSchema
from app.schemas.transaction import TransactionResponse

# Label bagian yang ditanyakan, dalam bahasa Indonesia.
CLARIFICATION_FIELD_LABELS_ID: dict[str, str] = {
    "amount": "Jumlah",
    "type": "Jenis transaksi",
    "category": "Kategori",
    "date": "Tanggal",
    "account": "Akun",
    "duplicate": "Kemungkinan duplikat",
}

# Label status alur draf dari teks, dalam bahasa Indonesia.
DRAFT_STATUS_LABELS_ID: dict[str, str] = {
    "ready": "Siap disimpan",
    "needs_clarification": "Perlu jawaban",
    "needs_split": "Perlu dipisah",
    "not_a_transaction": "Bukan transaksi",
}


class ClarificationOptionSchema(BaseModel):
    """Satu pilihan jawaban untuk pertanyaan klarifikasi."""

    id: str
    label: str


class ClarificationResponse(BaseModel):
    """Satu pertanyaan klarifikasi beserta jawabannya."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    field: str = Field(
        description=("Bagian yang ditanyakan: amount, type, category, date, account, duplicate")
    )
    field_label: str = Field(description="Nama bagian dalam bahasa Indonesia")
    question: str
    options: list[ClarificationOptionSchema] | None = Field(
        default=None, description="Pilihan jawaban yang disiapkan aplikasi"
    )
    answer: str | None = Field(default=None, description="Jawaban pengguna (kalau sudah)")
    answered_at: datetime | None = Field(default=None, description="Waktu jawaban disimpan")
    created_at: datetime
    is_answered: bool


class ClarificationListResponse(BaseModel):
    """Daftar pertanyaan klarifikasi untuk satu transaksi."""

    items: list[ClarificationResponse]
    open_count: int = Field(
        description="Jumlah pertanyaan yang belum dijawab; kalau 0, transaksi bisa disimpan"
    )


class ClarificationAnswerRequest(BaseModel):
    """Jawaban pengguna untuk satu pertanyaan klarifikasi."""

    answer: str = Field(
        min_length=1,
        max_length=255,
        description="Jawaban pengguna: jumlah, jenis transaksi, kategori, tanggal, atau akun",
    )


class ClarificationAnswerResponse(BaseModel):
    """Hasil menjawab satu pertanyaan klarifikasi."""

    clarification: ClarificationResponse
    transaction: TransactionResponse
    open_count: int = Field(description="Jumlah pertanyaan yang masih belum terjawab")
    message: str = Field(description="Kabar singkat untuk pengguna")


class TransactionFromTextRequest(BaseModel):
    """Permintaan membuat draf transaksi dari teks bebas."""

    text: str = Field(
        min_length=1,
        max_length=2000,
        description=(
            "Kalimat bebas, misalnya 'beli bakso 5000' atau 'beli bakso 5000 dan bensin 50rb'"
        ),
    )
    account_id: str | None = Field(
        default=None,
        max_length=40,
        description="Akun yang dipakai. Kalau kosong, pakai akun non-arsip pertama.",
    )
    confirm: bool = Field(
        default=False,
        description="True kalau pengguna sudah yakin. Tanpa ini hasilnya draft.",
    )
    split: bool = Field(
        default=False,
        description="True kalau pengguna setuju teksnya dipecah jadi beberapa transaksi",
    )


class TransactionFromTextResponse(BaseModel):
    """Jawaban endpoint ``POST /transactions/from-text``.

    Status yang mungkin:

    - ``needs_split``: teksnya memuat beberapa transaksi, aplikasi menawarkan
      untuk memecahnya. Belum ada yang disimpan.
    - ``ready``: draf dibuat dan siap disimpan.
    - ``needs_clarification``: draf dibuat, tapi masih ada pertanyaan yang
      harus dijawab pengguna.
    """

    status: str
    status_label: str
    message: str | None = None
    transaction: TransactionResponse | None = None
    transactions: list[TransactionResponse] = Field(
        default_factory=list, description="Semua draf yang dibuat (bisa lebih dari satu)"
    )
    clarifications: list[ClarificationResponse] = Field(default_factory=list)
    duplicate_warning: DuplicateWarningSchema | None = None
    parts: list[str] = Field(
        default_factory=list,
        description="Teks yang dipecah jadi beberapa transaksi (kalau teksnya memuat banyak)",
    )


class DraftCleanupResponse(BaseModel):
    """Hasil pembersihan draf telantar."""

    deleted: int = Field(description="Jumlah draf yang dihapus")
    message: str = Field(description="Kabar singkat untuk pengguna")

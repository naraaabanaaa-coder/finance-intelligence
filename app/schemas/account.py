"""Bentuk data untuk akun (wadah uang)."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class AccountType(StrEnum):
    """Jenis wadah uang."""

    CASH = "cash"
    BANK = "bank"
    EWALLET = "ewallet"
    CREDIT_CARD = "credit_card"
    POCKET = "pocket"
    OTHER = "other"


# Label dalam bahasa Indonesia. Ditaruh di luar kelas enum dengan sengaja:
# sejak Python 3.13, dict di dalam body enum dianggap sebagai namespace anggota
# baru, bukan nilai biasa.
ACCOUNT_TYPE_LABELS_ID = {
    AccountType.CASH: "Uang Tunai",
    AccountType.BANK: "Rekening Bank",
    AccountType.EWALLET: "Dompet Digital",
    AccountType.CREDIT_CARD: "Kartu Kredit",
    AccountType.POCKET: "Kantong",
    AccountType.OTHER: "Lain-lain",
}

# Daftar semua jenis akun. Ditaruh di luar kelas enum dengan sengaja:
# sejak Python 3.11, tuple di dalam body enum dianggap sebagai argumen untuk
# membuat nilai, bukan daftar biasa.
ACCOUNT_TYPE_ALL = (
    AccountType.CASH,
    AccountType.BANK,
    AccountType.EWALLET,
    AccountType.CREDIT_CARD,
    AccountType.POCKET,
    AccountType.OTHER,
)


class AccountCreate(BaseModel):
    """Data saat membuat akun/kantong baru."""

    name: str = Field(
        min_length=1,
        max_length=100,
        description="Contoh: Dompet, BCA, Kantong Makan",
    )
    type: AccountType = Field(default=AccountType.CASH, description="Jenis wadah uang/kantong")
    currency: str = Field(default="IDR", min_length=3, max_length=3, description="Kode mata uang")
    # Saldo awal saat akun dibuat, dalam satuan terkecil mata uang.
    # Boleh negatif untuk kartu kredit (artinya utang).
    opening_balance_minor: int = Field(default=0, description="Saldo awal, satuan terkecil")
    icon: str | None = Field(default=None, max_length=40, description="Nama ikon kantong")
    color: str | None = Field(
        default=None,
        max_length=9,
        pattern=r"^#[0-9A-Fa-f]{6}([0-9A-Fa-f]{2})?$",
        description="Warna hex kantong, contoh: #0F766E",
    )
    description: str | None = Field(
        default=None, max_length=255, description="Catatan singkat fungsi kantong"
    )


class AccountUpdate(BaseModel):
    """Data saat mengubah akun/kantong. Semua kolom opsional."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    type: AccountType | None = None
    opening_balance_minor: int | None = None
    icon: str | None = Field(default=None, max_length=40)
    color: str | None = Field(
        default=None,
        max_length=9,
        pattern=r"^#[0-9A-Fa-f]{6}([0-9A-Fa-f]{2})?$",
    )
    description: str | None = Field(default=None, max_length=255)


class AccountResponse(BaseModel):
    """Data akun yang dikirim ke aplikasi.

    Perhatikan ``balance_minor``: ini **dihitung** oleh backend dari saldo awal
    ditambah transaksi tersimpan. Aplikasi TIDAK boleh menghitungnya sendiri.
    """

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    type: str
    type_label: str = Field(description="Jenis akun dalam bahasa Indonesia")
    currency: str
    opening_balance_minor: int
    balance_minor: int = Field(description="Saldo saat ini, dihitung backend")
    icon: str | None = None
    color: str | None = None
    description: str | None = None
    is_archived: bool
    created_at: datetime


class AccountListResponse(BaseModel):
    """Daftar akun dengan informasi paginasi."""

    items: list[AccountResponse]
    total: int
    limit: int
    offset: int


class AccountActivityItem(BaseModel):
    """Satu baris aktivitas di dalam kantong (transaksi aktual atau transfer)."""

    id: str
    kind: str = Field(description="transaction, transfer_in, atau transfer_out")
    title: str
    subtitle: str
    amount_minor: int
    signed_amount_minor: int
    currency: str
    occurred_at: datetime
    transfer_type: str | None = None
    counterparty_account_name: str | None = None
    category_name: str | None = None


class AccountActivityResponse(BaseModel):
    """Histori lengkap transaksi & transfer pada satu kantong."""

    account: AccountResponse
    items: list[AccountActivityItem]
    total: int

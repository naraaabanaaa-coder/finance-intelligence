"""Bentuk data untuk kategori pemasukan dan pengeluaran."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from string import hexdigits

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CategoryKind(StrEnum):
    """Jenis transaksi yang diwakili kategori."""

    INCOME = "income"
    EXPENSE = "expense"


# Label dalam bahasa Indonesia. Ditaruh di luar kelas enum dengan sengaja:
# sejak Python 3.13, dict di dalam body enum dianggap sebagai namespace anggota
# baru, bukan nilai biasa.
CATEGORY_KIND_LABELS_ID = {
    CategoryKind.INCOME: "Pemasukan",
    CategoryKind.EXPENSE: "Pengeluaran",
}

# Daftar semua jenis kategori. Ditaruh di luar kelas enum dengan sengaja:
# sejak Python 3.11, tuple di dalam body enum dianggap sebagai argumen untuk
# membuat nilai, bukan daftar biasa.
CATEGORY_KIND_ALL = (CategoryKind.INCOME, CategoryKind.EXPENSE)


class CategoryCreate(BaseModel):
    """Data saat membuat kategori baru."""

    name: str = Field(min_length=1, max_length=60, description="Contoh: Makanan & Minuman")
    kind: CategoryKind = Field(description="Pemasukan atau pengeluaran")
    parent_id: str | None = Field(
        default=None, max_length=40, description="Kategori induk (opsional)"
    )
    icon: str | None = Field(default=None, max_length=40)
    color: str | None = Field(
        default=None, max_length=9, description="Warna tampilan, contoh #FF7043"
    )

    @field_validator("color")
    @classmethod
    def _periksa_warna(cls, nilai: str | None) -> str | None:
        """Warna harus berbentuk #RRGGBB atau #RRGGBBAA.

        Kalau tidak, tampilan bisa rusak. Validasi di sini supaya data yang
        masuk ke database selalu benar bentuknya.
        """
        if nilai is None:
            return None
        teks = nilai.strip()
        if not teks.startswith("#") or len(teks) not in (7, 9):
            raise ValueError("Warna harus berformat #RRGGBB, contoh #FF7043")
        if any(karakter not in hexdigits for karakter in teks[1:]):
            raise ValueError("Warna harus berformat #RRGGBB, contoh #FF7043")
        return teks.upper()


class CategoryUpdate(BaseModel):
    """Data saat mengubah kategori. Semua kolom opsional."""

    name: str | None = Field(default=None, min_length=1, max_length=60)
    parent_id: str | None = Field(default=None, max_length=40)
    icon: str | None = Field(default=None, max_length=40)
    color: str | None = Field(default=None, max_length=9)

    @field_validator("color")
    @classmethod
    def _periksa_warna(cls, nilai: str | None) -> str | None:
        """Sama seperti pada CategoryCreate."""
        if nilai is None:
            return None
        teks = nilai.strip()
        if not teks.startswith("#") or len(teks) not in (7, 9):
            raise ValueError("Warna harus berformat #RRGGBB, contoh #FF7043")
        if any(karakter not in hexdigits for karakter in teks[1:]):
            raise ValueError("Warna harus berformat #RRGGBB, contoh #FF7043")
        return teks.upper()


class CategoryResponse(BaseModel):
    """Data kategori yang dikirim ke aplikasi."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    kind: str
    kind_label: str = Field(description="Jenis kategori dalam bahasa Indonesia")
    parent_id: str | None
    icon: str | None
    color: str | None
    is_system: bool = Field(description="True untuk kategori bawaan yang tidak bisa dihapus")
    is_archived: bool
    created_at: datetime


class CategoryListResponse(BaseModel):
    """Daftar kategori dengan informasi paginasi."""

    items: list[CategoryResponse]
    total: int
    limit: int
    offset: int

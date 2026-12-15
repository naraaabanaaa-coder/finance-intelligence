"""Kategori bawaan bahasa Indonesia untuk pengguna baru.

Kategori ini dibuat otomatis saat pengguna mendaftar (Tahap 4). Karena itu
mereka ditandai ``is_system=True``: tidak bisa dihapus, hanya diarsipkan,
supaya transaksi lama tidak kehilangan rujukan.

Daftar ini adalah titik awal, bukan daftar yang dikunci. Pengguna bisa
menambah dan mengubah kategorinya sendiri.
"""

from __future__ import annotations

from typing import TypedDict


class CategorySeed(TypedDict):
    """Bentuk satu kategori bawaan."""

    name: str
    kind: str
    icon: str
    color: str


# --- Pengeluaran ---
EXPENSE_CATEGORIES: list[CategorySeed] = [
    {"name": "Makanan & Minuman", "kind": "expense", "icon": "restaurant", "color": "#FF7043"},
    {"name": "Transportasi", "kind": "expense", "icon": "directions_car", "color": "#42A5F5"},
    {"name": "Belanja", "kind": "expense", "icon": "shopping_bag", "color": "#AB47BC"},
    {"name": "Tagihan & Utilitas", "kind": "expense", "icon": "receipt_long", "color": "#FFA726"},
    {"name": "Kesehatan", "kind": "expense", "icon": "local_hospital", "color": "#EF5350"},
    {"name": "Pendidikan", "kind": "expense", "icon": "school", "color": "#5C6BC0"},
    {"name": "Hiburan", "kind": "expense", "icon": "movie", "color": "#EC407A"},
    {"name": "Rumah Tangga", "kind": "expense", "icon": "home", "color": "#8D6E63"},
    {"name": "Cicilan & Utang", "kind": "expense", "icon": "account_balance", "color": "#78909C"},
    {"name": "Donasi", "kind": "expense", "icon": "volunteer_activism", "color": "#26A69A"},
    {"name": "Lain-lain", "kind": "expense", "icon": "more_horiz", "color": "#90A4AE"},
]

# --- Pemasukan ---
INCOME_CATEGORIES: list[CategorySeed] = [
    {"name": "Gaji", "kind": "income", "icon": "payments", "color": "#66BB6A"},
    {"name": "Bonus", "kind": "income", "icon": "card_giftcard", "color": "#9CCC65"},
    {"name": "Usaha", "kind": "income", "icon": "storefront", "color": "#26C6DA"},
    {"name": "Investasi", "kind": "income", "icon": "trending_up", "color": "#FFCA28"},
    {"name": "Hadiah", "kind": "income", "icon": "redeem", "color": "#FF8A65"},
    {"name": "Lain-lain", "kind": "income", "icon": "more_horiz", "color": "#BDBDBD"},
]

DEFAULT_CATEGORIES: list[CategorySeed] = EXPENSE_CATEGORIES + INCOME_CATEGORIES

# Nama kategori yang dipakai sebagai pilihan terakhir saat kategori tidak jelas.
# Harus cocok dengan salah satu nama di daftar di atas.
FALLBACK_EXPENSE_CATEGORY = "Lain-lain"
FALLBACK_INCOME_CATEGORY = "Lain-lain"


def categories_for_kind(kind: str) -> list[CategorySeed]:
    """Ambil daftar kategori bawaan untuk satu jenis (income/expense)."""
    if kind == "income":
        return INCOME_CATEGORIES
    if kind == "expense":
        return EXPENSE_CATEGORIES
    raise ValueError(f"jenis kategori tidak dikenal: {kind!r}")

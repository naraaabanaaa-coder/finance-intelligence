"""Akses database untuk tabel ``categories``.

Aturan proyek: hanya lapisan ini yang boleh menyentuh database.
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Category, Transaction


def list_categories(
    session: Session,
    *,
    user_id: str,
    kind: str | None = None,
    include_archived: bool = False,
    limit: int = 100,
    offset: int = 0,
) -> list[Category]:
    """Daftar kategori milik satu pengguna.

    Bisa disaring jenisnya (``kind="expense"``) dan menampilkan kategori yang
    diarsipkan.
    """
    stmt = select(Category).where(Category.user_id == user_id)

    if kind is not None:
        stmt = stmt.where(Category.kind == kind)

    if not include_archived:
        stmt = stmt.where(Category.is_archived.is_(False))

    stmt = stmt.order_by(Category.kind.asc(), Category.name.asc()).limit(limit).offset(offset)
    return list(session.scalars(stmt))


def count_categories(
    session: Session,
    *,
    user_id: str,
    kind: str | None = None,
    include_archived: bool = False,
) -> int:
    """Hitung jumlah kategori milik satu pengguna."""
    stmt = select(func.count()).select_from(Category).where(Category.user_id == user_id)

    if kind is not None:
        stmt = stmt.where(Category.kind == kind)

    if not include_archived:
        stmt = stmt.where(Category.is_archived.is_(False))

    return session.scalar(stmt) or 0


def get_category(session: Session, *, user_id: str, category_id: str) -> Category | None:
    """Ambil satu kategori milik pengguna tertentu.

    PEMERIKSAAN KEPEMILIKAN: filter ``user_id`` memastikan kategori yang
    dikembalikan benar-benar milik pengguna yang sedang masuk.
    """
    stmt = select(Category).where(Category.id == category_id, Category.user_id == user_id)
    return session.scalars(stmt).first()


def get_category_by_name(
    session: Session, *, user_id: str, name: str, kind: str
) -> Category | None:
    """Ambil kategori berdasarkan nama dan jenis milik satu pengguna."""
    stmt = select(Category).where(
        Category.user_id == user_id,
        Category.name == name,
        Category.kind == kind,
    )
    return session.scalars(stmt).first()


def create_category(
    session: Session,
    *,
    user_id: str,
    name: str,
    kind: str,
    parent_id: str | None = None,
    icon: str | None = None,
    color: str | None = None,
    is_system: bool = False,
) -> Category:
    """Buat kategori baru."""
    category = Category(
        user_id=user_id,
        name=name,
        kind=kind,
        parent_id=parent_id,
        icon=icon,
        color=color,
        is_system=is_system,
    )
    session.add(category)
    session.flush()
    return category


def update_category(
    session: Session,
    category: Category,
    *,
    name: str | None = None,
    parent_id: str | None = None,
    icon: str | None = None,
    color: str | None = None,
) -> Category:
    """Ubah kategori. Kolom yang bernilai None tidak diubah."""
    if name is not None:
        category.name = name
    if parent_id is not None:
        category.parent_id = parent_id
    if icon is not None:
        category.icon = icon
    if color is not None:
        category.color = color
    session.flush()
    return category


def archive_category(session: Session, category: Category) -> Category:
    """Arsipkan kategori.

    Kategori tidak dihapus, karena transaksi lamanya masih perlu merujuknya.
    """
    category.is_archived = True
    session.flush()
    return category


def unarchive_category(session: Session, category: Category) -> Category:
    """Kembalikan kategori dari arsip."""
    category.is_archived = False
    session.flush()
    return category


def delete_category(session: Session, category: Category) -> None:
    """Hapus kategori dari database.

    HANYA untuk kategori milik pengguna sendiri yang BUKAN kategori bawaan dan
    BUKAN dipakai transaksi apa pun. Pemeriksaan tersebut dilakukan di
    lapisan layanan, bukan di sini.
    """
    session.delete(category)
    session.flush()


def count_transactions(session: Session, *, category_id: str) -> int:
    """Hitung jumlah transaksi yang merujuk kategori ini."""
    stmt = (
        select(func.count()).select_from(Transaction).where(Transaction.category_id == category_id)
    )
    return session.scalar(stmt) or 0


def list_system_category_names(session: Session, *, user_id: str, kind: str) -> set[str]:
    """Ambil nama kategori bawaan milik pengguna untuk satu jenis.

    Dipakai saat memuat kategori bawaan: supaya kategori yang sudah ada tidak
    dibuat dua kali.
    """
    stmt = select(Category.name).where(
        Category.user_id == user_id,
        Category.kind == kind,
        Category.is_system.is_(True),
    )
    return set(session.scalars(stmt))

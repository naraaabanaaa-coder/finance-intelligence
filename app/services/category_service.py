"""Aturan bisnis untuk kategori pemasukan dan pengeluaran."""

from __future__ import annotations

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ErrorCode
from app.models import Category
from app.repositories import category_repository
from app.schemas.category import CATEGORY_KIND_LABELS_ID, CategoryKind
from app.seed.categories import DEFAULT_CATEGORIES


class CategoryError(Exception):
    """Kegagalan aturan bisnis kategori, dengan pesan aman untuk pengguna."""

    def __init__(
        self,
        message: str,
        *,
        code: ErrorCode = ErrorCode.VALIDATION_ERROR,
        status_code: int = 422,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code


def _not_found() -> CategoryError:
    """Kategori tidak ditemukan (atau milik orang lain).

    Pesannya sama untuk dua keadaan itu, supaya id kategori milik pengguna lain
    tidak bisa ditebak.
    """
    return CategoryError(
        "Kategori tidak ditemukan.",
        code=ErrorCode.NOT_FOUND,
        status_code=404,
    )


def list_categories(
    session: Session,
    *,
    user_id: str,
    kind: str | None = None,
    include_archived: bool = False,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[Category], int]:
    """Daftar kategori milik pengguna, beserta jumlah totalnya."""
    if kind is not None and kind not in {CategoryKind.INCOME.value, CategoryKind.EXPENSE.value}:
        raise CategoryError("Jenis kategori harus 'income' atau 'expense'.")

    kategori = category_repository.list_categories(
        session,
        user_id=user_id,
        kind=kind,
        include_archived=include_archived,
        limit=limit,
        offset=offset,
    )
    total = category_repository.count_categories(
        session, user_id=user_id, kind=kind, include_archived=include_archived
    )
    return kategori, total


def get_category(session: Session, *, user_id: str, category_id: str) -> Category:
    """Ambil satu kategori milik pengguna."""
    kategori = category_repository.get_category(session, user_id=user_id, category_id=category_id)
    if kategori is None:
        raise _not_found()
    return kategori


def create_category(
    session: Session,
    *,
    user_id: str,
    name: str,
    kind: str,
    parent_id: str | None = None,
    icon: str | None = None,
    color: str | None = None,
) -> Category:
    """Buat kategori milik pengguna.

    Nama harus unik per jenis dalam satu pengguna. "Makanan" untuk pengeluaran
    dan "Makanan" untuk pemasukan tetap boleh berdampingan.
    """
    nama_bersih = name.strip()
    if not nama_bersih:
        raise CategoryError("Nama kategori tidak boleh kosong.")

    if parent_id is not None:
        induk = get_category(session, user_id=user_id, category_id=parent_id)
        if induk.kind != kind:
            raise CategoryError("Kategori induk harus punya jenis yang sama dengan kategorinya.")
        if induk.parent_id is not None:
            raise CategoryError("Kategori induk harus kategori utama, bukan sub-kategori.")

    if (
        category_repository.get_category_by_name(
            session, user_id=user_id, name=nama_bersih, kind=kind
        )
        is not None
    ):
        raise CategoryError(
            f"Sudah ada kategori '{nama_bersih}' untuk jenis ini. Mohon pakai nama lain.",
            code=ErrorCode.CONFLICT,
            status_code=409,
        )

    try:
        return category_repository.create_category(
            session,
            user_id=user_id,
            name=nama_bersih,
            kind=kind,
            parent_id=parent_id,
            icon=icon,
            color=color,
        )
    except IntegrityError as exc:
        session.rollback()
        raise CategoryError(
            f"Sudah ada kategori '{nama_bersih}' untuk jenis ini. Mohon pakai nama lain.",
            code=ErrorCode.CONFLICT,
            status_code=409,
        ) from exc


def update_category(
    session: Session,
    *,
    user_id: str,
    category_id: str,
    name: str | None = None,
    parent_id: str | None = None,
    icon: str | None = None,
    color: str | None = None,
) -> Category:
    """Ubah kategori milik pengguna."""
    kategori = get_category(session, user_id=user_id, category_id=category_id)

    if name is not None:
        nama_bersih = name.strip()
        if not nama_bersih:
            raise CategoryError("Nama kategori tidak boleh kosong.")

        bentrok = category_repository.get_category_by_name(
            session, user_id=user_id, name=nama_bersih, kind=kategori.kind
        )
        if bentrok is not None and bentrok.id != kategori.id:
            raise CategoryError(
                f"Sudah ada kategori '{nama_bersih}' untuk jenis ini. Mohon pakai nama lain.",
                code=ErrorCode.CONFLICT,
                status_code=409,
            )
        name = nama_bersih

    if parent_id is not None:
        if parent_id == kategori.id:
            raise CategoryError("Kategori tidak bisa jadi induk dirinya sendiri.")
        induk = get_category(session, user_id=user_id, category_id=parent_id)
        if induk.kind != kategori.kind:
            raise CategoryError("Kategori induk harus punya jenis yang sama dengan kategorinya.")
        if induk.parent_id is not None:
            raise CategoryError("Kategori induk harus kategori utama, bukan sub-kategori.")

    try:
        return category_repository.update_category(
            session,
            kategori,
            name=name,
            parent_id=parent_id,
            icon=icon,
            color=color,
        )
    except IntegrityError as exc:
        session.rollback()
        raise CategoryError(
            "Perubahan itu bentrok dengan kategori lain. Mohon periksa lagi.",
            code=ErrorCode.CONFLICT,
            status_code=409,
        ) from exc


def archive_category(session: Session, *, user_id: str, category_id: str) -> Category:
    """Arsipkan kategori milik pengguna.

    Kategori bawaan (``is_system=True``) TIDAK bisa diarsipkan, supaya
    daftar kategori pengguna selalu punya tempat untuk setiap jenis
    transaksi.
    """
    kategori = get_category(session, user_id=user_id, category_id=category_id)

    if kategori.is_system:
        raise CategoryError(
            "Kategori bawaan tidak bisa diarsipkan. Anda masih bisa mengubah nama dan warnanya.",
            code=ErrorCode.CONFLICT,
            status_code=409,
        )

    return category_repository.archive_category(session, kategori)


def unarchive_category(session: Session, *, user_id: str, category_id: str) -> Category:
    """Kembalikan kategori dari arsip."""
    kategori = get_category(session, user_id=user_id, category_id=category_id)
    return category_repository.unarchive_category(session, kategori)


def delete_category(session: Session, *, user_id: str, category_id: str) -> None:
    """Hapus kategori milik pengguna.

    Dua syarat yang HARUS dipenuhi:
    1. Kategori bukan kategori bawaan.
    2. Kategori tidak dipakai transaksi apa pun.

    Kalau kategori sudah dipakai transaksi, kategori diarsipkan saja — menghapus
    akan memutus hubungan transaksi lama dengan kategorinya.
    """
    kategori = get_category(session, user_id=user_id, category_id=category_id)

    if kategori.is_system:
        raise CategoryError(
            "Kategori bawaan tidak bisa dihapus. Anda bisa mengarsipkannya saja.",
            code=ErrorCode.CONFLICT,
            status_code=409,
        )

    dipakai = category_repository.count_transactions(session, category_id=kategori.id)
    if dipakai > 0:
        raise CategoryError(
            f"Kategori ini masih dipakai {dipakai} transaksi, jadi tidak bisa "
            "dihapus. Arsipkan saja supaya transaksi lamanya tetap rapi.",
            code=ErrorCode.CONFLICT,
            status_code=409,
        )

    category_repository.delete_category(session, kategori)


def seed_default_categories(session: Session, *, user_id: str) -> int:
    """Muat kategori bawaan bahasa Indonesia untuk satu pengguna.

    Aman dipanggil berulang: kategori yang sudah ada tidak dibuat lagi.
    Mengembalikan jumlah kategori yang benar-benar dibuat.

    Dipanggil saat pengguna mendaftar. Untuk pengguna yang mendaftar sebelum
    fitur ini ada, endpoint ``POST /categories/defaults`` memanggilnya.
    """
    dibuat = 0

    for jenis in ("expense", "income"):
        nama_sudah_ada = category_repository.list_system_category_names(
            session, user_id=user_id, kind=jenis
        )

        for item in DEFAULT_CATEGORIES:
            if item["kind"] != jenis:
                continue
            if item["name"] in nama_sudah_ada:
                continue

            category_repository.create_category(
                session,
                user_id=user_id,
                name=item["name"],
                kind=item["kind"],
                icon=item["icon"],
                color=item["color"],
                is_system=True,
            )
            dibuat += 1

    return dibuat


def kind_label(kind: str) -> str:
    """Terjemahkan jenis kategori ke bahasa Indonesia."""
    try:
        return CATEGORY_KIND_LABELS_ID[CategoryKind(kind)]
    except ValueError:
        return "Lain-lain"

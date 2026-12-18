"""Endpoint kategori pemasukan dan pengeluaran."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import CurrentUser, SessionDep
from app.models import Category
from app.schemas.category import (
    CategoryCreate,
    CategoryListResponse,
    CategoryResponse,
    CategoryUpdate,
)
from app.services import category_service
from app.services.category_service import CategoryError

router = APIRouter(prefix="/categories", tags=["kategori"])


def _raise_http(exc: CategoryError) -> None:
    """Ubah CategoryError menjadi jawaban HTTP dengan pesan bahasa Indonesia."""
    raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


def _to_response(kategori: Category) -> CategoryResponse:
    """Ubah model kategori menjadi bentuk jawaban."""
    return CategoryResponse(
        id=kategori.id,
        name=kategori.name,
        kind=kategori.kind,
        kind_label=category_service.kind_label(kategori.kind),
        parent_id=kategori.parent_id,
        icon=kategori.icon,
        color=kategori.color,
        is_system=kategori.is_system,
        is_archived=kategori.is_archived,
        created_at=kategori.created_at,
    )


@router.get("", response_model=CategoryListResponse, summary="Daftar kategori")
def list_categories(
    current_user: CurrentUser,
    session: SessionDep,
    kind: str | None = Query(default=None, description="Saring jenis: income atau expense"),
    include_archived: bool = Query(default=False, description="Sertakan kategori yang diarsipkan"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> CategoryListResponse:
    """Daftar kategori milik pengguna yang sedang masuk."""
    try:
        kategori, total = category_service.list_categories(
            session,
            user_id=current_user.id,
            kind=kind,
            include_archived=include_archived,
            limit=limit,
            offset=offset,
        )
    except CategoryError as exc:
        _raise_http(exc)

    return CategoryListResponse(
        items=[_to_response(item) for item in kategori],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post(
    "",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Buat kategori baru",
)
def create_category(
    payload: CategoryCreate,
    current_user: CurrentUser,
    session: SessionDep,
) -> CategoryResponse:
    """Buat kategori sendiri, misalnya "Olahraga" atau "Keluarga"."""
    try:
        kategori = category_service.create_category(
            session,
            user_id=current_user.id,
            name=payload.name,
            kind=payload.kind.value,
            parent_id=payload.parent_id,
            icon=payload.icon,
            color=payload.color,
        )
        session.commit()
    except CategoryError as exc:
        session.rollback()
        _raise_http(exc)

    return _to_response(kategori)


@router.post(
    "/defaults",
    response_model=CategoryListResponse,
    summary="Muat kategori bawaan",
)
def load_default_categories(
    current_user: CurrentUser,
    session: SessionDep,
) -> CategoryListResponse:
    """Muat kategori bawaan bahasa Indonesia untuk pengguna ini.

    Berguna untuk pengguna yang mendaftar sebelum fitur kategori bawaan ada.
    Aman dipanggil berulang: kategori yang sudah ada tidak dibuat lagi.
    """
    try:
        # Jumlah kategori yang dibuat tidak perlu dikembalikan: jawabannya
        # sudah berisi daftar lengkap kategori pengguna.
        category_service.seed_default_categories(session, user_id=current_user.id)
        session.commit()
    except CategoryError as exc:
        session.rollback()
        _raise_http(exc)

    kategori, total = category_service.list_categories(session, user_id=current_user.id, limit=500)

    return CategoryListResponse(
        items=[_to_response(item) for item in kategori],
        total=total,
        limit=500,
        offset=0,
    )


@router.get("/{category_id}", response_model=CategoryResponse, summary="Detail satu kategori")
def read_category(
    category_id: str,
    current_user: CurrentUser,
    session: SessionDep,
) -> CategoryResponse:
    """Ambil detail satu kategori milik pengguna."""
    try:
        kategori = category_service.get_category(
            session, user_id=current_user.id, category_id=category_id
        )
    except CategoryError as exc:
        _raise_http(exc)

    return _to_response(kategori)


@router.patch("/{category_id}", response_model=CategoryResponse, summary="Ubah kategori")
def update_category(
    category_id: str,
    payload: CategoryUpdate,
    current_user: CurrentUser,
    session: SessionDep,
) -> CategoryResponse:
    """Ubah nama, ikon, atau warna kategori."""
    try:
        kategori = category_service.update_category(
            session,
            user_id=current_user.id,
            category_id=category_id,
            name=payload.name,
            parent_id=payload.parent_id,
            icon=payload.icon,
            color=payload.color,
        )
        session.commit()
    except CategoryError as exc:
        session.rollback()
        _raise_http(exc)

    return _to_response(kategori)


@router.post(
    "/{category_id}/archive",
    response_model=CategoryResponse,
    summary="Arsipkan kategori",
)
def archive_category(
    category_id: str,
    current_user: CurrentUser,
    session: SessionDep,
) -> CategoryResponse:
    """Arsipkan kategori milik pengguna.

    Kategori bawaan tidak bisa diarsipkan, supaya selalu ada tempat untuk
    setiap jenis transaksi.
    """
    try:
        kategori = category_service.archive_category(
            session, user_id=current_user.id, category_id=category_id
        )
        session.commit()
    except CategoryError as exc:
        session.rollback()
        _raise_http(exc)

    return _to_response(kategori)


@router.post(
    "/{category_id}/unarchive",
    response_model=CategoryResponse,
    summary="Kembalikan kategori dari arsip",
)
def unarchive_category(
    category_id: str,
    current_user: CurrentUser,
    session: SessionDep,
) -> CategoryResponse:
    """Kembalikan kategori yang diarsipkan supaya aktif lagi."""
    try:
        kategori = category_service.unarchive_category(
            session, user_id=current_user.id, category_id=category_id
        )
        session.commit()
    except CategoryError as exc:
        session.rollback()
        _raise_http(exc)

    return _to_response(kategori)


@router.delete(
    "/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Hapus kategori",
)
def delete_category(
    category_id: str,
    current_user: CurrentUser,
    session: SessionDep,
) -> None:
    """Hapus kategori milik pengguna.

    Hanya boleh untuk kategori buatan sendiri yang belum dipakai transaksi
    apa pun. Kategori yang sudah dipakai harus diarsipkan saja, supaya
    transaksi lamanya tetap punya kategori.
    """
    try:
        category_service.delete_category(session, user_id=current_user.id, category_id=category_id)
        session.commit()
    except CategoryError as exc:
        session.rollback()
        _raise_http(exc)

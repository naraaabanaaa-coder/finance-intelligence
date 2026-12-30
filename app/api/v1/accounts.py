"""Endpoint akun (wadah uang).

Semua endpoint di sini memakai ``CurrentUser``, jadi pengguna yang belum masuk
tidak bisa menyentuh data apa pun. Setiap pencarian data dibatasi pada
``current_user.id`` — inilah pemeriksaan kepemilikan.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, SessionDep
from app.models import Account
from app.schemas.account import (
    AccountCreate,
    AccountListResponse,
    AccountResponse,
    AccountUpdate,
)
from app.services import account_service
from app.services.account_service import AccountError

router = APIRouter(prefix="/accounts", tags=["akun"])


def _raise_http(exc: AccountError) -> None:
    """Ubah AccountError menjadi jawaban HTTP dengan pesan bahasa Indonesia."""
    raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


def _to_response(session: Session, akun: Account) -> AccountResponse:
    """Ubah model akun menjadi bentuk jawaban, lengkap dengan saldo.

    Saldo dihitung di sini (lewat service), bukan diambil dari kolom —
    karena saldo memang tidak disimpan di database.
    """
    return AccountResponse(
        id=akun.id,
        name=akun.name,
        type=akun.type,
        type_label=account_service.type_label(akun.type),
        currency=akun.currency,
        opening_balance_minor=akun.opening_balance_minor,
        balance_minor=account_service.calculate_balance(session, account=akun),
        icon=akun.icon,
        color=akun.color,
        description=akun.description,
        is_archived=akun.is_archived,
        created_at=akun.created_at,
    )


@router.get("", response_model=AccountListResponse, summary="Daftar akun/kantong")
def list_accounts(
    current_user: CurrentUser,
    session: SessionDep,
    include_archived: bool = Query(default=False, description="Sertakan akun yang diarsipkan"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> AccountListResponse:
    """Daftar akun milik pengguna yang sedang masuk.

    Akun yang diarsipkan disembunyikan secara bawaan.
    """
    akun, total = account_service.list_accounts(
        session,
        user_id=current_user.id,
        include_archived=include_archived,
        limit=limit,
        offset=offset,
    )

    return AccountListResponse(
        items=[_to_response(session, item) for item in akun],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post(
    "",
    response_model=AccountResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Buat akun baru",
)
def create_account(
    payload: AccountCreate,
    current_user: CurrentUser,
    session: SessionDep,
) -> AccountResponse:
    """Buat wadah uang baru (dompet, rekening, dompet digital, dan seterusnya)."""
    try:
        akun = account_service.create_account(
            session,
            user_id=current_user.id,
            name=payload.name,
            account_type=payload.type.value,
            currency=payload.currency,
            opening_balance_minor=payload.opening_balance_minor,
            icon=payload.icon,
            color=payload.color,
            description=payload.description,
        )
        session.commit()
    except AccountError as exc:
        session.rollback()
        _raise_http(exc)

    return _to_response(session, akun)


@router.get("/{account_id}", response_model=AccountResponse, summary="Detail satu akun")
def read_account(
    account_id: str,
    current_user: CurrentUser,
    session: SessionDep,
) -> AccountResponse:
    """Ambil detail satu akun milik pengguna.

    Kalau akunnya milik pengguna lain, jawabannya 404 — bukan 403 — supaya
    orang tidak bisa menebak id akun yang ada.
    """
    try:
        akun = account_service.get_account(session, user_id=current_user.id, account_id=account_id)
    except AccountError as exc:
        _raise_http(exc)

    return _to_response(session, akun)


@router.patch("/{account_id}", response_model=AccountResponse, summary="Ubah akun")
def update_account(
    account_id: str,
    payload: AccountUpdate,
    current_user: CurrentUser,
    session: SessionDep,
) -> AccountResponse:
    """Ubah nama, jenis, atau saldo awal akun."""
    try:
        akun = account_service.update_account(
            session,
            user_id=current_user.id,
            account_id=account_id,
            name=payload.name,
            account_type=payload.type.value if payload.type is not None else None,
            opening_balance_minor=payload.opening_balance_minor,
            icon=payload.icon,
            update_icon="icon" in payload.model_fields_set,
            color=payload.color,
            update_color="color" in payload.model_fields_set,
            description=payload.description,
            update_description="description" in payload.model_fields_set,
        )
        session.commit()
    except AccountError as exc:
        session.rollback()
        _raise_http(exc)

    return _to_response(session, akun)


@router.post(
    "/{account_id}/archive",
    response_model=AccountResponse,
    summary="Arsipkan akun",
)
def archive_account(
    account_id: str,
    current_user: CurrentUser,
    session: SessionDep,
) -> AccountResponse:
    """Arsipkan akun.

    Akun tidak dihapus, karena transaksinya masih perlu merujuknya. Akun yang
    diarsipkan tidak muncul di daftar aktif, tetapi saldonya tetap bisa dilihat
    dan transaksinya tetap terhitung.
    """
    try:
        akun = account_service.archive_account(
            session, user_id=current_user.id, account_id=account_id
        )
        session.commit()
    except AccountError as exc:
        session.rollback()
        _raise_http(exc)

    return _to_response(session, akun)


@router.post(
    "/{account_id}/unarchive",
    response_model=AccountResponse,
    summary="Kembalikan akun dari arsip",
)
def unarchive_account(
    account_id: str,
    current_user: CurrentUser,
    session: SessionDep,
) -> AccountResponse:
    """Kembalikan akun yang diarsipkan supaya aktif lagi."""
    try:
        akun = account_service.unarchive_account(
            session, user_id=current_user.id, account_id=account_id
        )
        session.commit()
    except AccountError as exc:
        session.rollback()
        _raise_http(exc)

    return _to_response(session, akun)

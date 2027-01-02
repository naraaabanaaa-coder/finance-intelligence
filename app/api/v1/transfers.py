"""Endpoint transfer antar-kantong dan tarik tunai."""

from __future__ import annotations

from datetime import date
from typing import Annotated, NoReturn

from fastapi import APIRouter, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, SessionDep
from app.models import AccountTransfer
from app.schemas.transfer import (
    TransferAccountRef,
    TransferCreate,
    TransferListResponse,
    TransferResponse,
    TransferUpdate,
)
from app.services import account_service, transfer_service
from app.services.transfer_service import TransferError

router = APIRouter(prefix="/transfers", tags=["transfer"])


def _raise_http(exc: TransferError) -> NoReturn:
    raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


def _ip_pemohon(request: Request) -> str | None:
    if request.client is None:
        return None
    return request.client.host


def _to_response(session: Session, transfer: AccountTransfer) -> TransferResponse:
    from_acc = transfer.from_account
    to_acc = transfer.to_account
    return TransferResponse(
        id=transfer.id,
        transfer_type=transfer.transfer_type,
        transfer_type_label=transfer_service.transfer_type_label(transfer.transfer_type),
        amount_minor=transfer.amount_minor,
        currency=transfer.currency,
        occurred_at=transfer.occurred_at,
        occurred_at_utc=transfer.occurred_at_utc,
        timezone=transfer.timezone,
        description=transfer.description,
        from_account=TransferAccountRef(
            id=from_acc.id,
            name=from_acc.name,
            type=from_acc.type,
            color=from_acc.color,
            icon=from_acc.icon,
            balance_minor=account_service.calculate_balance(session, account=from_acc),
        ),
        to_account=TransferAccountRef(
            id=to_acc.id,
            name=to_acc.name,
            type=to_acc.type,
            color=to_acc.color,
            icon=to_acc.icon,
            balance_minor=account_service.calculate_balance(session, account=to_acc),
        ),
        created_at=transfer.created_at,
        updated_at=transfer.updated_at,
    )


@router.get("", response_model=TransferListResponse, summary="Daftar transfer antar-kantong")
def list_transfers(
    current_user: CurrentUser,
    session: SessionDep,
    account_id: Annotated[str | None, Query(max_length=40)] = None,
    transfer_type: Annotated[str | None, Query(alias="type", max_length=20)] = None,
    tanggal_dari: Annotated[date | None, Query(alias="from")] = None,
    tanggal_sampai: Annotated[date | None, Query(alias="to")] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TransferListResponse:
    try:
        items, total = transfer_service.list_transfers(
            session,
            user_id=current_user.id,
            account_id=account_id,
            transfer_type=transfer_type,
            tanggal_dari=tanggal_dari,
            tanggal_sampai=tanggal_sampai,
            limit=limit,
            offset=offset,
        )
    except TransferError as exc:
        _raise_http(exc)

    return TransferListResponse(
        items=[_to_response(session, item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post(
    "",
    response_model=TransferResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Catat transfer antar-kantong atau tarik tunai",
)
def create_transfer(
    payload: TransferCreate,
    request: Request,
    current_user: CurrentUser,
    session: SessionDep,
) -> TransferResponse:
    try:
        transfer = transfer_service.create_transfer(
            session,
            user_id=current_user.id,
            timezone_pengguna=current_user.timezone,
            from_account_id=payload.from_account_id,
            to_account_id=payload.to_account_id,
            amount_minor=payload.amount_minor,
            transfer_type=payload.transfer_type.value,
            occurred_at=payload.occurred_at,
            timezone=payload.timezone,
            description=payload.description,
            ip_address=_ip_pemohon(request),
        )
        session.commit()
    except TransferError as exc:
        session.rollback()
        _raise_http(exc)

    return _to_response(session, transfer)


@router.get("/{transfer_id}", response_model=TransferResponse, summary="Detail satu transfer")
def read_transfer(
    transfer_id: str,
    current_user: CurrentUser,
    session: SessionDep,
) -> TransferResponse:
    try:
        transfer = transfer_service.get_transfer(
            session, user_id=current_user.id, transfer_id=transfer_id
        )
    except TransferError as exc:
        _raise_http(exc)

    return _to_response(session, transfer)


@router.patch("/{transfer_id}", response_model=TransferResponse, summary="Ubah transfer")
def update_transfer(
    transfer_id: str,
    payload: TransferUpdate,
    request: Request,
    current_user: CurrentUser,
    session: SessionDep,
) -> TransferResponse:
    try:
        transfer = transfer_service.update_transfer(
            session,
            user_id=current_user.id,
            transfer_id=transfer_id,
            timezone_pengguna=current_user.timezone,
            from_account_id=payload.from_account_id,
            to_account_id=payload.to_account_id,
            amount_minor=payload.amount_minor,
            transfer_type=(
                payload.transfer_type.value if payload.transfer_type is not None else None
            ),
            occurred_at=payload.occurred_at,
            timezone=payload.timezone,
            description=payload.description,
            update_description="description" in payload.model_fields_set,
            ip_address=_ip_pemohon(request),
        )
        session.commit()
    except TransferError as exc:
        session.rollback()
        _raise_http(exc)

    return _to_response(session, transfer)


@router.delete(
    "/{transfer_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Hapus transfer antar-kantong",
)
def delete_transfer(
    transfer_id: str,
    request: Request,
    current_user: CurrentUser,
    session: SessionDep,
) -> Response:
    try:
        transfer_service.delete_transfer(
            session,
            user_id=current_user.id,
            transfer_id=transfer_id,
            ip_address=_ip_pemohon(request),
        )
        session.commit()
    except TransferError as exc:
        session.rollback()
        _raise_http(exc)

    return Response(status_code=status.HTTP_204_NO_CONTENT)

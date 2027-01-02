"""Bentuk data untuk transfer antar-kantong dan tarik tunai."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class TransferKind(StrEnum):
    """Jenis perpindahan antar-kantong."""

    TRANSFER = "transfer"
    CASH_WITHDRAWAL = "cash_withdrawal"
    CASH_DEPOSIT = "cash_deposit"


TRANSFER_TYPE_LABELS_ID: dict[str, str] = {
    TransferKind.TRANSFER.value: "Transfer Antar-Kantong",
    TransferKind.CASH_WITHDRAWAL.value: "Tarik Tunai",
    TransferKind.CASH_DEPOSIT.value: "Setor Tunai",
}


class TransferAccountRef(BaseModel):
    """Ringkasan kantong asal/tujuan beserta saldo terkini."""

    id: str
    name: str
    type: str
    color: str | None = None
    icon: str | None = None
    balance_minor: int


class TransferCreate(BaseModel):
    """Data saat mencatat perpindahan saldo antar-kantong."""

    from_account_id: str = Field(min_length=1, max_length=40, description="ID kantong asal")
    to_account_id: str = Field(min_length=1, max_length=40, description="ID kantong tujuan")
    amount_minor: int = Field(gt=0, description="Nominal transfer (> 0)")
    transfer_type: TransferKind = Field(
        default=TransferKind.TRANSFER,
        description="transfer, cash_withdrawal, atau cash_deposit",
    )
    occurred_at: datetime = Field(description="Waktu transfer (waktu lokal pengguna)")
    timezone: str | None = Field(default=None, max_length=64)
    description: str | None = Field(default=None, max_length=255)


class TransferUpdate(BaseModel):
    """Data saat mengubah transfer antar-kantong."""

    from_account_id: str | None = Field(default=None, min_length=1, max_length=40)
    to_account_id: str | None = Field(default=None, min_length=1, max_length=40)
    amount_minor: int | None = Field(default=None, gt=0)
    transfer_type: TransferKind | None = None
    occurred_at: datetime | None = None
    timezone: str | None = Field(default=None, max_length=64)
    description: str | None = Field(default=None, max_length=255)


class TransferResponse(BaseModel):
    """Data transfer antar-kantong yang dikirim ke aplikasi."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    transfer_type: str
    transfer_type_label: str
    amount_minor: int
    currency: str
    occurred_at: datetime
    occurred_at_utc: datetime
    timezone: str
    description: str | None = None
    from_account: TransferAccountRef
    to_account: TransferAccountRef
    created_at: datetime
    updated_at: datetime


class TransferListResponse(BaseModel):
    """Daftar transfer antar-kantong dengan paginasi."""

    items: list[TransferResponse]
    total: int
    limit: int
    offset: int

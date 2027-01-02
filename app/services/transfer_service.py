"""Aturan bisnis perpindahan saldo antar-kantong (termasuk tarik tunai).

Transfer antar-kantong:
- mengurangi saldo kantong asal sejumlah ``amount_minor``,
- menambah saldo kantong tujuan sejumlah ``amount_minor``,
- tidak mengubah total keseluruhan saldo aset pengguna,
- tidak dicatat sebagai pemasukan atau pengeluaran.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from app.core.errors import ErrorCode
from app.models import Account, AccountTransfer, AuditAction, TransferType
from app.repositories import account_repository, audit_log_repository, transfer_repository
from app.schemas.transfer import TRANSFER_TYPE_LABELS_ID
from app.services import account_service, money_parser, transaction_service

BATAS_JUMLAH_MAKSIMAL = money_parser.BATAS_JUMLAH_MAKSIMAL
ZONA_WAKTU_DEFAULT = transaction_service.ZONA_WAKTU_DEFAULT


class TransferError(Exception):
    """Kegagalan aturan bisnis transfer dengan pesan aman bahasa Indonesia."""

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


def _not_found(message: str) -> TransferError:
    return TransferError(message, code=ErrorCode.NOT_FOUND, status_code=404)


def _conflict(message: str) -> TransferError:
    return TransferError(message, code=ErrorCode.CONFLICT, status_code=409)


def transfer_type_label(transfer_type: str) -> str:
    return TRANSFER_TYPE_LABELS_ID.get(transfer_type, "Transfer Antar-Kantong")


def _clean_text(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


def _validate_amount(amount_minor: int) -> None:
    if amount_minor <= 0:
        raise TransferError("Nominal transfer harus lebih dari nol.")
    if amount_minor > BATAS_JUMLAH_MAKSIMAL:
        raise TransferError(
            "Nominal transfer melebihi batas wajar (maksimal Rp 1 triliun). "
            "Mohon periksa kembali nominalnya."
        )


def _require_account(session: Session, *, user_id: str, account_id: str, label: str) -> Account:
    account = account_repository.get_account(session, user_id=user_id, account_id=account_id)
    if account is None:
        raise _not_found(f"{label} tidak ditemukan.")
    if account.is_archived:
        raise _conflict(f"{label} '{account.name}' sudah diarsipkan dan tidak bisa dipakai.")
    return account


def _infer_transfer_type(
    from_acc: Account, to_acc: Account, requested_type: str | None
) -> str:
    if (
        requested_type is not None
        and requested_type in TransferType.ALL
        and requested_type != TransferType.TRANSFER
    ):
        return requested_type
    if to_acc.type == "cash" and from_acc.type != "cash":
        return TransferType.CASH_WITHDRAWAL
    if from_acc.type == "cash" and to_acc.type != "cash":
        return TransferType.CASH_DEPOSIT
    return TransferType.TRANSFER


def _check_sufficient_balance(
    session: Session,
    *,
    account: Account,
    amount_minor: int,
    refund_minor: int = 0,
) -> None:
    """Cegah saldo kantong asal menjadi negatif saat transfer/tarik tunai.

    Kartu kredit dikecualikan karena memang mendukung saldo negatif (utang).
    """
    if account.type == "credit_card":
        return

    current_balance = Decimal(account_service.calculate_balance(session, account=account))
    available = current_balance + Decimal(refund_minor)
    if available < Decimal(amount_minor):
        tersedia = int(max(available, Decimal(0)))
        raise TransferError(
            f"Saldo {account.name} tidak mencukupi untuk transfer ini "
            f"(tersedia Rp {tersedia:,}, dibutuhkan Rp {amount_minor:,}).".replace(",", ".")
        )


def _audit(
    session: Session,
    *,
    user_id: str,
    transfer: AccountTransfer,
    action: str,
    changes: dict[str, Any],
    ip_address: str | None = None,
) -> None:
    audit_log_repository.add_audit_log(
        session,
        user_id=user_id,
        entity="account_transfers",
        entity_id=transfer.id,
        action=action,
        changes=changes,
        ip_address=ip_address,
    )


def create_transfer(
    session: Session,
    *,
    user_id: str,
    timezone_pengguna: str = ZONA_WAKTU_DEFAULT,
    from_account_id: str,
    to_account_id: str,
    amount_minor: int,
    transfer_type: str | None = None,
    occurred_at: datetime,
    timezone: str | None = None,
    description: str | None = None,
    ip_address: str | None = None,
) -> AccountTransfer:
    """Buat perpindahan saldo antar-kantong (atau tarik tunai)."""
    _validate_amount(amount_minor)
    if from_account_id == to_account_id:
        raise TransferError("Kantong asal dan kantong tujuan tidak boleh sama.")

    from_acc = _require_account(
        session, user_id=user_id, account_id=from_account_id, label="Kantong asal"
    )
    to_acc = _require_account(
        session, user_id=user_id, account_id=to_account_id, label="Kantong tujuan"
    )

    _check_sufficient_balance(session, account=from_acc, amount_minor=amount_minor)

    resolved_type = _infer_transfer_type(from_acc, to_acc, transfer_type)
    nama_zona = (timezone or timezone_pengguna or ZONA_WAKTU_DEFAULT).strip()
    try:
        waktu_lokal, waktu_utc = transaction_service.hitung_waktu_transaksi(occurred_at, nama_zona)
    except transaction_service.TransactionError as exc:
        raise TransferError(exc.message, code=exc.code, status_code=exc.status_code) from exc

    desc = _clean_text(description)
    if desc is None and resolved_type == TransferType.CASH_WITHDRAWAL:
        desc = f"Tarik tunai dari {from_acc.name} ke {to_acc.name}"
    elif desc is None and resolved_type == TransferType.CASH_DEPOSIT:
        desc = f"Setor tunai dari {from_acc.name} ke {to_acc.name}"

    transfer = transfer_repository.create_transfer(
        session,
        data={
            "user_id": user_id,
            "from_account_id": from_acc.id,
            "to_account_id": to_acc.id,
            "amount_minor": amount_minor,
            "currency": from_acc.currency,
            "transfer_type": resolved_type,
            "occurred_at": waktu_lokal,
            "occurred_at_utc": waktu_utc,
            "timezone": nama_zona,
            "description": desc,
        },
    )
    _audit(
        session,
        user_id=user_id,
        transfer=transfer,
        action=AuditAction.CREATE,
        changes={
            "from_account_id": from_acc.id,
            "to_account_id": to_acc.id,
            "amount_minor": amount_minor,
            "transfer_type": resolved_type,
        },
        ip_address=ip_address,
    )
    reloaded = transfer_repository.get_transfer(session, user_id=user_id, transfer_id=transfer.id)
    assert reloaded is not None
    return reloaded


def list_transfers(
    session: Session,
    *,
    user_id: str,
    account_id: str | None = None,
    transfer_type: str | None = None,
    tanggal_dari: date | None = None,
    tanggal_sampai: date | None = None,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[AccountTransfer], int]:
    """Daftar transfer antar-kantong milik pengguna."""
    if transfer_type is not None and transfer_type not in TransferType.ALL:
        raise TransferError("Jenis transfer tidak dikenal.")
    items = transfer_repository.list_transfers(
        session,
        user_id=user_id,
        account_id=account_id,
        transfer_type=transfer_type,
        tanggal_dari=tanggal_dari,
        tanggal_sampai=tanggal_sampai,
        limit=limit,
        offset=offset,
    )
    total = transfer_repository.count_transfers(
        session,
        user_id=user_id,
        account_id=account_id,
        transfer_type=transfer_type,
        tanggal_dari=tanggal_dari,
        tanggal_sampai=tanggal_sampai,
    )
    return items, total


def get_transfer(session: Session, *, user_id: str, transfer_id: str) -> AccountTransfer:
    transfer = transfer_repository.get_transfer(
        session, user_id=user_id, transfer_id=transfer_id
    )
    if transfer is None:
        raise _not_found("Data transfer tidak ditemukan.")
    return transfer


def update_transfer(
    session: Session,
    *,
    user_id: str,
    transfer_id: str,
    timezone_pengguna: str = ZONA_WAKTU_DEFAULT,
    from_account_id: str | None = None,
    to_account_id: str | None = None,
    amount_minor: int | None = None,
    transfer_type: str | None = None,
    occurred_at: datetime | None = None,
    timezone: str | None = None,
    description: str | None = None,
    update_description: bool = False,
    ip_address: str | None = None,
) -> AccountTransfer:
    """Ubah transfer antar-kantong dan validasi ulang kecukupan saldo."""
    transfer = get_transfer(session, user_id=user_id, transfer_id=transfer_id)

    new_from_id = from_account_id or transfer.from_account_id
    new_to_id = to_account_id or transfer.to_account_id
    new_amount = amount_minor if amount_minor is not None else transfer.amount_minor

    _validate_amount(new_amount)
    if new_from_id == new_to_id:
        raise TransferError("Kantong asal dan kantong tujuan tidak boleh sama.")

    from_acc = _require_account(
        session, user_id=user_id, account_id=new_from_id, label="Kantong asal"
    )
    to_acc = _require_account(
        session, user_id=user_id, account_id=new_to_id, label="Kantong tujuan"
    )

    # Jika kantong asal sama, kembalikan nominal lama dulu sebelum cek kecukupan.
    refund = transfer.amount_minor if new_from_id == transfer.from_account_id else 0
    _check_sufficient_balance(
        session, account=from_acc, amount_minor=new_amount, refund_minor=refund
    )

    # Jika kantong tujuan lama berubah, pastikan saldo tujuan lama tidak jadi minus.
    if new_to_id != transfer.to_account_id:
        old_to = account_repository.get_account(
            session, user_id=user_id, account_id=transfer.to_account_id
        )
        if old_to is not None and old_to.type != "credit_card":
            old_to_balance = Decimal(account_service.calculate_balance(session, account=old_to))
            if old_to_balance < Decimal(transfer.amount_minor):
                raise TransferError(
                    f"Tidak dapat memindahkan kantong tujuan dari {old_to.name} karena "
                    "saldonya sudah terpakai."
                )

    updates: dict[str, Any] = {
        "from_account_id": from_acc.id,
        "to_account_id": to_acc.id,
        "amount_minor": new_amount,
        "transfer_type": _infer_transfer_type(
            from_acc, to_acc, transfer_type or transfer.transfer_type
        ),
    }

    if occurred_at is not None:
        nama_zona = (timezone or transfer.timezone or timezone_pengguna).strip()
        try:
            waktu_lokal, waktu_utc = transaction_service.hitung_waktu_transaksi(
                occurred_at, nama_zona
            )
        except transaction_service.TransactionError as exc:
            raise TransferError(exc.message, code=exc.code, status_code=exc.status_code) from exc
        updates["occurred_at"] = waktu_lokal
        updates["occurred_at_utc"] = waktu_utc
        updates["timezone"] = nama_zona

    if update_description:
        updates["description"] = _clean_text(description)

    transfer = transfer_repository.update_transfer(session, transfer, data=updates)
    _audit(
        session,
        user_id=user_id,
        transfer=transfer,
        action=AuditAction.UPDATE,
        changes={
            "from_account_id": from_acc.id,
            "to_account_id": to_acc.id,
            "amount_minor": new_amount,
        },
        ip_address=ip_address,
    )
    reloaded = transfer_repository.get_transfer(session, user_id=user_id, transfer_id=transfer.id)
    assert reloaded is not None
    return reloaded


def delete_transfer(
    session: Session,
    *,
    user_id: str,
    transfer_id: str,
    ip_address: str | None = None,
) -> None:
    """Hapus catatan transfer antar-kantong. Saldo kedua kantong otomatis dihitung ulang."""
    transfer = get_transfer(session, user_id=user_id, transfer_id=transfer_id)
    _audit(
        session,
        user_id=user_id,
        transfer=transfer,
        action=AuditAction.DELETE,
        changes={
            "from_account_id": transfer.from_account_id,
            "to_account_id": transfer.to_account_id,
            "amount_minor": transfer.amount_minor,
            "transfer_type": transfer.transfer_type,
        },
        ip_address=ip_address,
    )
    transfer_repository.delete_transfer(session, transfer)

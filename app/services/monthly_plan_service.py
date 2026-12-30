"""Aturan bisnis dan perhitungan rencana bulanan beserta realisasinya.

Semua perhitungan uang memakai ``Decimal`` (bukan ``float``).
Modul ini terpisah sepenuhnya dari ``transactions`` dan dashboard.
"""

from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_EVEN, Decimal
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ErrorCode
from app.models import Account, MonthlyPlan, MonthlyPlanItem
from app.repositories import account_repository, category_repository, monthly_plan_repository
from app.schemas.monthly_plan import PLAN_TYPE_LABELS_ID, PlanEntryType
from app.services import account_service, money_parser

BATAS_JUMLAH_MAKSIMAL = money_parser.BATAS_JUMLAH_MAKSIMAL

_NAMA_BULAN_ID = (
    "",
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember",
)

_ROUND_PCT = Decimal("0.01")


class MonthlyPlanError(Exception):
    """Kegagalan aturan bisnis rencana bulanan dengan pesan aman bahasa Indonesia."""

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


def month_label(year: int, month: int) -> str:
    """Format label bulan bahasa Indonesia, misal 'Januari 2027'."""
    if 1 <= month <= 12:
        return f"{_NAMA_BULAN_ID[month]} {year}"
    return f"{month:02d}/{year}"


def type_label(entry_type: str) -> str:
    """Label jenis pos/realisasi dalam bahasa Indonesia."""
    try:
        return PLAN_TYPE_LABELS_ID[PlanEntryType(entry_type)]
    except ValueError:
        return entry_type


def _not_found(message: str) -> MonthlyPlanError:
    return MonthlyPlanError(message, code=ErrorCode.NOT_FOUND, status_code=404)


def _conflict(message: str) -> MonthlyPlanError:
    return MonthlyPlanError(message, code=ErrorCode.CONFLICT, status_code=409)


def _clean_optional_text(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


def _validate_amount(amount_minor: int, label: str = "Nominal") -> None:
    if amount_minor <= 0:
        raise MonthlyPlanError(f"{label} harus lebih dari nol.")
    if amount_minor > BATAS_JUMLAH_MAKSIMAL:
        raise MonthlyPlanError(
            f"{label} melebihi batas wajar (maksimal Rp 1 triliun). Mohon periksa kembali."
        )


def _progress_percent(actual: Decimal, planned: Decimal) -> float | None:
    if planned <= 0:
        return None
    pct = (actual / planned * Decimal("100")).quantize(_ROUND_PCT, rounding=ROUND_HALF_EVEN)
    return float(pct)


def _require_account(session: Session, *, user_id: str, account_id: str) -> Account:
    account = account_repository.get_account(session, user_id=user_id, account_id=account_id)
    if account is None:
        raise _not_found("Kantong/akun tidak ditemukan.")
    return account


def _require_category(session: Session, *, user_id: str, category_id: str) -> None:
    category = category_repository.get_category(session, user_id=user_id, category_id=category_id)
    if category is None:
        raise _not_found("Kategori tidak ditemukan.")


def _require_plan(session: Session, *, user_id: str, plan_id: str) -> MonthlyPlan:
    plan = monthly_plan_repository.get_plan(session, user_id=user_id, plan_id=plan_id)
    if plan is None:
        raise _not_found("Rencana bulanan tidak ditemukan.")
    return plan


# ---------------------------------------------------------------------------
# Perhitungan ringkasan & penyusunan respons
# ---------------------------------------------------------------------------


def _compute_plan_payload(plan: MonthlyPlan, *, include_details: bool) -> dict[str, Any]:
    """Hitung seluruh angka rencana vs realisasi memakai ``Decimal``."""
    actual_by_item: dict[str, Decimal] = {}
    count_by_item: dict[str, int] = {}

    actual_income = Decimal(0)
    actual_expense = Decimal(0)
    unplanned_income = Decimal(0)
    unplanned_expense = Decimal(0)

    pockets: dict[str, dict[str, Any]] = {}

    def _ensure_pocket(account: Account) -> dict[str, Any]:
        if account.id not in pockets:
            pockets[account.id] = {
                "account_id": account.id,
                "account_name": account.name,
                "account_type": account.type,
                "account_type_label": account_service.type_label(account.type),
                "account_icon": account.icon,
                "account_color": account.color,
                "planned_income": Decimal(0),
                "planned_expense": Decimal(0),
                "actual_income": Decimal(0),
                "actual_expense": Decimal(0),
            }
        return pockets[account.id]

    planned_income = Decimal(0)
    planned_expense = Decimal(0)

    for item in plan.items:
        amt = Decimal(item.planned_amount_minor)
        bucket = _ensure_pocket(item.account)
        if item.type == PlanEntryType.INCOME.value:
            planned_income += amt
            bucket["planned_income"] += amt
        else:
            planned_expense += amt
            bucket["planned_expense"] += amt

    for real in plan.realizations:
        amt = Decimal(real.amount_minor)
        bucket = _ensure_pocket(real.account)
        if real.type == PlanEntryType.INCOME.value:
            actual_income += amt
            bucket["actual_income"] += amt
            if real.plan_item_id is None:
                unplanned_income += amt
        else:
            actual_expense += amt
            bucket["actual_expense"] += amt
            if real.plan_item_id is None:
                unplanned_expense += amt

        if real.plan_item_id is not None:
            actual_by_item[real.plan_item_id] = (
                actual_by_item.get(real.plan_item_id, Decimal(0)) + amt
            )
            count_by_item[real.plan_item_id] = count_by_item.get(real.plan_item_id, 0) + 1

    summary = {
        "planned_income_minor": int(planned_income),
        "actual_income_minor": int(actual_income),
        "income_diff_minor": int(actual_income - planned_income),
        "income_progress_percent": _progress_percent(actual_income, planned_income),
        "planned_expense_minor": int(planned_expense),
        "actual_expense_minor": int(actual_expense),
        "expense_diff_minor": int(actual_expense - planned_expense),
        "expense_remaining_minor": int(planned_expense - actual_expense),
        "expense_progress_percent": _progress_percent(actual_expense, planned_expense),
        "planned_net_minor": int(planned_income - planned_expense),
        "actual_net_minor": int(actual_income - actual_expense),
        "unplanned_income_minor": int(unplanned_income),
        "unplanned_expense_minor": int(unplanned_expense),
        "item_count": len(plan.items),
        "realization_count": len(plan.realizations),
    }

    base: dict[str, Any] = {
        "id": plan.id,
        "year": plan.year,
        "month": plan.month,
        "month_label": month_label(plan.year, plan.month),
        "title": plan.title,
        "notes": plan.notes,
        "currency": plan.currency,
        "summary": summary,
        "created_at": plan.created_at,
        "updated_at": plan.updated_at,
    }

    if not include_details:
        return base

    item_rows: list[dict[str, Any]] = []
    for item in plan.items:
        planned = Decimal(item.planned_amount_minor)
        actual = actual_by_item.get(item.id, Decimal(0))
        remaining = planned - actual
        is_expense = item.type == PlanEntryType.EXPENSE.value
        item_rows.append(
            {
                "id": item.id,
                "plan_id": item.plan_id,
                "account_id": item.account_id,
                "account_name": item.account.name,
                "account_type": item.account.type,
                "account_color": item.account.color,
                "category_id": item.category_id,
                "category_name": item.category.name if item.category is not None else None,
                "type": item.type,
                "type_label": type_label(item.type),
                "name": item.name,
                "planned_amount_minor": int(planned),
                "actual_amount_minor": int(actual),
                "remaining_amount_minor": int(remaining),
                "progress_percent": _progress_percent(actual, planned),
                "realization_count": count_by_item.get(item.id, 0),
                "is_over_budget": is_expense and actual > planned,
                "is_achieved": (not is_expense) and actual >= planned,
                "notes": item.notes,
                "sort_order": item.sort_order,
                "created_at": item.created_at,
            }
        )

    realization_rows: list[dict[str, Any]] = [
        {
            "id": real.id,
            "plan_id": real.plan_id,
            "plan_item_id": real.plan_item_id,
            "plan_item_name": real.plan_item.name if real.plan_item is not None else None,
            "account_id": real.account_id,
            "account_name": real.account.name,
            "account_color": real.account.color,
            "type": real.type,
            "type_label": type_label(real.type),
            "amount_minor": int(real.amount_minor),
            "occurred_on": real.occurred_on,
            "description": real.description,
            "created_at": real.created_at,
        }
        for real in plan.realizations
    ]

    pocket_rows: list[dict[str, Any]] = [
        {
            "account_id": data["account_id"],
            "account_name": data["account_name"],
            "account_type": data["account_type"],
            "account_type_label": data["account_type_label"],
            "account_icon": data["account_icon"],
            "account_color": data["account_color"],
            "planned_income_minor": int(data["planned_income"]),
            "planned_expense_minor": int(data["planned_expense"]),
            "planned_net_minor": int(data["planned_income"] - data["planned_expense"]),
            "actual_income_minor": int(data["actual_income"]),
            "actual_expense_minor": int(data["actual_expense"]),
            "actual_net_minor": int(data["actual_income"] - data["actual_expense"]),
            "expense_remaining_minor": int(data["planned_expense"] - data["actual_expense"]),
        }
        for data in sorted(pockets.values(), key=lambda d: str(d["account_name"]).lower())
    ]

    base["items"] = item_rows
    base["pocket_breakdown"] = pocket_rows
    base["realizations"] = realization_rows
    base["calculated_by"] = "app"
    return base


# ---------------------------------------------------------------------------
# Operasi rencana bulanan
# ---------------------------------------------------------------------------


def list_plans(
    session: Session,
    *,
    user_id: str,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    """Daftar ringkasan rencana bulanan milik pengguna."""
    plans = monthly_plan_repository.list_plans(session, user_id=user_id, limit=limit, offset=offset)
    total = monthly_plan_repository.count_plans(session, user_id=user_id)
    return [_compute_plan_payload(p, include_details=False) for p in plans], total


def get_plan_detail(session: Session, *, user_id: str, plan_id: str) -> dict[str, Any]:
    """Detail lengkap satu rencana bulanan."""
    plan = _require_plan(session, user_id=user_id, plan_id=plan_id)
    return _compute_plan_payload(plan, include_details=True)


def get_plan_detail_by_month(
    session: Session, *, user_id: str, year: int, month: int
) -> dict[str, Any]:
    """Detail lengkap rencana bulanan berdasarkan tahun & bulan."""
    if not (2000 <= year <= 2100) or not (1 <= month <= 12):
        raise MonthlyPlanError("Tahun atau bulan rencana tidak valid.")
    plan = monthly_plan_repository.get_plan_by_month(
        session, user_id=user_id, year=year, month=month
    )
    if plan is None:
        raise _not_found(f"Belum ada rencana untuk {month_label(year, month)}.")
    return _compute_plan_payload(plan, include_details=True)


def create_plan(
    session: Session,
    *,
    user_id: str,
    currency: str,
    year: int,
    month: int,
    title: str | None = None,
    notes: str | None = None,
) -> dict[str, Any]:
    """Buat rencana baru untuk pasangan (year, month)."""
    existing = monthly_plan_repository.get_plan_by_month(
        session, user_id=user_id, year=year, month=month
    )
    if existing is not None:
        raise _conflict(f"Rencana untuk {month_label(year, month)} sudah ada.")

    try:
        plan = monthly_plan_repository.create_plan(
            session,
            user_id=user_id,
            year=year,
            month=month,
            currency=currency,
            title=_clean_optional_text(title),
            notes=_clean_optional_text(notes),
        )
    except IntegrityError as exc:
        session.rollback()
        raise _conflict(f"Rencana untuk {month_label(year, month)} sudah ada.") from exc

    reloaded = _require_plan(session, user_id=user_id, plan_id=plan.id)
    return _compute_plan_payload(reloaded, include_details=True)


def update_plan(
    session: Session,
    *,
    user_id: str,
    plan_id: str,
    title: str | None = None,
    update_title: bool = False,
    notes: str | None = None,
    update_notes: bool = False,
) -> dict[str, Any]:
    """Ubah judul atau catatan rencana bulanan."""
    plan = _require_plan(session, user_id=user_id, plan_id=plan_id)
    monthly_plan_repository.update_plan(
        session,
        plan,
        title=_clean_optional_text(title),
        update_title=update_title,
        notes=_clean_optional_text(notes),
        update_notes=update_notes,
    )
    reloaded = _require_plan(session, user_id=user_id, plan_id=plan.id)
    return _compute_plan_payload(reloaded, include_details=True)


def delete_plan(session: Session, *, user_id: str, plan_id: str) -> None:
    """Hapus rencana bulanan milik pengguna."""
    plan = _require_plan(session, user_id=user_id, plan_id=plan_id)
    monthly_plan_repository.delete_plan(session, plan)


def copy_items_from_month(
    session: Session,
    *,
    user_id: str,
    plan_id: str,
    source_year: int,
    source_month: int,
) -> tuple[int, dict[str, Any]]:
    """Salin semua pos rencana dari bulan lain ke rencana target."""
    target = _require_plan(session, user_id=user_id, plan_id=plan_id)
    if target.year == source_year and target.month == source_month:
        raise MonthlyPlanError("Tidak bisa menyalin rencana dari bulan yang sama.")

    source = monthly_plan_repository.get_plan_by_month(
        session, user_id=user_id, year=source_year, month=source_month
    )
    if source is None:
        label = month_label(source_year, source_month)
        raise _not_found(f"Rencana sumber untuk {label} tidak ada.")

    copied = 0
    for src_item in source.items:
        monthly_plan_repository.create_item(
            session,
            plan_id=target.id,
            user_id=user_id,
            account_id=src_item.account_id,
            category_id=src_item.category_id,
            entry_type=src_item.type,
            name=src_item.name,
            planned_amount_minor=src_item.planned_amount_minor,
            notes=src_item.notes,
            sort_order=src_item.sort_order,
        )
        copied += 1

    reloaded = _require_plan(session, user_id=user_id, plan_id=target.id)
    return copied, _compute_plan_payload(reloaded, include_details=True)


# ---------------------------------------------------------------------------
# Operasi pos rencana
# ---------------------------------------------------------------------------


def add_item(
    session: Session,
    *,
    user_id: str,
    plan_id: str,
    account_id: str,
    category_id: str | None,
    entry_type: str,
    name: str,
    planned_amount_minor: int,
    notes: str | None = None,
    sort_order: int = 0,
) -> dict[str, Any]:
    """Tambahkan pos rencana baru."""
    plan = _require_plan(session, user_id=user_id, plan_id=plan_id)
    _require_account(session, user_id=user_id, account_id=account_id)
    clean_category_id = _clean_optional_text(category_id)
    if clean_category_id is not None:
        _require_category(session, user_id=user_id, category_id=clean_category_id)

    clean_name = name.strip()
    if not clean_name:
        raise MonthlyPlanError("Nama pos rencana tidak boleh kosong.")
    _validate_amount(planned_amount_minor, "Nominal rencana")

    monthly_plan_repository.create_item(
        session,
        plan_id=plan.id,
        user_id=user_id,
        account_id=account_id,
        category_id=clean_category_id,
        entry_type=entry_type,
        name=clean_name,
        planned_amount_minor=planned_amount_minor,
        notes=_clean_optional_text(notes),
        sort_order=sort_order,
    )
    reloaded = _require_plan(session, user_id=user_id, plan_id=plan.id)
    return _compute_plan_payload(reloaded, include_details=True)


def update_item(
    session: Session,
    *,
    user_id: str,
    plan_id: str,
    item_id: str,
    account_id: str | None = None,
    category_id: str | None = None,
    update_category: bool = False,
    entry_type: str | None = None,
    name: str | None = None,
    planned_amount_minor: int | None = None,
    notes: str | None = None,
    update_notes: bool = False,
    sort_order: int | None = None,
) -> dict[str, Any]:
    """Ubah pos rencana yang sudah ada."""
    _require_plan(session, user_id=user_id, plan_id=plan_id)
    item = monthly_plan_repository.get_item(
        session, user_id=user_id, plan_id=plan_id, item_id=item_id
    )
    if item is None:
        raise _not_found("Pos rencana tidak ditemukan.")

    if account_id is not None:
        _require_account(session, user_id=user_id, account_id=account_id)

    clean_category_id: str | None = None
    if update_category:
        clean_category_id = _clean_optional_text(category_id)
        if clean_category_id is not None:
            _require_category(session, user_id=user_id, category_id=clean_category_id)

    if entry_type is not None and entry_type != item.type:
        linked_count = monthly_plan_repository.count_realizations_for_item(session, item_id=item.id)
        if linked_count > 0:
            raise _conflict(
                "Jenis pos rencana tidak bisa diubah karena sudah memiliki catatan realisasi."
            )

    clean_name: str | None = None
    if name is not None:
        clean_name = name.strip()
        if not clean_name:
            raise MonthlyPlanError("Nama pos rencana tidak boleh kosong.")

    if planned_amount_minor is not None:
        _validate_amount(planned_amount_minor, "Nominal rencana")

    monthly_plan_repository.update_item(
        session,
        item,
        account_id=account_id,
        category_id=clean_category_id,
        update_category=update_category,
        entry_type=entry_type,
        name=clean_name,
        planned_amount_minor=planned_amount_minor,
        notes=_clean_optional_text(notes),
        update_notes=update_notes,
        sort_order=sort_order,
    )
    reloaded = _require_plan(session, user_id=user_id, plan_id=plan_id)
    return _compute_plan_payload(reloaded, include_details=True)


def delete_item(session: Session, *, user_id: str, plan_id: str, item_id: str) -> dict[str, Any]:
    """Hapus pos rencana. Realisasi terkait tetap tersimpan sebagai di luar rencana."""
    _require_plan(session, user_id=user_id, plan_id=plan_id)
    item = monthly_plan_repository.get_item(
        session, user_id=user_id, plan_id=plan_id, item_id=item_id
    )
    if item is None:
        raise _not_found("Pos rencana tidak ditemukan.")

    monthly_plan_repository.delete_item(session, item)
    reloaded = _require_plan(session, user_id=user_id, plan_id=plan_id)
    return _compute_plan_payload(reloaded, include_details=True)


# ---------------------------------------------------------------------------
# Operasi realisasi uang masuk / keluar
# ---------------------------------------------------------------------------


def _default_occurred_on(plan: MonthlyPlan, today: date) -> date:
    if today.year == plan.year and today.month == plan.month:
        return today
    return date(plan.year, plan.month, 1)


def _resolve_plan_item(
    session: Session, *, user_id: str, plan_id: str, plan_item_id: str
) -> MonthlyPlanItem:
    item = monthly_plan_repository.get_item(
        session, user_id=user_id, plan_id=plan_id, item_id=plan_item_id
    )
    if item is None:
        raise _not_found("Pos rencana yang dipilih tidak ditemukan di bulan ini.")
    return item


def add_realization(
    session: Session,
    *,
    user_id: str,
    plan_id: str,
    today: date,
    amount_minor: int,
    plan_item_id: str | None = None,
    account_id: str | None = None,
    entry_type: str | None = None,
    occurred_on: date | None = None,
    description: str | None = None,
) -> dict[str, Any]:
    """Catat realisasi uang masuk atau keluar di dalam rencana bulanan."""
    plan = _require_plan(session, user_id=user_id, plan_id=plan_id)
    _validate_amount(amount_minor, "Nominal realisasi")

    clean_item_id = _clean_optional_text(plan_item_id)
    linked_item: MonthlyPlanItem | None = None
    if clean_item_id is not None:
        linked_item = _resolve_plan_item(
            session, user_id=user_id, plan_id=plan.id, plan_item_id=clean_item_id
        )

    resolved_type = entry_type or (linked_item.type if linked_item is not None else None)
    if resolved_type is None:
        raise MonthlyPlanError(
            "Jenis realisasi (pemasukan/pengeluaran) wajib diisi jika tidak memilih pos rencana."
        )
    if linked_item is not None and resolved_type != linked_item.type:
        raise MonthlyPlanError(
            f"Jenis realisasi harus sama dengan pos rencana '{linked_item.name}' "
            f"({type_label(linked_item.type)})."
        )

    resolved_account_id = _clean_optional_text(account_id) or (
        linked_item.account_id if linked_item is not None else None
    )
    if resolved_account_id is None:
        raise MonthlyPlanError(
            "Kantong/akun wajib dipilih jika realisasi tidak terhubung ke pos rencana."
        )
    _require_account(session, user_id=user_id, account_id=resolved_account_id)

    resolved_date = occurred_on or _default_occurred_on(plan, today)

    monthly_plan_repository.create_realization(
        session,
        plan_id=plan.id,
        plan_item_id=linked_item.id if linked_item is not None else None,
        user_id=user_id,
        account_id=resolved_account_id,
        entry_type=resolved_type,
        amount_minor=amount_minor,
        occurred_on=resolved_date,
        description=_clean_optional_text(description),
    )
    reloaded = _require_plan(session, user_id=user_id, plan_id=plan.id)
    return _compute_plan_payload(reloaded, include_details=True)


def update_realization(
    session: Session,
    *,
    user_id: str,
    plan_id: str,
    realization_id: str,
    plan_item_id: str | None = None,
    update_plan_item: bool = False,
    account_id: str | None = None,
    entry_type: str | None = None,
    amount_minor: int | None = None,
    occurred_on: date | None = None,
    description: str | None = None,
    update_description: bool = False,
) -> dict[str, Any]:
    """Ubah satu catatan realisasi."""
    _require_plan(session, user_id=user_id, plan_id=plan_id)
    realization = monthly_plan_repository.get_realization(
        session, user_id=user_id, plan_id=plan_id, realization_id=realization_id
    )
    if realization is None:
        raise _not_found("Catatan realisasi tidak ditemukan.")

    target_item_id = realization.plan_item_id
    linked_item: MonthlyPlanItem | None = None
    if update_plan_item:
        target_item_id = _clean_optional_text(plan_item_id)
    if target_item_id is not None:
        linked_item = _resolve_plan_item(
            session, user_id=user_id, plan_id=plan_id, plan_item_id=target_item_id
        )

    final_type = entry_type if entry_type is not None else realization.type
    if linked_item is not None and final_type != linked_item.type:
        raise MonthlyPlanError(
            f"Jenis realisasi harus sama dengan pos rencana '{linked_item.name}' "
            f"({type_label(linked_item.type)})."
        )

    if account_id is not None:
        _require_account(session, user_id=user_id, account_id=account_id)

    if amount_minor is not None:
        _validate_amount(amount_minor, "Nominal realisasi")

    monthly_plan_repository.update_realization(
        session,
        realization,
        plan_item_id=target_item_id,
        update_plan_item=update_plan_item,
        account_id=account_id,
        entry_type=entry_type,
        amount_minor=amount_minor,
        occurred_on=occurred_on,
        description=_clean_optional_text(description),
        update_description=update_description,
    )
    reloaded = _require_plan(session, user_id=user_id, plan_id=plan_id)
    return _compute_plan_payload(reloaded, include_details=True)


def delete_realization(
    session: Session, *, user_id: str, plan_id: str, realization_id: str
) -> dict[str, Any]:
    """Hapus satu catatan realisasi."""
    _require_plan(session, user_id=user_id, plan_id=plan_id)
    realization = monthly_plan_repository.get_realization(
        session, user_id=user_id, plan_id=plan_id, realization_id=realization_id
    )
    if realization is None:
        raise _not_found("Catatan realisasi tidak ditemukan.")

    monthly_plan_repository.delete_realization(session, realization)
    reloaded = _require_plan(session, user_id=user_id, plan_id=plan_id)
    return _compute_plan_payload(reloaded, include_details=True)

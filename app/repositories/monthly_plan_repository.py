"""Akses database untuk tabel perencanaan bulanan dan realisasinya.

Aturan proyek: hanya lapisan ini yang boleh menyentuh database. Semua pencarian
wajib memfilter ``user_id`` sebagai pemeriksaan kepemilikan.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models import MonthlyPlan, MonthlyPlanItem, MonthlyPlanRealization


def list_plans(
    session: Session,
    *,
    user_id: str,
    limit: int = 100,
    offset: int = 0,
) -> list[MonthlyPlan]:
    """Daftar rencana bulanan milik pengguna, diurutkan dari bulan terbaru."""
    stmt = (
        select(MonthlyPlan)
        .where(MonthlyPlan.user_id == user_id)
        .options(
            selectinload(MonthlyPlan.items).selectinload(MonthlyPlanItem.account),
            selectinload(MonthlyPlan.items).selectinload(MonthlyPlanItem.category),
            selectinload(MonthlyPlan.realizations).selectinload(MonthlyPlanRealization.account),
            selectinload(MonthlyPlan.realizations).selectinload(MonthlyPlanRealization.plan_item),
        )
        .order_by(MonthlyPlan.year.desc(), MonthlyPlan.month.desc())
        .limit(limit)
        .offset(offset)
        .execution_options(populate_existing=True)
    )
    return list(session.scalars(stmt))


def count_plans(session: Session, *, user_id: str) -> int:
    """Jumlah rencana bulanan milik pengguna."""
    stmt = select(func.count()).select_from(MonthlyPlan).where(MonthlyPlan.user_id == user_id)
    return session.scalar(stmt) or 0


def _detail_options() -> tuple[object, ...]:
    return (
        selectinload(MonthlyPlan.items).selectinload(MonthlyPlanItem.account),
        selectinload(MonthlyPlan.items).selectinload(MonthlyPlanItem.category),
        selectinload(MonthlyPlan.realizations).selectinload(MonthlyPlanRealization.account),
        selectinload(MonthlyPlan.realizations).selectinload(MonthlyPlanRealization.plan_item),
    )


def get_plan(session: Session, *, user_id: str, plan_id: str) -> MonthlyPlan | None:
    """Ambil satu rencana bulanan milik pengguna beserta relasinya."""
    stmt = (
        select(MonthlyPlan)
        .where(MonthlyPlan.id == plan_id, MonthlyPlan.user_id == user_id)
        .options(*_detail_options())  # type: ignore[arg-type]
        .execution_options(populate_existing=True)
    )
    return session.scalars(stmt).first()


def get_plan_by_month(
    session: Session, *, user_id: str, year: int, month: int
) -> MonthlyPlan | None:
    """Ambil rencana bulanan berdasarkan tahun & bulan milik pengguna."""
    stmt = (
        select(MonthlyPlan)
        .where(
            MonthlyPlan.user_id == user_id,
            MonthlyPlan.year == year,
            MonthlyPlan.month == month,
        )
        .options(*_detail_options())  # type: ignore[arg-type]
        .execution_options(populate_existing=True)
    )
    return session.scalars(stmt).first()


def create_plan(
    session: Session,
    *,
    user_id: str,
    year: int,
    month: int,
    currency: str,
    title: str | None = None,
    notes: str | None = None,
) -> MonthlyPlan:
    """Buat rencana bulanan baru."""
    plan = MonthlyPlan(
        user_id=user_id,
        year=year,
        month=month,
        currency=currency.upper(),
        title=title,
        notes=notes,
    )
    session.add(plan)
    session.flush()
    return plan


def update_plan(
    session: Session,
    plan: MonthlyPlan,
    *,
    title: str | None = None,
    update_title: bool = False,
    notes: str | None = None,
    update_notes: bool = False,
) -> MonthlyPlan:
    """Ubah judul atau catatan rencana bulanan."""
    if update_title:
        plan.title = title
    if update_notes:
        plan.notes = notes
    session.flush()
    return plan


def delete_plan(session: Session, plan: MonthlyPlan) -> None:
    """Hapus rencana bulanan (beserta pos dan realisasinya lewat cascade)."""
    session.delete(plan)
    session.flush()


def get_item(
    session: Session, *, user_id: str, plan_id: str, item_id: str
) -> MonthlyPlanItem | None:
    """Ambil satu pos rencana milik pengguna di dalam rencana tertentu."""
    stmt = select(MonthlyPlanItem).where(
        MonthlyPlanItem.id == item_id,
        MonthlyPlanItem.plan_id == plan_id,
        MonthlyPlanItem.user_id == user_id,
    )
    return session.scalars(stmt).first()


def create_item(
    session: Session,
    *,
    plan_id: str,
    user_id: str,
    account_id: str,
    category_id: str | None,
    entry_type: str,
    name: str,
    planned_amount_minor: int,
    notes: str | None = None,
    sort_order: int = 0,
) -> MonthlyPlanItem:
    """Tambah pos rencana ke dalam sebuah rencana bulanan."""
    item = MonthlyPlanItem(
        plan_id=plan_id,
        user_id=user_id,
        account_id=account_id,
        category_id=category_id,
        type=entry_type,
        name=name,
        planned_amount_minor=planned_amount_minor,
        notes=notes,
        sort_order=sort_order,
    )
    session.add(item)
    session.flush()
    return item


def update_item(
    session: Session,
    item: MonthlyPlanItem,
    *,
    account_id: str | None = None,
    category_id: str | None = None,
    update_category: bool = False,
    entry_type: str | None = None,
    name: str | None = None,
    planned_amount_minor: int | None = None,
    notes: str | None = None,
    update_notes: bool = False,
    sort_order: int | None = None,
) -> MonthlyPlanItem:
    """Ubah pos rencana."""
    if account_id is not None:
        item.account_id = account_id
    if update_category:
        item.category_id = category_id
    if entry_type is not None:
        item.type = entry_type
    if name is not None:
        item.name = name
    if planned_amount_minor is not None:
        item.planned_amount_minor = planned_amount_minor
    if update_notes:
        item.notes = notes
    if sort_order is not None:
        item.sort_order = sort_order
    session.flush()
    return item


def delete_item(session: Session, item: MonthlyPlanItem) -> None:
    """Hapus pos rencana. Realisasi terkait tetap ada dengan plan_item_id=NULL."""
    session.delete(item)
    session.flush()


def get_realization(
    session: Session, *, user_id: str, plan_id: str, realization_id: str
) -> MonthlyPlanRealization | None:
    """Ambil satu catatan realisasi milik pengguna di dalam rencana tertentu."""
    stmt = select(MonthlyPlanRealization).where(
        MonthlyPlanRealization.id == realization_id,
        MonthlyPlanRealization.plan_id == plan_id,
        MonthlyPlanRealization.user_id == user_id,
    )
    return session.scalars(stmt).first()


def create_realization(
    session: Session,
    *,
    plan_id: str,
    plan_item_id: str | None,
    user_id: str,
    account_id: str,
    entry_type: str,
    amount_minor: int,
    occurred_on: date,
    description: str | None = None,
) -> MonthlyPlanRealization:
    """Catat realisasi uang masuk/keluar baru."""
    realization = MonthlyPlanRealization(
        plan_id=plan_id,
        plan_item_id=plan_item_id,
        user_id=user_id,
        account_id=account_id,
        type=entry_type,
        amount_minor=amount_minor,
        occurred_on=occurred_on,
        description=description,
    )
    session.add(realization)
    session.flush()
    return realization


def update_realization(
    session: Session,
    realization: MonthlyPlanRealization,
    *,
    plan_item_id: str | None = None,
    update_plan_item: bool = False,
    account_id: str | None = None,
    entry_type: str | None = None,
    amount_minor: int | None = None,
    occurred_on: date | None = None,
    description: str | None = None,
    update_description: bool = False,
) -> MonthlyPlanRealization:
    """Ubah catatan realisasi."""
    if update_plan_item:
        realization.plan_item_id = plan_item_id
    if account_id is not None:
        realization.account_id = account_id
    if entry_type is not None:
        realization.type = entry_type
    if amount_minor is not None:
        realization.amount_minor = amount_minor
    if occurred_on is not None:
        realization.occurred_on = occurred_on
    if update_description:
        realization.description = description
    session.flush()
    return realization


def delete_realization(session: Session, realization: MonthlyPlanRealization) -> None:
    """Hapus satu catatan realisasi."""
    session.delete(realization)
    session.flush()


def count_realizations_for_item(session: Session, *, item_id: str) -> int:
    """Hitung jumlah realisasi yang terkait ke pos rencana."""
    stmt = (
        select(func.count())
        .select_from(MonthlyPlanRealization)
        .where(MonthlyPlanRealization.plan_item_id == item_id)
    )
    return session.scalar(stmt) or 0

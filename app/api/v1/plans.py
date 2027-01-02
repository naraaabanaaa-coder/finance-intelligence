"""Endpoint perencanaan bulanan dan realisasi uang masuk/keluar."""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, HTTPException, Query, Response, status

from app.ai.base import AIClient
from app.api.deps import AIClientDep, CurrentUser, SessionDep
from app.core.config import Settings, get_settings
from app.schemas.monthly_plan import (
    CopyItemsResponse,
    MonthlyPlanBatchItemsCreate,
    MonthlyPlanCopyRequest,
    MonthlyPlanCreate,
    MonthlyPlanDetailResponse,
    MonthlyPlanItemCreate,
    MonthlyPlanItemUpdate,
    MonthlyPlanListResponse,
    MonthlyPlanRealizationCreate,
    MonthlyPlanRealizationUpdate,
    MonthlyPlanUpdate,
    PlanParseAIRequest,
    PlanParseAIResponse,
)
from app.services import extraction_service, monthly_plan_service
from app.services.extraction_service import ExtractionError
from app.services.monthly_plan_service import MonthlyPlanError

router = APIRouter(prefix="/plans", tags=["rencana"])


def _raise_http(exc: MonthlyPlanError) -> None:
    raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


def _tanggal_pengguna(timezone: str) -> date:
    try:
        zona = ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError, KeyError):
        zona = ZoneInfo("Asia/Jakarta")
    return datetime.now(zona).date()


@router.get("", response_model=MonthlyPlanListResponse, summary="Daftar rencana bulanan")
def list_plans(
    current_user: CurrentUser,
    session: SessionDep,
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> MonthlyPlanListResponse:
    items, total = monthly_plan_service.list_plans(
        session, user_id=current_user.id, limit=limit, offset=offset
    )
    return MonthlyPlanListResponse.model_validate({"items": items, "total": total})


@router.post(
    "",
    response_model=MonthlyPlanDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Buat rencana bulanan baru",
)
def create_plan(
    payload: MonthlyPlanCreate,
    current_user: CurrentUser,
    session: SessionDep,
) -> MonthlyPlanDetailResponse:
    try:
        data = monthly_plan_service.create_plan(
            session,
            user_id=current_user.id,
            currency=current_user.currency,
            year=payload.year,
            month=payload.month,
            title=payload.title,
            notes=payload.notes,
        )
        session.commit()
    except MonthlyPlanError as exc:
        session.rollback()
        _raise_http(exc)
    return MonthlyPlanDetailResponse.model_validate(data)


@router.get(
    "/by-month/{year}/{month}",
    response_model=MonthlyPlanDetailResponse,
    summary="Ambil rencana berdasarkan tahun dan bulan",
)
def read_plan_by_month(
    year: int,
    month: int,
    current_user: CurrentUser,
    session: SessionDep,
) -> MonthlyPlanDetailResponse:
    try:
        data = monthly_plan_service.get_plan_detail_by_month(
            session, user_id=current_user.id, year=year, month=month
        )
    except MonthlyPlanError as exc:
        _raise_http(exc)
    return MonthlyPlanDetailResponse.model_validate(data)


@router.get(
    "/{plan_id}",
    response_model=MonthlyPlanDetailResponse,
    summary="Detail satu rencana bulanan beserta realisasinya",
)
def read_plan(
    plan_id: str,
    current_user: CurrentUser,
    session: SessionDep,
) -> MonthlyPlanDetailResponse:
    try:
        data = monthly_plan_service.get_plan_detail(
            session, user_id=current_user.id, plan_id=plan_id
        )
    except MonthlyPlanError as exc:
        _raise_http(exc)
    return MonthlyPlanDetailResponse.model_validate(data)


@router.patch(
    "/{plan_id}",
    response_model=MonthlyPlanDetailResponse,
    summary="Ubah judul atau catatan rencana bulanan",
)
def update_plan(
    plan_id: str,
    payload: MonthlyPlanUpdate,
    current_user: CurrentUser,
    session: SessionDep,
) -> MonthlyPlanDetailResponse:
    try:
        data = monthly_plan_service.update_plan(
            session,
            user_id=current_user.id,
            plan_id=plan_id,
            title=payload.title,
            update_title="title" in payload.model_fields_set,
            notes=payload.notes,
            update_notes="notes" in payload.model_fields_set,
        )
        session.commit()
    except MonthlyPlanError as exc:
        session.rollback()
        _raise_http(exc)
    return MonthlyPlanDetailResponse.model_validate(data)


@router.delete(
    "/{plan_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Hapus rencana bulanan",
)
def delete_plan(
    plan_id: str,
    current_user: CurrentUser,
    session: SessionDep,
) -> Response:
    try:
        monthly_plan_service.delete_plan(session, user_id=current_user.id, plan_id=plan_id)
        session.commit()
    except MonthlyPlanError as exc:
        session.rollback()
        _raise_http(exc)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{plan_id}/copy-from",
    response_model=CopyItemsResponse,
    summary="Salin pos rencana dari bulan lain",
)
def copy_from_month(
    plan_id: str,
    payload: MonthlyPlanCopyRequest,
    current_user: CurrentUser,
    session: SessionDep,
) -> CopyItemsResponse:
    try:
        copied_count, data = monthly_plan_service.copy_items_from_month(
            session,
            user_id=current_user.id,
            plan_id=plan_id,
            source_year=payload.source_year,
            source_month=payload.source_month,
        )
        session.commit()
    except MonthlyPlanError as exc:
        session.rollback()
        _raise_http(exc)
    return CopyItemsResponse.model_validate({"copied_count": copied_count, "plan": data})


def _ai_tersedia(ai_client: AIClient | None, settings: Settings) -> bool:
    if ai_client is not None and ai_client.is_enabled():
        return True
    return bool(settings.gemini_api_key.strip())


@router.post(
    "/{plan_id}/items/parse-ai",
    response_model=PlanParseAIResponse,
    summary="Ubah teks bebas menjadi kandidat pos budget memakai AI (belum disimpan)",
)
def parse_budget_ai(
    plan_id: str,
    payload: PlanParseAIRequest,
    current_user: CurrentUser,
    session: SessionDep,
    ai_client: AIClientDep = None,
) -> PlanParseAIResponse:
    settings = get_settings()
    teks = payload.text.strip()
    if not teks:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Teks budget tidak boleh kosong.",
        )
    if len(teks) > settings.llm_max_text_length * 2:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Teks terlalu panjang. Maksimal {settings.llm_max_text_length * 2} karakter.",
        )

    hari_ini = _tanggal_pengguna(current_user.timezone)
    try:
        extraction_service.periksa_batas_harian(
            session,
            user_id=current_user.id,
            timezone=current_user.timezone,
            today=hari_ini,
        )
    except ExtractionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    if not _ai_tersedia(ai_client, settings):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Fitur AI belum diaktifkan. Mohon isi kunci API di Pengaturan AI "
                "pada aplikasi, sementara pos budget tetap bisa ditambah secara manual."
            ),
        )

    extraction_service.catat_permintaan_ai(session, user_id=current_user.id)
    session.commit()

    try:
        data = monthly_plan_service.parse_budget_text(
            session,
            user_id=current_user.id,
            plan_id=plan_id,
            text=teks,
            timezone=current_user.timezone,
            today=hari_ini,
            client=ai_client,
        )
    except MonthlyPlanError as exc:
        session.rollback()
        _raise_http(exc)

    return PlanParseAIResponse.model_validate(data)


@router.post(
    "/{plan_id}/items/batch",
    response_model=MonthlyPlanDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Simpan banyak pos budget sekaligus setelah konfirmasi pengguna",
)
def add_items_batch(
    plan_id: str,
    payload: MonthlyPlanBatchItemsCreate,
    current_user: CurrentUser,
    session: SessionDep,
) -> MonthlyPlanDetailResponse:
    try:
        data = monthly_plan_service.add_items_batch(
            session,
            user_id=current_user.id,
            plan_id=plan_id,
            items=[
                {
                    "account_id": item.account_id,
                    "category_id": item.category_id,
                    "type": item.type.value,
                    "name": item.name,
                    "planned_amount_minor": item.planned_amount_minor,
                    "notes": item.notes,
                    "sort_order": item.sort_order,
                }
                for item in payload.items
            ],
        )
        session.commit()
    except MonthlyPlanError as exc:
        session.rollback()
        _raise_http(exc)
    return MonthlyPlanDetailResponse.model_validate(data)


@router.post(
    "/{plan_id}/items",
    response_model=MonthlyPlanDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Tambah pos rencana pemasukan/pengeluaran",
)
def add_item(
    plan_id: str,
    payload: MonthlyPlanItemCreate,
    current_user: CurrentUser,
    session: SessionDep,
) -> MonthlyPlanDetailResponse:
    try:
        data = monthly_plan_service.add_item(
            session,
            user_id=current_user.id,
            plan_id=plan_id,
            account_id=payload.account_id,
            category_id=payload.category_id,
            entry_type=payload.type.value,
            name=payload.name,
            planned_amount_minor=payload.planned_amount_minor,
            notes=payload.notes,
            sort_order=payload.sort_order,
        )
        session.commit()
    except MonthlyPlanError as exc:
        session.rollback()
        _raise_http(exc)
    return MonthlyPlanDetailResponse.model_validate(data)


@router.patch(
    "/{plan_id}/items/{item_id}",
    response_model=MonthlyPlanDetailResponse,
    summary="Ubah pos rencana",
)
def update_item(
    plan_id: str,
    item_id: str,
    payload: MonthlyPlanItemUpdate,
    current_user: CurrentUser,
    session: SessionDep,
) -> MonthlyPlanDetailResponse:
    try:
        data = monthly_plan_service.update_item(
            session,
            user_id=current_user.id,
            plan_id=plan_id,
            item_id=item_id,
            account_id=payload.account_id,
            category_id=payload.category_id,
            update_category="category_id" in payload.model_fields_set,
            entry_type=payload.type.value if payload.type is not None else None,
            name=payload.name,
            planned_amount_minor=payload.planned_amount_minor,
            notes=payload.notes,
            update_notes="notes" in payload.model_fields_set,
            sort_order=payload.sort_order,
        )
        session.commit()
    except MonthlyPlanError as exc:
        session.rollback()
        _raise_http(exc)
    return MonthlyPlanDetailResponse.model_validate(data)


@router.delete(
    "/{plan_id}/items/{item_id}",
    response_model=MonthlyPlanDetailResponse,
    summary="Hapus pos rencana",
)
def delete_item(
    plan_id: str,
    item_id: str,
    current_user: CurrentUser,
    session: SessionDep,
) -> MonthlyPlanDetailResponse:
    try:
        data = monthly_plan_service.delete_item(
            session, user_id=current_user.id, plan_id=plan_id, item_id=item_id
        )
        session.commit()
    except MonthlyPlanError as exc:
        session.rollback()
        _raise_http(exc)
    return MonthlyPlanDetailResponse.model_validate(data)


@router.post(
    "/{plan_id}/realizations",
    response_model=MonthlyPlanDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Catat realisasi uang masuk/keluar",
)
def add_realization(
    plan_id: str,
    payload: MonthlyPlanRealizationCreate,
    current_user: CurrentUser,
    session: SessionDep,
) -> MonthlyPlanDetailResponse:
    try:
        data = monthly_plan_service.add_realization(
            session,
            user_id=current_user.id,
            plan_id=plan_id,
            today=_tanggal_pengguna(current_user.timezone),
            amount_minor=payload.amount_minor,
            plan_item_id=payload.plan_item_id,
            account_id=payload.account_id,
            entry_type=payload.type.value if payload.type is not None else None,
            occurred_on=payload.occurred_on,
            description=payload.description,
        )
        session.commit()
    except MonthlyPlanError as exc:
        session.rollback()
        _raise_http(exc)
    return MonthlyPlanDetailResponse.model_validate(data)


@router.patch(
    "/{plan_id}/realizations/{realization_id}",
    response_model=MonthlyPlanDetailResponse,
    summary="Ubah catatan realisasi",
)
def update_realization(
    plan_id: str,
    realization_id: str,
    payload: MonthlyPlanRealizationUpdate,
    current_user: CurrentUser,
    session: SessionDep,
) -> MonthlyPlanDetailResponse:
    try:
        data = monthly_plan_service.update_realization(
            session,
            user_id=current_user.id,
            plan_id=plan_id,
            realization_id=realization_id,
            plan_item_id=payload.plan_item_id,
            update_plan_item="plan_item_id" in payload.model_fields_set,
            account_id=payload.account_id,
            entry_type=payload.type.value if payload.type is not None else None,
            amount_minor=payload.amount_minor,
            occurred_on=payload.occurred_on,
            description=payload.description,
            update_description="description" in payload.model_fields_set,
        )
        session.commit()
    except MonthlyPlanError as exc:
        session.rollback()
        _raise_http(exc)
    return MonthlyPlanDetailResponse.model_validate(data)


@router.delete(
    "/{plan_id}/realizations/{realization_id}",
    response_model=MonthlyPlanDetailResponse,
    summary="Hapus catatan realisasi",
)
def delete_realization(
    plan_id: str,
    realization_id: str,
    current_user: CurrentUser,
    session: SessionDep,
) -> MonthlyPlanDetailResponse:
    try:
        data = monthly_plan_service.delete_realization(
            session,
            user_id=current_user.id,
            plan_id=plan_id,
            realization_id=realization_id,
        )
        session.commit()
    except MonthlyPlanError as exc:
        session.rollback()
        _raise_http(exc)
    return MonthlyPlanDetailResponse.model_validate(data)

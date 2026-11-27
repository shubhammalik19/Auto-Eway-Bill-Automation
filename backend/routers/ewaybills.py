from datetime import date, datetime, time, timedelta
import math
import re
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from core.exceptions import AppException
from models.consolidated_eway_bill import ConsolidatedEwayBill
from models.eway_bill import EwayBill, EwaySyncLog
from models.vehicle_update import EwayVehicleUpdate
from routers.auth import get_current_session
from schemas.ewaybill import (
    BulkPdfRequest,
    BulkSearchRequest,
    BulkSearchResponse,
    EwayBillRecordOut,
    EwayBillsSummaryResponse,
    EwaySyncLogOut,
    PaginatedEwayBillsResponse,
)
from services.ewaybill.expiring_sync import (
    IST,
    compute_validity_status,
    expiring_sync_service,
    get_or_create_gst_account,
)
from services.ewaybill.fetch import fetch_service
from services.ewaybill.print import print_service
from services.ewaybill.session import AuthenticatedSession

router = APIRouter(prefix="/ewaybills", tags=["E-Way Bills"])

MAX_BULK_SEARCH_ITEMS = 100


def _parse_ewb_numbers(payload: BulkSearchRequest) -> List[str]:
    candidates: List[str] = []
    if payload.eway_bill_numbers:
        candidates.extend(payload.eway_bill_numbers)
    if payload.raw_input:
        candidates.extend(re.split(r"[\s,;]+", payload.raw_input))

    seen = set()
    cleaned: List[str] = []
    for raw in candidates:
        digits = re.sub(r"\D", "", raw or "")
        if not digits:
            continue
        if len(digits) < 10 or len(digits) > 14:
            raise AppException(
                message=f"Invalid E-Way Bill number '{raw}'. Expected 10-14 digits.",
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                code="INVALID_EWB_NUMBER",
            )
        if digits not in seen:
            seen.add(digits)
            cleaned.append(digits)

    if not cleaned:
        raise AppException(
            message="Please enter at least one E-Way Bill number.",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="EMPTY_EWB_LIST",
        )
    if len(cleaned) > MAX_BULK_SEARCH_ITEMS:
        raise AppException(
            message=f"Maximum {MAX_BULK_SEARCH_ITEMS} E-Way Bills can be searched at once.",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="BULK_LIMIT_EXCEEDED",
        )
    return cleaned


@router.post(
    "/bulk-search",
    response_model=BulkSearchResponse,
    summary="Bulk search E-Way Bills on EBPrint.aspx?cal=1",
)
async def bulk_search_ewaybills(
    payload: BulkSearchRequest,
    session: AuthenticatedSession = Depends(get_current_session),
) -> BulkSearchResponse:
    ewb_numbers = _parse_ewb_numbers(payload)
    results = await fetch_service.bulk_search(session=session, ewb_numbers=ewb_numbers)
    found_count = sum(1 for item in results if item.get("found"))
    return BulkSearchResponse(
        total=len(results),
        found_count=found_count,
        failed_count=len(results) - found_count,
        results=results,
    )


@router.get(
    "/{ewb_no}/pdf",
    summary="Download a single E-Way Bill PDF",
)
async def download_single_pdf(
    ewb_no: str,
    detailed: bool = Query(default=False),
    session: AuthenticatedSession = Depends(get_current_session),
) -> Response:
    digits = re.sub(r"\D", "", ewb_no or "")
    if len(digits) < 10 or len(digits) > 14:
        raise AppException(
            message=f"Invalid E-Way Bill number '{ewb_no}'.",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="INVALID_EWB_NUMBER",
        )
    pdf_bytes = await print_service.download_pdf(session=session, ewb_no=digits, detailed=detailed)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="ewb_{digits}.pdf"'},
    )


@router.post(
    "/bulk-pdf",
    summary="Download multiple E-Way Bill PDFs as a ZIP archive",
)
async def download_bulk_pdfs(
    payload: BulkPdfRequest,
    session: AuthenticatedSession = Depends(get_current_session),
) -> Response:
    ewb_numbers = _parse_ewb_numbers(BulkSearchRequest(eway_bill_numbers=payload.eway_bill_numbers))
    zip_bytes = await print_service.download_bulk_zip(
        session=session,
        ewb_numbers=ewb_numbers,
        detailed=payload.detailed,
    )
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="ewaybills_pdfs.zip"'},
    )


def _to_record_out(row: EwayBill) -> EwayBillRecordOut:
    return EwayBillRecordOut(
        id=row.id,
        gst_account_id=row.gst_account_id,
        ewb_number=row.ewb_number,
        ewb_date=row.ewb_date,
        generator_id=row.generator_id,
        supply_type=row.supply_type,
        doc_number=row.doc_number,
        doc_date=row.doc_date,
        from_gstin_info=row.from_gstin_info,
        to_gstin_info=row.to_gstin_info,
        from_pincode=row.from_pincode,
        to_pincode=row.to_pincode,
        status=row.status,
        valid_until=row.valid_until,
        validity_status=compute_validity_status(row.valid_until),
        source=row.source,
        first_synced_at=row.first_synced_at,
        last_synced_at=row.last_synced_at,
    )


@router.post(
    "/sync/expiring",
    response_model=EwaySyncLogOut,
    summary="Fetch, parse, and sync expiring E-Way Bills from ConsReport_New.aspx",
)
async def sync_expiring_ewaybills(
    session: AuthenticatedSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> EwaySyncLogOut:
    sync_log = await expiring_sync_service.sync_expiring(session=session, db=db)
    return EwaySyncLogOut.model_validate(sync_log, from_attributes=True)


@router.get(
    "/sync/history",
    response_model=List[EwaySyncLogOut],
    summary="List recent expiring E-Way Bill sync logs",
)
async def get_sync_history(
    limit: int = Query(default=20, ge=1, le=100),
    session: AuthenticatedSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> List[EwaySyncLogOut]:
    account = await get_or_create_gst_account(db, session.username, session.gstin)
    result = await db.execute(
        select(EwaySyncLog)
        .where(EwaySyncLog.gst_account_id == account.id)
        .order_by(desc(EwaySyncLog.sync_started_at), desc(EwaySyncLog.id))
        .limit(limit)
    )
    return [EwaySyncLogOut.model_validate(row, from_attributes=True) for row in result.scalars().all()]


@router.get(
    "/summary",
    response_model=EwayBillsSummaryResponse,
    summary="Get summary counts for synced E-Way Bills in Asia/Kolkata timezone",
)
async def get_ewaybills_summary(
    session: AuthenticatedSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> EwayBillsSummaryResponse:
    account = await get_or_create_gst_account(db, session.username, session.gstin)
    today_ist = datetime.now(IST).date()
    start_today = datetime.combine(today_ist, time.min, tzinfo=IST)
    start_tomorrow = start_today + timedelta(days=1)

    total_records = (
        await db.scalar(
            select(func.count()).select_from(EwayBill).where(EwayBill.gst_account_id == account.id)
        )
        or 0
    )
    expiring_today = (
        await db.scalar(
            select(func.count())
            .select_from(EwayBill)
            .where(
                EwayBill.gst_account_id == account.id,
                EwayBill.valid_until >= start_today,
                EwayBill.valid_until < start_tomorrow,
            )
        )
        or 0
    )
    past_validity = (
        await db.scalar(
            select(func.count())
            .select_from(EwayBill)
            .where(
                EwayBill.gst_account_id == account.id,
                EwayBill.valid_until < start_today,
            )
        )
        or 0
    )
    last_sync_at = await db.scalar(
        select(EwaySyncLog.sync_completed_at)
        .where(
            EwaySyncLog.gst_account_id == account.id,
            EwaySyncLog.status == "completed",
        )
        .order_by(desc(EwaySyncLog.sync_completed_at), desc(EwaySyncLog.id))
        .limit(1)
    )

    return EwayBillsSummaryResponse(
        total_records=total_records,
        expiring_today=expiring_today,
        past_validity=past_validity,
        last_successful_sync_at=last_sync_at,
    )


@router.get(
    "/autocomplete",
    summary="Return E-Way Bill numbers and Vehicle numbers for UI autocomplete",
)
async def get_autocomplete_options(
    session: AuthenticatedSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> dict:
    account = await get_or_create_gst_account(db, session.username, session.gstin)

    ewb_res = await db.execute(
        select(EwayBill.ewb_number, EwayBill.doc_number)
        .where(EwayBill.gst_account_id == account.id)
        .order_by(desc(EwayBill.last_synced_at))
        .limit(200)
    )
    eway_bills = [
        {"ewb_number": row[0], "doc_number": row[1] or ""}
        for row in ewb_res.all()
    ]

    veh_set = set()
    cewb_veh_res = await db.execute(
        select(ConsolidatedEwayBill.vehicle_number)
        .where(
            ConsolidatedEwayBill.gst_account_id == account.id,
            ConsolidatedEwayBill.vehicle_number.is_not(None),
        )
        .distinct()
        .limit(100)
    )
    for (v,) in cewb_veh_res.all():
        if v:
            veh_set.add(v.strip())

    upd_veh_res = await db.execute(
        select(EwayVehicleUpdate.new_vehicle)
        .where(EwayVehicleUpdate.gst_account_id == account.id)
        .distinct()
        .limit(100)
    )
    for (v,) in upd_veh_res.all():
        if v:
            veh_set.add(v.strip())

    place_set = set()
    cewb_place_res = await db.execute(
        select(ConsolidatedEwayBill.from_place)
        .where(
            ConsolidatedEwayBill.gst_account_id == account.id,
            ConsolidatedEwayBill.from_place.is_not(None),
        )
        .distinct()
        .limit(100)
    )
    for (p,) in cewb_place_res.all():
        if p:
            place_set.add(p.strip())

    upd_place_res = await db.execute(
        select(EwayVehicleUpdate.place_of_change)
        .where(EwayVehicleUpdate.gst_account_id == account.id)
        .distinct()
        .limit(100)
    )
    for (p,) in upd_place_res.all():
        if p:
            place_set.add(p.strip())

    return {
        "eway_bills": eway_bills,
        "vehicles": sorted(veh_set),
        "places": sorted(place_set),
    }


@router.get(
    "",
    response_model=PaginatedEwayBillsResponse,
    summary="List synced E-Way Bills with server-side pagination, search, filters, and sorting",
)
async def list_ewaybills(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    q: Optional[str] = Query(default=None, max_length=120),
    portal_status: Optional[str] = Query(default=None, alias="status"),
    validity_status: Optional[str] = Query(default=None),
    valid_date: Optional[date] = Query(default=None),
    sort_by: str = Query(default="valid_until"),
    sort_dir: str = Query(default="asc"),
    session: AuthenticatedSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> PaginatedEwayBillsResponse:
    account = await get_or_create_gst_account(db, session.username, session.gstin)
    filters = [EwayBill.gst_account_id == account.id]

    if q and q.strip():
        term = f"%{q.strip()}%"
        filters.append(
            or_(
                EwayBill.ewb_number.ilike(term),
                EwayBill.doc_number.ilike(term),
                EwayBill.from_gstin_info.ilike(term),
                EwayBill.to_gstin_info.ilike(term),
            )
        )

    if portal_status and portal_status.strip():
        filters.append(EwayBill.status == portal_status.strip())

    today_ist = datetime.now(IST).date()
    start_today = datetime.combine(today_ist, time.min, tzinfo=IST)
    start_tomorrow = start_today + timedelta(days=1)

    if validity_status == "expired":
        filters.append(EwayBill.valid_until < start_today)
    elif validity_status == "expiring_today":
        filters.extend([EwayBill.valid_until >= start_today, EwayBill.valid_until < start_tomorrow])
    elif validity_status == "valid":
        filters.append(EwayBill.valid_until >= start_tomorrow)

    if valid_date is not None:
        day_start = datetime.combine(valid_date, time.min, tzinfo=IST)
        day_end = day_start + timedelta(days=1)
        filters.extend([EwayBill.valid_until >= day_start, EwayBill.valid_until < day_end])

    sort_columns = {
        "ewb_number": EwayBill.ewb_number,
        "ewb_date": EwayBill.ewb_date,
        "doc_number": EwayBill.doc_number,
        "doc_date": EwayBill.doc_date,
        "status": EwayBill.status,
        "valid_until": EwayBill.valid_until,
        "last_synced_at": EwayBill.last_synced_at,
    }
    order_col = sort_columns.get(sort_by, EwayBill.valid_until)
    order_expr = desc(order_col) if sort_dir.lower() == "desc" else asc(order_col)

    total = await db.scalar(select(func.count()).select_from(EwayBill).where(*filters)) or 0
    total_pages = max(1, math.ceil(total / page_size))

    rows_result = await db.execute(
        select(EwayBill)
        .where(*filters)
        .order_by(order_expr, desc(EwayBill.id))
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = [_to_record_out(row) for row in rows_result.scalars().all()]

    return PaginatedEwayBillsResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get(
    "/{ewb_id}",
    response_model=EwayBillRecordOut,
    summary="Get a single synced E-Way Bill record by ID",
)
async def get_ewaybill_by_id(
    ewb_id: int,
    session: AuthenticatedSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> EwayBillRecordOut:
    account = await get_or_create_gst_account(db, session.username, session.gstin)
    result = await db.execute(
        select(EwayBill).where(EwayBill.id == ewb_id, EwayBill.gst_account_id == account.id)
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise AppException(
            message="E-Way Bill record not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            code="EWAYBILL_NOT_FOUND",
        )
    return _to_record_out(row)


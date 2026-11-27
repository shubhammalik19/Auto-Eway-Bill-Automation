import math
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from core.exceptions import AppException
from models.consolidated_eway_bill import (
    ConsolidatedEwayBill,
    ConsolidatedSyncBatch,
    ConsolidatedSyncJob,
)
from routers.auth import get_current_session
from schemas.consolidated import (
    ConsolidatedEwayBillOut,
    ConsolidatedSyncBatchOut,
    ConsolidatedSyncJobOut,
    ConsolidatedSyncRequest,
    PaginatedConsolidatedResponse,
)
from services.ewaybill.consolidated_sync import consolidated_sync_service
from services.ewaybill.expiring_sync import get_or_create_gst_account
from services.ewaybill.session import AuthenticatedSession

router = APIRouter(prefix="/consolidated-ewaybills", tags=["Consolidated E-Way Bills"])


async def _load_job_with_batches(db: AsyncSession, job: ConsolidatedSyncJob) -> ConsolidatedSyncJobOut:
    batches_res = await db.execute(
        select(ConsolidatedSyncBatch)
        .where(ConsolidatedSyncBatch.job_id == job.id)
        .order_by(ConsolidatedSyncBatch.batch_index)
    )
    batch_list = [
        ConsolidatedSyncBatchOut.model_validate(b, from_attributes=True)
        for b in batches_res.scalars().all()
    ]
    job_out = ConsolidatedSyncJobOut.model_validate(job, from_attributes=True)
    job_out.batches = batch_list
    return job_out


@router.post(
    "/sync",
    response_model=ConsolidatedSyncJobOut,
    summary="Fetch and sync Consolidated E-Way Bills in 5-day batches",
)
async def sync_consolidated_ewaybills(
    payload: ConsolidatedSyncRequest,
    session: AuthenticatedSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> ConsolidatedSyncJobOut:
    job = await consolidated_sync_service.start_sync(
        session=session,
        db=db,
        from_date=payload.from_date,
        to_date=payload.to_date,
    )
    return await _load_job_with_batches(db, job)


@router.post(
    "/sync/{job_id}/cancel",
    summary="Request cancellation of an active Consolidated E-Way Bill sync job",
)
async def cancel_consolidated_sync(
    job_id: int,
    session: AuthenticatedSession = Depends(get_current_session),
) -> dict:
    consolidated_sync_service.request_cancel(job_id)
    return {"cancelled": True, "job_id": job_id}


@router.post(
    "/sync/{job_id}/retry",
    response_model=ConsolidatedSyncJobOut,
    summary="Retry failed or incomplete batches for a Consolidated E-Way Bill sync job",
)
async def retry_consolidated_sync(
    job_id: int,
    session: AuthenticatedSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> ConsolidatedSyncJobOut:
    job = await consolidated_sync_service.retry_job(job_id=job_id, session=session, db=db)
    return await _load_job_with_batches(db, job)


@router.get(
    "/sync/jobs",
    response_model=List[ConsolidatedSyncJobOut],
    summary="List recent Consolidated E-Way Bill sync jobs",
)
async def list_consolidated_sync_jobs(
    limit: int = Query(default=10, ge=1, le=50),
    session: AuthenticatedSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> List[ConsolidatedSyncJobOut]:
    account = await get_or_create_gst_account(db, session.username, session.gstin)
    jobs_res = await db.execute(
        select(ConsolidatedSyncJob)
        .where(ConsolidatedSyncJob.gst_account_id == account.id)
        .order_by(desc(ConsolidatedSyncJob.id))
        .limit(limit)
    )
    output: List[ConsolidatedSyncJobOut] = []
    for job in jobs_res.scalars().all():
        output.append(await _load_job_with_batches(db, job))
    return output


@router.get(
    "/sync/jobs/{job_id}",
    response_model=ConsolidatedSyncJobOut,
    summary="Get a single Consolidated E-Way Bill sync job with batch statuses",
)
async def get_consolidated_sync_job(
    job_id: int,
    session: AuthenticatedSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> ConsolidatedSyncJobOut:
    account = await get_or_create_gst_account(db, session.username, session.gstin)
    job_res = await db.execute(
        select(ConsolidatedSyncJob).where(
            ConsolidatedSyncJob.id == job_id,
            ConsolidatedSyncJob.gst_account_id == account.id,
        )
    )
    job = job_res.scalar_one_or_none()
    if job is None:
        raise AppException(
            message="Sync job not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            code="JOB_NOT_FOUND",
        )
    return await _load_job_with_batches(db, job)


@router.get(
    "",
    response_model=PaginatedConsolidatedResponse,
    summary="List Consolidated E-Way Bills with pagination, search, filters, and sorting",
)
async def list_consolidated_ewaybills(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    q: Optional[str] = Query(default=None, max_length=120),
    vehicle_number: Optional[str] = Query(default=None, max_length=32),
    cewb_status: Optional[str] = Query(default=None, alias="status"),
    sort_by: str = Query(default="cewb_date"),
    sort_dir: str = Query(default="desc"),
    session: AuthenticatedSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> PaginatedConsolidatedResponse:
    account = await get_or_create_gst_account(db, session.username, session.gstin)
    filters = [ConsolidatedEwayBill.gst_account_id == account.id]

    if q and q.strip():
        term = f"%{q.strip()}%"
        filters.append(
            or_(
                ConsolidatedEwayBill.cewb_number.ilike(term),
                ConsolidatedEwayBill.from_place.ilike(term),
                ConsolidatedEwayBill.from_state.ilike(term),
                ConsolidatedEwayBill.vehicle_number.ilike(term),
            )
        )

    if vehicle_number and vehicle_number.strip():
        filters.append(ConsolidatedEwayBill.vehicle_number.ilike(f"%{vehicle_number.strip()}%"))

    if cewb_status and cewb_status.strip():
        filters.append(ConsolidatedEwayBill.status == cewb_status.strip())

    sort_columns = {
        "cewb_number": ConsolidatedEwayBill.cewb_number,
        "cewb_date": ConsolidatedEwayBill.cewb_date,
        "from_place": ConsolidatedEwayBill.from_place,
        "from_state": ConsolidatedEwayBill.from_state,
        "vehicle_number": ConsolidatedEwayBill.vehicle_number,
        "status": ConsolidatedEwayBill.status,
        "last_synced_at": ConsolidatedEwayBill.last_synced_at,
    }
    order_col = sort_columns.get(sort_by, ConsolidatedEwayBill.cewb_date)
    order_expr = desc(order_col) if sort_dir.lower() == "desc" else asc(order_col)

    total = await db.scalar(select(func.count()).select_from(ConsolidatedEwayBill).where(*filters)) or 0
    total_pages = max(1, math.ceil(total / page_size))

    rows_res = await db.execute(
        select(ConsolidatedEwayBill)
        .where(*filters)
        .order_by(order_expr, desc(ConsolidatedEwayBill.id))
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = [ConsolidatedEwayBillOut.model_validate(r, from_attributes=True) for r in rows_res.scalars().all()]

    return PaginatedConsolidatedResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


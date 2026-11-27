from typing import List

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from core.exceptions import AppException
from models.assigned_sync import AssignedSyncBatch, AssignedSyncJob
from routers.auth import get_current_session
from schemas.assigned import (
    AssignedSyncBatchOut,
    AssignedSyncJobOut,
    AssignedSyncRequest,
    StateGroupOption,
)
from services.ewaybill.assigned_sync import assigned_sync_service
from services.ewaybill.expiring_sync import get_or_create_gst_account
from services.ewaybill.session import AuthenticatedSession

router = APIRouter(prefix="/assigned-ewaybills", tags=["Assigned E-Way Bills"])


async def _load_job_with_batches(db: AsyncSession, job: AssignedSyncJob) -> AssignedSyncJobOut:
    batches_res = await db.execute(
        select(AssignedSyncBatch)
        .where(AssignedSyncBatch.sync_job_id == job.id)
        .order_by(AssignedSyncBatch.batch_index)
    )
    job_out = AssignedSyncJobOut.model_validate(job, from_attributes=True)
    job_out.batches = [
        AssignedSyncBatchOut.model_validate(b, from_attributes=True)
        for b in batches_res.scalars().all()
    ]
    return job_out


@router.get(
    "/states",
    response_model=List[StateGroupOption],
    summary="Fetch all valid state group options from ConsReport_assignTrn.aspx",
)
async def list_assigned_state_groups(
    session: AuthenticatedSession = Depends(get_current_session),
) -> List[StateGroupOption]:
    options = await assigned_sync_service.fetch_state_groups(session)
    return [StateGroupOption(**opt) for opt in options]


@router.post(
    "/sync",
    response_model=AssignedSyncJobOut,
    summary="Start All-States Assigned E-Way Bills bulk sync",
)
async def start_assigned_sync(
    payload: AssignedSyncRequest,
    session: AuthenticatedSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> AssignedSyncJobOut:
    job = await assigned_sync_service.start_sync(
        session=session,
        db=db,
        from_date=payload.from_date,
        to_date=payload.to_date,
        date_basis=payload.date_basis,
        state_groups=[sg.model_dump() for sg in payload.state_groups],
    )
    return await _load_job_with_batches(db, job)


@router.post(
    "/sync/{job_id}/cancel",
    summary="Cancel an active Assigned E-Way Bill sync job",
)
async def cancel_assigned_sync(
    job_id: int,
    session: AuthenticatedSession = Depends(get_current_session),
) -> dict:
    assigned_sync_service.request_cancel(job_id)
    return {"cancelled": True, "job_id": job_id}


@router.post(
    "/sync/{job_id}/resume",
    response_model=AssignedSyncJobOut,
    summary="Resume incomplete or retry failed batches for an Assigned E-Way Bill sync job",
)
async def resume_assigned_sync(
    job_id: int,
    session: AuthenticatedSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> AssignedSyncJobOut:
    job = await assigned_sync_service.resume_or_retry_job(job_id=job_id, session=session, db=db)
    return await _load_job_with_batches(db, job)


@router.get(
    "/sync/jobs",
    response_model=List[AssignedSyncJobOut],
    summary="List recent Assigned E-Way Bill sync jobs",
)
async def list_assigned_sync_jobs(
    limit: int = Query(default=10, ge=1, le=50),
    session: AuthenticatedSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> List[AssignedSyncJobOut]:
    account = await get_or_create_gst_account(db, session.username, session.gstin)
    jobs_res = await db.execute(
        select(AssignedSyncJob)
        .where(AssignedSyncJob.gst_account_id == account.id)
        .order_by(desc(AssignedSyncJob.id))
        .limit(limit)
    )
    output: List[AssignedSyncJobOut] = []
    for job in jobs_res.scalars().all():
        output.append(await _load_job_with_batches(db, job))
    return output


@router.get(
    "/sync/jobs/{job_id}",
    response_model=AssignedSyncJobOut,
    summary="Get a single Assigned E-Way Bill sync job with batch statuses",
)
async def get_assigned_sync_job(
    job_id: int,
    session: AuthenticatedSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> AssignedSyncJobOut:
    account = await get_or_create_gst_account(db, session.username, session.gstin)
    job_res = await db.execute(
        select(AssignedSyncJob).where(
            AssignedSyncJob.id == job_id,
            AssignedSyncJob.gst_account_id == account.id,
        )
    )
    job = job_res.scalar_one_or_none()
    if job is None:
        raise AppException(
            message="Assigned sync job not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            code="JOB_NOT_FOUND",
        )
    return await _load_job_with_batches(db, job)


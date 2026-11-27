from typing import List

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from core.exceptions import AppException
from models.extension import EwayBillExtension, EwayExtensionJob
from routers.auth import get_current_session
from schemas.extension import (
    EwayBillExtensionOut,
    EwayExtensionJobOut,
    ExtensionExecuteRequest,
    ExtensionPrepareRequest,
    ExtensionValidateRequest,
    ExtensionValidateResponse,
)
from services.ewaybill.expiring_sync import get_or_create_gst_account
from services.ewaybill.extend import extend_service, validate_extension_rows
from services.ewaybill.session import AuthenticatedSession

router = APIRouter(prefix="/ewaybills/extension", tags=["E-Way Bill Extension"])


async def _load_job(db: AsyncSession, job: EwayExtensionJob) -> EwayExtensionJobOut:
    res = await db.execute(
        select(EwayBillExtension)
        .where(EwayBillExtension.job_id == job.id)
        .order_by(EwayBillExtension.id)
    )
    out = EwayExtensionJobOut.model_validate(job, from_attributes=True)
    out.items = [EwayBillExtensionOut.model_validate(i, from_attributes=True) for i in res.scalars().all()]
    return out


@router.post(
    "/prepare",
    summary="Fetch Print details for selected EWBs and prepare extension grid rows",
)
async def prepare_extensions(
    payload: ExtensionPrepareRequest,
    session: AuthenticatedSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows = await extend_service.prepare_rows(session=session, db=db, ewb_numbers=payload.ewb_numbers)
    return {"rows": rows}


@router.post(
    "/validate",
    response_model=ExtensionValidateResponse,
    summary="Validate extension rows, detect duplicates, and group by vehicle",
)
async def validate_extensions(
    payload: ExtensionValidateRequest,
    session: AuthenticatedSession = Depends(get_current_session),
) -> ExtensionValidateResponse:
    _, summary = validate_extension_rows([r.model_dump() for r in payload.rows])
    return ExtensionValidateResponse(**summary)


@router.post(
    "/execute",
    response_model=EwayExtensionJobOut,
    summary="Execute confirmed Bulk E-Way Bill extensions sequentially",
)
async def execute_extensions(
    payload: ExtensionExecuteRequest,
    session: AuthenticatedSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> EwayExtensionJobOut:
    if not payload.confirmed:
        raise AppException(
            message="User confirmation is required before executing extensions.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="CONFIRMATION_REQUIRED",
        )

    all_valid, summary = validate_extension_rows([r.model_dump() for r in payload.rows])
    eligible_rows = [r for r in summary["rows"] if r["eligible"]]
    if not eligible_rows:
        raise AppException(
            message="No eligible rows to extend. Please resolve validation errors first.",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="NO_ELIGIBLE_ROWS",
        )
    if not all_valid and summary["ineligible_count"] == summary["total"]:
        raise AppException(
            message="All rows contain validation errors.",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="VALIDATION_FAILED",
        )

    job, _ = await extend_service.execute_extensions(
        session=session,
        db=db,
        validated_rows=eligible_rows,
    )
    return await _load_job(db, job)


@router.get(
    "/jobs",
    response_model=List[EwayExtensionJobOut],
    summary="List E-Way Bill extension jobs",
)
async def list_extension_jobs(
    limit: int = Query(default=20, ge=1, le=100),
    session: AuthenticatedSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> List[EwayExtensionJobOut]:
    account = await get_or_create_gst_account(db, session.username, session.gstin)
    res = await db.execute(
        select(EwayExtensionJob)
        .where(EwayExtensionJob.gst_account_id == account.id)
        .order_by(desc(EwayExtensionJob.id))
        .limit(limit)
    )
    return [await _load_job(db, j) for j in res.scalars().all()]


@router.get(
    "/jobs/{job_id}",
    response_model=EwayExtensionJobOut,
    summary="Get a single E-Way Bill extension job with all row results",
)
async def get_extension_job(
    job_id: int,
    session: AuthenticatedSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> EwayExtensionJobOut:
    account = await get_or_create_gst_account(db, session.username, session.gstin)
    job = await db.scalar(
        select(EwayExtensionJob).where(
            EwayExtensionJob.id == job_id,
            EwayExtensionJob.gst_account_id == account.id,
        )
    )
    if job is None:
        raise AppException(
            message="Extension job not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            code="JOB_NOT_FOUND",
        )
    return await _load_job(db, job)


@router.post(
    "/jobs/{job_id}/cancel",
    summary="Cancel an active E-Way Bill extension job",
)
async def cancel_extension_job(
    job_id: int,
    session: AuthenticatedSession = Depends(get_current_session),
) -> dict:
    extend_service.request_cancel(job_id)
    return {"cancelled": True, "job_id": job_id}


@router.get(
    "/history",
    response_model=List[EwayBillExtensionOut],
    summary="List E-Way Bill extension execution history",
)
async def list_extension_history(
    limit: int = Query(default=50, ge=1, le=200),
    session: AuthenticatedSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> List[EwayBillExtensionOut]:
    account = await get_or_create_gst_account(db, session.username, session.gstin)
    res = await db.execute(
        select(EwayBillExtension)
        .where(EwayBillExtension.gst_account_id == account.id)
        .order_by(desc(EwayBillExtension.id))
        .limit(limit)
    )
    return [EwayBillExtensionOut.model_validate(r, from_attributes=True) for r in res.scalars().all()]


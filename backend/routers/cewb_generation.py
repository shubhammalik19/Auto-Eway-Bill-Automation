from typing import List

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from core.exceptions import AppException
from models.consolidated_eway_bill import CewbGenerationGroup, CewbGenerationJob
from routers.auth import get_current_session
from schemas.assigned import StateGroupOption
from schemas.cewb_generation import (
    CewbGenerateRequest,
    CewbGenerationGroupOut,
    CewbGenerationJobOut,
    CewbPreviewGroupOut,
    CewbPreviewRequest,
    CewbPreviewResponse,
)
from services.ewaybill.cewb_generation import (
    cewb_generation_service,
    generate_cewb_template_bytes,
    group_and_validate_rows,
    parse_cewb_import_file,
)
from services.ewaybill.expiring_sync import get_or_create_gst_account
from services.ewaybill.session import AuthenticatedSession

router = APIRouter(prefix="/consolidated-ewaybills", tags=["Consolidated E-Way Bill Generation"])


async def _load_job(db: AsyncSession, job: CewbGenerationJob) -> CewbGenerationJobOut:
    res = await db.execute(
        select(CewbGenerationGroup)
        .where(CewbGenerationGroup.job_id == job.id)
        .order_by(CewbGenerationGroup.id)
    )
    out = CewbGenerationJobOut.model_validate(job, from_attributes=True)
    out.groups = [CewbGenerationGroupOut.model_validate(g, from_attributes=True) for g in res.scalars().all()]
    return out


@router.get(
    "/generation/states",
    response_model=List[StateGroupOption],
    summary="Fetch From State options from TripSheetGeneration.aspx",
)
async def list_generation_states(
    session: AuthenticatedSession = Depends(get_current_session),
) -> List[StateGroupOption]:
    options = await cewb_generation_service.fetch_states(session)
    return [StateGroupOption(**opt) for opt in options]


@router.get(
    "/generation/template",
    summary="Download CSV or XLSX template for Bulk Consolidated EWB Generation",
)
async def download_cewb_template(fmt: str = Query(default="csv", alias="format")) -> Response:
    fmt_clean = "xlsx" if fmt.lower() == "xlsx" else "csv"
    content = generate_cewb_template_bytes(fmt_clean)
    media = (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        if fmt_clean == "xlsx"
        else "text/csv; charset=utf-8"
    )
    return Response(
        content=content,
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="bulk_cewb_template.{fmt_clean}"'},
    )


@router.post(
    "/generation/import",
    summary="Parse uploaded CSV or XLSX file into Bulk CEWB grid rows",
)
async def import_cewb_file(file: UploadFile = File(...)) -> dict:
    raw = await file.read()
    rows = parse_cewb_import_file(file.filename or "upload.csv", raw)
    return {"rows": rows}


@router.post(
    "/preview",
    response_model=CewbPreviewResponse,
    summary="Validate groups and fetch individual EWB details from TripSheetGeneration.aspx",
)
async def preview_cewb_generation(
    payload: CewbPreviewRequest,
    session: AuthenticatedSession = Depends(get_current_session),
) -> CewbPreviewResponse:
    all_valid, groups, global_warnings = group_and_validate_rows([r.model_dump() for r in payload.rows])
    portal_previews = (
        await cewb_generation_service.preview_groups(session, groups)
        if payload.lookup_portal
        else []
    )
    preview_by_gid = {p["group_id"]: p for p in portal_previews}

    out_groups: List[CewbPreviewGroupOut] = []
    for grp in groups:
        p = preview_by_gid.get(grp["group_id"], {})
        ewb_details = p.get("ewb_details", [])
        is_valid = grp["valid"] and (not payload.lookup_portal or p.get("all_ewbs_valid", False))
        if not is_valid:
            all_valid = False
        out_groups.append(
            CewbPreviewGroupOut(
                group_id=grp["group_id"],
                transport_mode=grp["transport_mode"],
                from_state=grp["from_state"],
                from_place=grp["from_place"],
                vehicle_number=grp["vehicle_number"],
                ewb_numbers=grp["ewb_numbers"],
                valid=is_valid,
                errors=grp["errors"],
                warnings=grp["warnings"],
                vehicle_warning=p.get("vehicle_warning"),
                ewb_details=ewb_details,
            )
        )

    return CewbPreviewResponse(
        all_valid=all_valid,
        global_warnings=global_warnings,
        groups=out_groups,
    )


async def _handle_generate(
    payload: CewbGenerateRequest,
    mode: str,
    session: AuthenticatedSession,
    db: AsyncSession,
) -> CewbGenerationJobOut:
    if not payload.confirmed:
        raise AppException(
            message="User confirmation is required before generating Consolidated E-Way Bills.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="CONFIRMATION_REQUIRED",
        )

    all_valid, groups, _ = group_and_validate_rows([r.model_dump() for r in payload.rows])
    if not all_valid:
        raise AppException(
            message="One or more groups contain validation errors.",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="VALIDATION_FAILED",
            details={"groups": groups},
        )

    job, _ = await cewb_generation_service.execute_generation(
        session=session,
        db=db,
        groups=groups,
        mode=mode,
        confirm_vehicle_warning=payload.confirm_vehicle_warning,
    )
    return await _load_job(db, job)


@router.post(
    "/generate",
    response_model=CewbGenerationJobOut,
    summary="Generate a Single Consolidated E-Way Bill",
)
async def generate_single_cewb(
    payload: CewbGenerateRequest,
    session: AuthenticatedSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> CewbGenerationJobOut:
    return await _handle_generate(payload, "single", session, db)


@router.post(
    "/bulk-generate",
    response_model=CewbGenerationJobOut,
    summary="Bulk Generate Consolidated E-Way Bills grouped by Group ID",
)
async def generate_bulk_cewb(
    payload: CewbGenerateRequest,
    session: AuthenticatedSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> CewbGenerationJobOut:
    return await _handle_generate(payload, "bulk", session, db)


@router.get(
    "/generation-history",
    response_model=List[CewbGenerationJobOut],
    summary="List Consolidated E-Way Bill generation history",
)
async def list_cewb_generation_history(
    limit: int = Query(default=20, ge=1, le=100),
    session: AuthenticatedSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> List[CewbGenerationJobOut]:
    account = await get_or_create_gst_account(db, session.username, session.gstin)
    jobs_res = await db.execute(
        select(CewbGenerationJob)
        .where(CewbGenerationJob.gst_account_id == account.id)
        .order_by(desc(CewbGenerationJob.id))
        .limit(limit)
    )
    output: List[CewbGenerationJobOut] = []
    for job in jobs_res.scalars().all():
        output.append(await _load_job(db, job))
    return output


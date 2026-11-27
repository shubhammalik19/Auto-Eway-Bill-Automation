from typing import List, Optional

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from core.exceptions import AppException
from models.vehicle_update import EwayVehicleUpdate
from routers.auth import get_current_session
from schemas.vehicle_update import (
    BulkVehicleSubmitRequest,
    BulkVehicleSubmitResponse,
    VehiclePreviewRequest,
    VehiclePreviewResponse,
    VehicleUpdateResultOut,
)
from services.ewaybill.expiring_sync import get_or_create_gst_account
from services.ewaybill.session import AuthenticatedSession
from services.ewaybill.vehicle_update import (
    generate_template_bytes,
    parse_vehicle_import_file,
    validate_vehicle_rows,
    vehicle_update_service,
)

router = APIRouter(prefix="/vehicle-updates", tags=["Part-B Vehicle Update"])


@router.get(
    "/template",
    summary="Download CSV or XLSX template for Bulk Part-B Vehicle Update",
)
async def download_vehicle_template(
    fmt: str = Query(default="csv", alias="format"),
) -> Response:
    fmt_clean = "xlsx" if fmt.lower() == "xlsx" else "csv"
    content = generate_template_bytes(fmt_clean)
    media = (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        if fmt_clean == "xlsx"
        else "text/csv; charset=utf-8"
    )
    return Response(
        content=content,
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="vehicle_update_template.{fmt_clean}"'},
    )


@router.post(
    "/import",
    summary="Parse uploaded CSV or XLSX file into editable vehicle update rows",
)
async def import_vehicle_file(
    file: UploadFile = File(...),
) -> dict:
    raw = await file.read()
    rows = parse_vehicle_import_file(file.filename or "upload.csv", raw)
    _, validated = validate_vehicle_rows(rows)
    return {"rows": validated}


@router.post(
    "/preview",
    response_model=VehiclePreviewResponse,
    summary="Validate rows and detect duplicate EWBs before submission",
)
async def preview_vehicle_updates(
    payload: VehiclePreviewRequest,
    session: AuthenticatedSession = Depends(get_current_session),
) -> VehiclePreviewResponse:
    all_valid, validated = validate_vehicle_rows([r.model_dump() for r in payload.rows])
    valid_count = sum(1 for r in validated if r["valid"])
    return VehiclePreviewResponse(
        all_valid=all_valid,
        valid_count=valid_count,
        invalid_count=len(validated) - valid_count,
        rows=validated,
    )


@router.post(
    "/bulk",
    response_model=BulkVehicleSubmitResponse,
    summary="Submit confirmed Bulk Part-B Vehicle Updates sequentially",
)
async def submit_bulk_vehicle_updates(
    payload: BulkVehicleSubmitRequest,
    session: AuthenticatedSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> BulkVehicleSubmitResponse:
    if not payload.confirmed:
        raise AppException(
            message="User confirmation is required before submitting vehicle updates.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="CONFIRMATION_REQUIRED",
        )

    all_valid, validated = validate_vehicle_rows([r.model_dump() for r in payload.rows])
    if not all_valid:
        raise AppException(
            message="One or more rows contain validation errors or duplicate E-Way Bill numbers.",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="VALIDATION_FAILED",
            details={"rows": validated},
        )

    bulk_op_id, models = await vehicle_update_service.execute_bulk_update(
        session=session,
        db=db,
        validated_rows=validated,
    )
    succeeded = sum(1 for m in models if m.execution_status == "verified_success")
    return BulkVehicleSubmitResponse(
        bulk_operation_id=bulk_op_id,
        total=len(models),
        succeeded=succeeded,
        failed=len(models) - succeeded,
        results=[VehicleUpdateResultOut.model_validate(m, from_attributes=True) for m in models],
    )


@router.get(
    "/history",
    response_model=List[VehicleUpdateResultOut],
    summary="List Part-B vehicle update history for the authenticated account",
)
async def list_vehicle_update_history(
    bulk_operation_id: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    session: AuthenticatedSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> List[VehicleUpdateResultOut]:
    account = await get_or_create_gst_account(db, session.username, session.gstin)
    stmt = select(EwayVehicleUpdate).where(EwayVehicleUpdate.gst_account_id == account.id)
    if bulk_operation_id:
        stmt = stmt.where(EwayVehicleUpdate.bulk_operation_id == bulk_operation_id)
    stmt = stmt.order_by(desc(EwayVehicleUpdate.id)).limit(limit)
    res = await db.execute(stmt)
    return [VehicleUpdateResultOut.model_validate(r, from_attributes=True) for r in res.scalars().all()]


from datetime import datetime, timezone

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from core.config import settings
from core.database import check_database_connection
from schemas.health import DatabaseStatus, HealthResponse
from services.ewaybill.browser import browser_manager

router = APIRouter()


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Application and database health check",
)
async def health_check() -> JSONResponse:
    """Verify API availability, MySQL database connectivity, and Playwright readiness."""
    db_connected, db_detail = await check_database_connection()
    overall_status = "healthy" if db_connected else "degraded"
    http_status = status.HTTP_200_OK if db_connected else status.HTTP_503_SERVICE_UNAVAILABLE

    payload = HealthResponse(
        status=overall_status,
        app_name=settings.APP_NAME,
        environment=settings.APP_ENV,
        timestamp=datetime.now(timezone.utc),
        database=DatabaseStatus(connected=db_connected, detail=db_detail),
        playwright_ready=browser_manager.is_initialized,
    )
    return JSONResponse(status_code=http_status, content=payload.model_dump(mode="json"))


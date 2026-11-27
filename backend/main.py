from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from core.config import settings
from core.database import async_engine
from core.exceptions import register_exception_handlers
from core.logging import setup_logging
from routers import api_router
from services.ewaybill.browser import browser_manager
from services.ewaybill.session import session_manager

setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application startup and graceful shutdown."""
    logger.info("Starting %s in '%s' mode", settings.APP_NAME, settings.APP_ENV)
    settings.logs_dir
    settings.storage_dir
    settings.browser_sessions_dir
    session_manager.start_keepalive_loop()
    yield
    logger.info("Shutting down %s", settings.APP_NAME)
    await session_manager.shutdown_all()
    await browser_manager.shutdown()
    await async_engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version="0.1.0",
        debug=settings.DEBUG,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(api_router, prefix=settings.API_PREFIX)

    @app.get("/", tags=["Root"])
    async def root() -> dict:
        return {
            "app": settings.APP_NAME,
            "status": "running",
            "docs": "/docs",
            "health": f"{settings.API_PREFIX}/health",
        }

    return app


app = create_app()


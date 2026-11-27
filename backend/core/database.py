from collections.abc import AsyncGenerator
import logging
from typing import Tuple

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from core.config import settings

logger = logging.getLogger(__name__)

async_engine = create_async_engine(
    settings.async_database_url,
    echo=settings.DEBUG,
    pool_pre_ping=True,
    pool_recycle=1800,
    pool_size=10,
    max_overflow=20,
)

AsyncSessionLocal = async_sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield an async SQLAlchemy database session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


async def check_database_connection() -> Tuple[bool, str]:
    """Verify MySQL connectivity by executing a lightweight SELECT 1 query."""
    try:
        async with async_engine.connect() as conn:
            result = await conn.execute(text("SELECT VERSION()"))
            version = result.scalar_one_or_none()
            return True, str(version) if version else "connected"
    except Exception as exc:
        logger.warning("Database health check failed: %s", exc)
        return False, str(exc)


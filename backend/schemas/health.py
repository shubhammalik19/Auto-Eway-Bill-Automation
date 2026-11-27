from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class DatabaseStatus(BaseModel):
    connected: bool
    detail: str


class HealthResponse(BaseModel):
    status: str
    app_name: str
    environment: str
    timestamp: datetime
    database: DatabaseStatus
    playwright_ready: Optional[bool] = None


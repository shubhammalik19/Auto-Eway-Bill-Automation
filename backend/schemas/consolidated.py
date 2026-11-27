from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel


class ConsolidatedSyncRequest(BaseModel):
    from_date: date
    to_date: date


class ConsolidatedSyncBatchOut(BaseModel):
    id: int
    job_id: int
    batch_index: int
    batch_from_date: date
    batch_to_date: date
    status: str
    attempts: int
    portal_record_count: int
    fetched_count: int
    inserted_count: int
    updated_count: int
    error_message: Optional[str] = None
    completed_at: Optional[datetime] = None


class ConsolidatedSyncJobOut(BaseModel):
    id: int
    gst_account_id: int
    range_from: date
    range_to: date
    status: str
    total_batches: int
    completed_batches: int
    failed_batches: int
    total_fetched: int
    inserted_records: int
    updated_records: int
    started_at: datetime
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    batches: List[ConsolidatedSyncBatchOut] = []


class ConsolidatedEwayBillOut(BaseModel):
    id: int
    gst_account_id: int
    cewb_number: str
    cewb_date: Optional[datetime] = None
    from_place: Optional[str] = None
    from_state: Optional[str] = None
    transport_mode: Optional[str] = None
    vehicle_number: Optional[str] = None
    status: Optional[str] = None
    first_synced_at: datetime
    last_synced_at: datetime


class PaginatedConsolidatedResponse(BaseModel):
    items: List[ConsolidatedEwayBillOut]
    total: int
    page: int
    page_size: int
    total_pages: int


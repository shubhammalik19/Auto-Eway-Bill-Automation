from datetime import date, datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class StateGroupOption(BaseModel):
    value: str
    name: str


class AssignedSyncRequest(BaseModel):
    from_date: date
    to_date: date
    date_basis: Literal["ewb_date", "assign_date"] = "assign_date"
    state_groups: List[StateGroupOption] = Field(..., min_length=1)


class AssignedSyncBatchOut(BaseModel):
    id: int
    sync_job_id: int
    batch_index: int
    state_group_value: str
    state_group_name: str
    date_basis: str
    batch_from_date: date
    batch_to_date: date
    status: str
    records_fetched: int
    records_inserted: int
    records_updated: int
    retry_count: int
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class AssignedSyncJobOut(BaseModel):
    id: int
    gst_account_id: int
    date_basis: str
    range_from: date
    range_to: date
    status: str
    total_batches: int
    completed_batches: int
    failed_batches: int
    total_fetched: int
    records_inserted: int
    records_updated: int
    started_at: datetime
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    batches: List[AssignedSyncBatchOut] = []


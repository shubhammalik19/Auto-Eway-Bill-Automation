from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class CewbRowInput(BaseModel):
    group_id: str = "G1"
    transport_mode: str = "Road"
    from_state: str = ""
    from_state_name: Optional[str] = None
    from_place: str = ""
    vehicle_number: str = ""
    ewb_number: str = ""


class CewbPreviewRequest(BaseModel):
    rows: List[CewbRowInput] = Field(..., min_length=1, max_length=300)
    lookup_portal: bool = True


class CewbPortalEwbDetail(BaseModel):
    ewb_number: str
    ewb_date: str = ""
    generated_by: str = ""
    invoice_number: str = ""
    invoice_date: str = ""
    invoice_amount: str = ""
    source_place: str = ""
    valid_until: str = ""
    valid: bool
    validation_status: str


class CewbPreviewGroupOut(BaseModel):
    group_id: str
    transport_mode: str
    from_state: str
    from_place: str
    vehicle_number: str
    ewb_numbers: List[str]
    valid: bool
    errors: List[str] = []
    warnings: List[str] = []
    vehicle_warning: Optional[str] = None
    ewb_details: List[CewbPortalEwbDetail] = []


class CewbPreviewResponse(BaseModel):
    all_valid: bool
    global_warnings: List[str] = []
    groups: List[CewbPreviewGroupOut]


class CewbGenerateRequest(BaseModel):
    confirmed: bool = False
    confirm_vehicle_warning: bool = False
    rows: List[CewbRowInput] = Field(..., min_length=1, max_length=300)


class CewbGenerationGroupOut(BaseModel):
    id: int
    job_id: int
    group_id: str
    transport_mode: str
    from_state_code: str
    from_state_name: Optional[str] = None
    from_place: str
    vehicle_number: str
    ewb_numbers_json: str
    execution_status: str
    generated_cewb_number: Optional[str] = None
    portal_response: Optional[str] = None
    vehicle_warning: Optional[str] = None
    verified_at: Optional[datetime] = None


class CewbGenerationJobOut(BaseModel):
    id: int
    gst_account_id: int
    mode: str
    status: str
    total_groups: int
    succeeded_groups: int
    failed_groups: int
    started_at: datetime
    completed_at: Optional[datetime] = None
    groups: List[CewbGenerationGroupOut] = []


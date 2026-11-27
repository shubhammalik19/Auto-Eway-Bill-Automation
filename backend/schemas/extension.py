from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ExtensionPrepareRequest(BaseModel):
    ewb_numbers: List[str] = Field(..., min_length=1, max_length=100)


class ExtensionRowIn(BaseModel):
    ewb_number: str = ""
    existing_validity: str = ""
    vehicle_number: str = ""
    current_place: str = ""
    current_pincode: str = ""
    current_state: str = ""
    destination_pincode: str = ""
    original_distance: str = ""
    remaining_distance: Optional[int] = None
    reason_code: str = ""
    remarks: str = ""
    consignment_status: str = "In Transit"
    transit_type: str = "Road"
    transport_mode: str = "Road"
    vehicle_type: str = "Regular"
    trans_doc_no: str = ""
    trans_doc_date: str = ""


class ExtensionValidateRequest(BaseModel):
    rows: List[ExtensionRowIn] = Field(..., min_length=1, max_length=100)


class ExtensionValidateResponse(BaseModel):
    all_valid: bool
    total: int
    eligible_count: int
    ineligible_count: int
    missing_fields: List[str]
    vehicle_groups: Dict[str, List[str]]
    rows: List[Dict[str, Any]]


class ExtensionExecuteRequest(BaseModel):
    confirmed: bool = False
    rows: List[ExtensionRowIn] = Field(..., min_length=1, max_length=100)


class EwayBillExtensionOut(BaseModel):
    id: int
    job_id: int
    ewb_number: str
    previous_validity: Optional[str] = None
    new_validity: Optional[str] = None
    previous_vehicle: Optional[str] = None
    requested_vehicle: str
    current_place: str
    current_pincode: str
    current_state: str
    destination_pincode: Optional[str] = None
    original_distance: Optional[str] = None
    remaining_distance: int
    reason_code: str
    reason_label: str
    remarks: str
    consignment_status: str
    transit_type: str
    transport_mode: str
    vehicle_type: str
    trans_doc_no: Optional[str] = None
    trans_doc_date: Optional[str] = None
    execution_status: str
    portal_response: Optional[str] = None
    verified_at: Optional[datetime] = None


class EwayExtensionJobOut(BaseModel):
    id: int
    gst_account_id: int
    status: str
    total_records: int
    succeeded_records: int
    failed_records: int
    skipped_records: int
    started_at: datetime
    completed_at: Optional[datetime] = None
    items: List[EwayBillExtensionOut] = []


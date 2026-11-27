from datetime import datetime
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class VehicleUpdateRowIn(BaseModel):
    ewb_number: str = ""
    transport_mode: str = "Road"
    vehicle_number: str = ""
    place_of_change: str = ""
    reason_code: str = ""
    trans_doc_no: str = ""
    trans_doc_date: str = ""


class VehiclePreviewRequest(BaseModel):
    rows: List[VehicleUpdateRowIn] = Field(..., min_length=1, max_length=200)


class VehicleValidatedRow(BaseModel):
    row_index: int
    ewb_number: str
    transport_mode: str
    vehicle_number: str
    place_of_change: str
    reason_code: str
    reason_label: str
    trans_doc_no: str
    trans_doc_date: str
    valid: bool
    errors: Dict[str, str] = {}


class VehiclePreviewResponse(BaseModel):
    all_valid: bool
    valid_count: int
    invalid_count: int
    rows: List[VehicleValidatedRow]


class BulkVehicleSubmitRequest(BaseModel):
    confirmed: bool = False
    rows: List[VehicleUpdateRowIn] = Field(..., min_length=1, max_length=200)


class VehicleUpdateResultOut(BaseModel):
    id: int
    bulk_operation_id: str
    row_index: int
    ewb_number: str
    transport_mode: str
    previous_vehicle: Optional[str] = None
    new_vehicle: str
    place_of_change: str
    reason_code: str
    reason_label: str
    trans_doc_no: Optional[str] = None
    trans_doc_date: Optional[str] = None
    execution_status: str
    portal_response: Optional[str] = None
    verified_at: Optional[datetime] = None


class BulkVehicleSubmitResponse(BaseModel):
    bulk_operation_id: str
    total: int
    succeeded: int
    failed: int
    results: List[VehicleUpdateResultOut]


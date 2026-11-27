from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class BulkSearchRequest(BaseModel):
    raw_input: Optional[str] = Field(
        default=None,
        description="Newline, comma, or space-separated E-Way Bill numbers.",
    )
    eway_bill_numbers: Optional[List[str]] = Field(
        default=None,
        description="Explicit list of E-Way Bill numbers.",
    )


class VehicleHistoryItem(BaseModel):
    mode: str = ""
    vehicle_no: str = ""
    from_place: str = ""
    entered_date: str = ""
    entered_by: str = ""
    cewb_no: str = ""
    multi_veh_info: str = ""
    portal: str = ""


class EwayBillDetail(BaseModel):
    ewb_no: str
    found: bool
    error: Optional[str] = None
    ewb_date: str = ""
    generated_by: str = ""
    valid_from: str = ""
    valid_until: str = ""
    irn: str = ""
    portal: str = ""
    supplier_gstin: str = ""
    place_of_dispatch: str = ""
    recipient_gstin: str = ""
    place_of_delivery: str = ""
    document_no: str = ""
    document_date: str = ""
    transaction_type: str = ""
    value_of_goods: str = ""
    hsn_code: str = ""
    reason_for_transportation: str = ""
    transporter: str = ""
    latest_vehicle: str = ""
    vehicle_history: List[VehicleHistoryItem] = []


class BulkSearchResponse(BaseModel):
    total: int
    found_count: int
    failed_count: int
    results: List[EwayBillDetail]


class BulkPdfRequest(BaseModel):
    eway_bill_numbers: List[str] = Field(..., min_length=1, max_length=100)
    detailed: bool = False


class EwayBillRecordOut(BaseModel):
    id: int
    gst_account_id: int
    ewb_number: str
    ewb_date: Optional[datetime] = None
    generator_id: Optional[str] = None
    supply_type: Optional[str] = None
    doc_number: Optional[str] = None
    doc_date: Optional[datetime] = None
    from_gstin_info: Optional[str] = None
    to_gstin_info: Optional[str] = None
    from_pincode: Optional[str] = None
    to_pincode: Optional[str] = None
    status: Optional[str] = None
    valid_until: Optional[datetime] = None
    validity_status: str
    source: Optional[str] = None
    first_synced_at: datetime
    last_synced_at: datetime


class PaginatedEwayBillsResponse(BaseModel):
    items: List[EwayBillRecordOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class EwayBillsSummaryResponse(BaseModel):
    total_records: int
    expiring_today: int
    past_validity: int
    last_successful_sync_at: Optional[datetime] = None


class EwaySyncLogOut(BaseModel):
    id: int
    gst_account_id: int
    sync_started_at: datetime
    sync_completed_at: Optional[datetime] = None
    total_records: int
    inserted_records: int
    updated_records: int
    failed_records: int
    status: str
    file_format: Optional[str] = None
    error_message: Optional[str] = None


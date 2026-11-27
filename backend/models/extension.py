from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base, TimestampMixin


class EwayExtensionJob(Base, TimestampMixin):
    """Tracks a Bulk E-Way Bill Extension execution job."""

    __tablename__ = "eway_extension_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    gst_account_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("gst_accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(32), default="running", nullable=False)
    total_records: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    succeeded_records: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_records: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    skipped_records: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class EwayBillExtension(Base, TimestampMixin):
    """Stores per-EWB original values, requested values, confirmed results, and history."""

    __tablename__ = "eway_bill_extensions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("eway_extension_jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    gst_account_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("gst_accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    ewb_number: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    previous_validity: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    new_validity: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    previous_vehicle: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    requested_vehicle: Mapped[str] = mapped_column(String(32), nullable=False)
    current_place: Mapped[str] = mapped_column(String(150), nullable=False)
    current_pincode: Mapped[str] = mapped_column(String(10), nullable=False)
    current_state: Mapped[str] = mapped_column(String(100), nullable=False)
    destination_pincode: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    original_distance: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    remaining_distance: Mapped[int] = mapped_column(Integer, nullable=False)
    reason_code: Mapped[str] = mapped_column(String(8), nullable=False)
    reason_label: Mapped[str] = mapped_column(String(64), nullable=False)
    remarks: Mapped[str] = mapped_column(String(255), nullable=False)
    consignment_status: Mapped[str] = mapped_column(String(32), default="In Transit", nullable=False)
    transit_type: Mapped[str] = mapped_column(String(32), default="Road", nullable=False)
    transport_mode: Mapped[str] = mapped_column(String(32), default="Road", nullable=False)
    vehicle_type: Mapped[str] = mapped_column(String(32), default="Regular", nullable=False)
    trans_doc_no: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    trans_doc_date: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    execution_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    portal_response: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


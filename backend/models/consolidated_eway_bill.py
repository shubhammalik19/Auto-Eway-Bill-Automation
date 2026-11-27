from datetime import date, datetime
from typing import Optional

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base, TimestampMixin


class ConsolidatedEwayBill(Base, TimestampMixin):
    """Master table for Consolidated E-Way Bills isolated by gst_account_id."""

    __tablename__ = "consolidated_eway_bills"
    __table_args__ = (
        UniqueConstraint("gst_account_id", "cewb_number", name="uq_cewb_account_number"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    gst_account_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("gst_accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    cewb_number: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    cewb_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    from_place: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    from_state: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    transport_mode: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    vehicle_number: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, index=True)
    status: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    first_synced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_synced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ConsolidatedSyncJob(Base, TimestampMixin):
    """Tracks a Consolidated E-Way Bill date-range sync job."""

    __tablename__ = "consolidated_sync_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    gst_account_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("gst_accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    range_from: Mapped[date] = mapped_column(Date, nullable=False)
    range_to: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="running", nullable=False)
    total_batches: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completed_batches: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_batches: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_fetched: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    inserted_records: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_records: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class ConsolidatedSyncBatch(Base, TimestampMixin):
    """Tracks individual 5-day batch completion state for resumable syncs."""

    __tablename__ = "consolidated_sync_batches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("consolidated_sync_jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    batch_index: Mapped[int] = mapped_column(Integer, nullable=False)
    batch_from_date: Mapped[date] = mapped_column(Date, nullable=False)
    batch_to_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    portal_record_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    fetched_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    inserted_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class ConsolidatedEwayBillDetail(Base, TimestampMixin):
    """Links individual E-Way Bills to a Consolidated E-Way Bill."""

    __tablename__ = "consolidated_eway_bill_details"
    __table_args__ = (
        UniqueConstraint("gst_account_id", "cewb_number", "ewb_number", name="uq_cewb_detail_cewb_ewb"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    gst_account_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("gst_accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    consolidated_eway_bill_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("consolidated_eway_bills.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    cewb_number: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    ewb_number: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    ewb_date_raw: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    generated_by: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    invoice_number: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    invoice_date_raw: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    invoice_amount: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    source_place: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    valid_until_raw: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)


class CewbGenerationJob(Base, TimestampMixin):
    """Tracks Single or Bulk Consolidated E-Way Bill generation jobs."""

    __tablename__ = "cewb_generation_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    gst_account_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("gst_accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    mode: Mapped[str] = mapped_column(String(16), default="single", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="running", nullable=False)
    total_groups: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    succeeded_groups: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_groups: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class CewbGenerationGroup(Base, TimestampMixin):
    """Persists each group's request, generated CEWB number, and portal status."""

    __tablename__ = "cewb_generation_groups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("cewb_generation_jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    gst_account_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("gst_accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    group_id: Mapped[str] = mapped_column(String(64), nullable=False)
    transport_mode: Mapped[str] = mapped_column(String(32), default="Road", nullable=False)
    from_state_code: Mapped[str] = mapped_column(String(16), nullable=False)
    from_state_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    from_place: Mapped[str] = mapped_column(String(150), nullable=False)
    vehicle_number: Mapped[str] = mapped_column(String(32), nullable=False)
    ewb_numbers_json: Mapped[str] = mapped_column(Text, nullable=False)
    execution_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    generated_cewb_number: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, index=True)
    portal_response: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    vehicle_warning: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    confirmed_vehicle_warning: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

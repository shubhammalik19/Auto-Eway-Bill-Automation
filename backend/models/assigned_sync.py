from datetime import date, datetime
from typing import Optional

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base, TimestampMixin


class AssignedSyncJob(Base, TimestampMixin):
    """Tracks an All-States Assigned E-Way Bills bulk sync job."""

    __tablename__ = "assigned_sync_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    gst_account_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("gst_accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    date_basis: Mapped[str] = mapped_column(String(32), default="assign_date", nullable=False)
    range_from: Mapped[date] = mapped_column(Date, nullable=False)
    range_to: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="running", nullable=False)
    total_batches: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completed_batches: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_batches: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_fetched: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_inserted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_updated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class AssignedSyncBatch(Base, TimestampMixin):
    """Tracks each state-group + 5-day date batch for resumable assigned EWB syncs."""

    __tablename__ = "assigned_sync_batches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sync_job_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("assigned_sync_jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    batch_index: Mapped[int] = mapped_column(Integer, nullable=False)
    state_group_value: Mapped[str] = mapped_column(String(32), nullable=False)
    state_group_name: Mapped[str] = mapped_column(String(500), nullable=False)
    date_basis: Mapped[str] = mapped_column(String(32), nullable=False)
    batch_from_date: Mapped[date] = mapped_column(Date, nullable=False)
    batch_to_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    records_fetched: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_inserted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_updated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


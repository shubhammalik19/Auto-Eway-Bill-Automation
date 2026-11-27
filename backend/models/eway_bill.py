from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base, TimestampMixin


class EwayBill(Base, TimestampMixin):
    """Master table for synced E-Way Bills isolated by gst_account_id."""

    __tablename__ = "eway_bills"
    __table_args__ = (
        UniqueConstraint("gst_account_id", "ewb_number", name="uq_eway_bills_account_ewb"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    gst_account_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("gst_accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    ewb_number: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    ewb_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    generator_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    supply_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    doc_number: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    doc_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    from_gstin_info: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    to_gstin_info: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    from_pincode: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    to_pincode: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    status: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    valid_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    source: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    first_synced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_synced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class EwaySyncLog(Base, TimestampMixin):
    """Audit log for expiring E-Way Bill sync executions."""

    __tablename__ = "eway_sync_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    gst_account_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("gst_accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sync_started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    sync_completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    total_records: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    inserted_records: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_records: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_records: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="running", nullable=False)
    file_format: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


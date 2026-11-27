from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base, TimestampMixin


class EwayVehicleUpdate(Base, TimestampMixin):
    """Tracks individual rows in a Bulk Part-B Vehicle Update operation."""

    __tablename__ = "eway_vehicle_updates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bulk_operation_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    gst_account_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("gst_accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    row_index: Mapped[int] = mapped_column(Integer, nullable=False)
    ewb_number: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    transport_mode: Mapped[str] = mapped_column(String(32), default="Road", nullable=False)
    previous_vehicle: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    new_vehicle: Mapped[str] = mapped_column(String(32), nullable=False)
    place_of_change: Mapped[str] = mapped_column(String(150), nullable=False)
    reason_code: Mapped[str] = mapped_column(String(8), nullable=False)
    reason_label: Mapped[str] = mapped_column(String(64), nullable=False)
    trans_doc_no: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    trans_doc_date: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    execution_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    portal_response: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


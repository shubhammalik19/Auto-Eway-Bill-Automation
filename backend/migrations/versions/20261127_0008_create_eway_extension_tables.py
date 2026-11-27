"""create eway_extension_jobs and eway_bill_extensions tables

Revision ID: 20261127_0008
Revises: 20261127_0007
Create Date: 2026-11-27 05:46:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261127_0008"
down_revision: Union[str, None] = "20261127_0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "eway_extension_jobs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("gst_account_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="running"),
        sa.Column("total_records", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("succeeded_records", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed_records", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("skipped_records", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["gst_account_id"], ["gst_accounts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_eway_extension_jobs_gst_account_id", "eway_extension_jobs", ["gst_account_id"])

    op.create_table(
        "eway_bill_extensions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("job_id", sa.Integer(), nullable=False),
        sa.Column("gst_account_id", sa.Integer(), nullable=False),
        sa.Column("ewb_number", sa.String(length=32), nullable=False),
        sa.Column("previous_validity", sa.String(length=64), nullable=True),
        sa.Column("new_validity", sa.String(length=64), nullable=True),
        sa.Column("previous_vehicle", sa.String(length=32), nullable=True),
        sa.Column("requested_vehicle", sa.String(length=32), nullable=False),
        sa.Column("current_place", sa.String(length=150), nullable=False),
        sa.Column("current_pincode", sa.String(length=10), nullable=False),
        sa.Column("current_state", sa.String(length=100), nullable=False),
        sa.Column("destination_pincode", sa.String(length=10), nullable=True),
        sa.Column("original_distance", sa.String(length=32), nullable=True),
        sa.Column("remaining_distance", sa.Integer(), nullable=False),
        sa.Column("reason_code", sa.String(length=8), nullable=False),
        sa.Column("reason_label", sa.String(length=64), nullable=False),
        sa.Column("remarks", sa.String(length=255), nullable=False),
        sa.Column("consignment_status", sa.String(length=32), nullable=False, server_default="In Transit"),
        sa.Column("transit_type", sa.String(length=32), nullable=False, server_default="Road"),
        sa.Column("transport_mode", sa.String(length=32), nullable=False, server_default="Road"),
        sa.Column("vehicle_type", sa.String(length=32), nullable=False, server_default="Regular"),
        sa.Column("trans_doc_no", sa.String(length=64), nullable=True),
        sa.Column("trans_doc_date", sa.String(length=32), nullable=True),
        sa.Column("execution_status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("portal_response", sa.Text(), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["eway_extension_jobs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["gst_account_id"], ["gst_accounts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_eway_bill_extensions_job_id", "eway_bill_extensions", ["job_id"])
    op.create_index("ix_eway_bill_extensions_gst_account_id", "eway_bill_extensions", ["gst_account_id"])
    op.create_index("ix_eway_bill_extensions_ewb_number", "eway_bill_extensions", ["ewb_number"])
    op.create_index("ix_eway_bill_extensions_execution_status", "eway_bill_extensions", ["execution_status"])


def downgrade() -> None:
    op.drop_index("ix_eway_bill_extensions_execution_status", table_name="eway_bill_extensions")
    op.drop_index("ix_eway_bill_extensions_ewb_number", table_name="eway_bill_extensions")
    op.drop_index("ix_eway_bill_extensions_gst_account_id", table_name="eway_bill_extensions")
    op.drop_index("ix_eway_bill_extensions_job_id", table_name="eway_bill_extensions")
    op.drop_table("eway_bill_extensions")
    op.drop_index("ix_eway_extension_jobs_gst_account_id", table_name="eway_extension_jobs")
    op.drop_table("eway_extension_jobs")


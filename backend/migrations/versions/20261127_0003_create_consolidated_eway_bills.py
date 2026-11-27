"""create consolidated_eway_bills and sync job/batch tables

Revision ID: 20261127_0003
Revises: 20261127_0002
Create Date: 2026-11-27 05:04:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261127_0003"
down_revision: Union[str, None] = "20261127_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "consolidated_eway_bills",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("gst_account_id", sa.Integer(), nullable=False),
        sa.Column("cewb_number", sa.String(length=32), nullable=False),
        sa.Column("cewb_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("from_place", sa.String(length=150), nullable=True),
        sa.Column("from_state", sa.String(length=100), nullable=True),
        sa.Column("transport_mode", sa.String(length=50), nullable=True),
        sa.Column("vehicle_number", sa.String(length=32), nullable=True),
        sa.Column("status", sa.String(length=64), nullable=True),
        sa.Column("first_synced_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["gst_account_id"], ["gst_accounts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("gst_account_id", "cewb_number", name="uq_cewb_account_number"),
    )
    op.create_index("ix_consolidated_eway_bills_gst_account_id", "consolidated_eway_bills", ["gst_account_id"])
    op.create_index("ix_consolidated_eway_bills_cewb_number", "consolidated_eway_bills", ["cewb_number"])
    op.create_index("ix_consolidated_eway_bills_cewb_date", "consolidated_eway_bills", ["cewb_date"])
    op.create_index("ix_consolidated_eway_bills_vehicle_number", "consolidated_eway_bills", ["vehicle_number"])
    op.create_index("ix_consolidated_eway_bills_status", "consolidated_eway_bills", ["status"])

    op.create_table(
        "consolidated_sync_jobs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("gst_account_id", sa.Integer(), nullable=False),
        sa.Column("range_from", sa.Date(), nullable=False),
        sa.Column("range_to", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="running"),
        sa.Column("total_batches", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completed_batches", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed_batches", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_fetched", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("inserted_records", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_records", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["gst_account_id"], ["gst_accounts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_consolidated_sync_jobs_gst_account_id", "consolidated_sync_jobs", ["gst_account_id"])

    op.create_table(
        "consolidated_sync_batches",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("job_id", sa.Integer(), nullable=False),
        sa.Column("batch_index", sa.Integer(), nullable=False),
        sa.Column("batch_from_date", sa.Date(), nullable=False),
        sa.Column("batch_to_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("portal_record_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("fetched_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("inserted_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["consolidated_sync_jobs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_consolidated_sync_batches_job_id", "consolidated_sync_batches", ["job_id"])


def downgrade() -> None:
    op.drop_index("ix_consolidated_sync_batches_job_id", table_name="consolidated_sync_batches")
    op.drop_table("consolidated_sync_batches")
    op.drop_index("ix_consolidated_sync_jobs_gst_account_id", table_name="consolidated_sync_jobs")
    op.drop_table("consolidated_sync_jobs")
    op.drop_index("ix_consolidated_eway_bills_status", table_name="consolidated_eway_bills")
    op.drop_index("ix_consolidated_eway_bills_vehicle_number", table_name="consolidated_eway_bills")
    op.drop_index("ix_consolidated_eway_bills_cewb_date", table_name="consolidated_eway_bills")
    op.drop_index("ix_consolidated_eway_bills_cewb_number", table_name="consolidated_eway_bills")
    op.drop_index("ix_consolidated_eway_bills_gst_account_id", table_name="consolidated_eway_bills")
    op.drop_table("consolidated_eway_bills")

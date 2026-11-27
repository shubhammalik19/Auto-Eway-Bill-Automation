"""create assigned_sync_jobs and assigned_sync_batches tables

Revision ID: 20261127_0004
Revises: 20261127_0003
Create Date: 2026-11-27 05:13:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261127_0004"
down_revision: Union[str, None] = "20261127_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "assigned_sync_jobs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("gst_account_id", sa.Integer(), nullable=False),
        sa.Column("date_basis", sa.String(length=32), nullable=False, server_default="assign_date"),
        sa.Column("range_from", sa.Date(), nullable=False),
        sa.Column("range_to", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="running"),
        sa.Column("total_batches", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completed_batches", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed_batches", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_fetched", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("records_inserted", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("records_updated", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["gst_account_id"], ["gst_accounts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_assigned_sync_jobs_gst_account_id", "assigned_sync_jobs", ["gst_account_id"])

    op.create_table(
        "assigned_sync_batches",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("sync_job_id", sa.Integer(), nullable=False),
        sa.Column("batch_index", sa.Integer(), nullable=False),
        sa.Column("state_group_value", sa.String(length=32), nullable=False),
        sa.Column("state_group_name", sa.String(length=120), nullable=False),
        sa.Column("date_basis", sa.String(length=32), nullable=False),
        sa.Column("batch_from_date", sa.Date(), nullable=False),
        sa.Column("batch_to_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("records_fetched", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("records_inserted", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("records_updated", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["sync_job_id"], ["assigned_sync_jobs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_assigned_sync_batches_sync_job_id", "assigned_sync_batches", ["sync_job_id"])


def downgrade() -> None:
    op.drop_index("ix_assigned_sync_batches_sync_job_id", table_name="assigned_sync_batches")
    op.drop_table("assigned_sync_batches")
    op.drop_index("ix_assigned_sync_jobs_gst_account_id", table_name="assigned_sync_jobs")
    op.drop_table("assigned_sync_jobs")


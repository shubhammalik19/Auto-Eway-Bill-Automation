"""create consolidated_eway_bill_details and cewb_generation tables

Revision ID: 20261127_0007
Revises: 20261127_0006
Create Date: 2026-11-27 05:34:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261127_0007"
down_revision: Union[str, None] = "20261127_0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "consolidated_eway_bill_details",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("gst_account_id", sa.Integer(), nullable=False),
        sa.Column("consolidated_eway_bill_id", sa.Integer(), nullable=True),
        sa.Column("cewb_number", sa.String(length=32), nullable=False),
        sa.Column("ewb_number", sa.String(length=32), nullable=False),
        sa.Column("ewb_date_raw", sa.String(length=64), nullable=True),
        sa.Column("generated_by", sa.String(length=150), nullable=True),
        sa.Column("invoice_number", sa.String(length=64), nullable=True),
        sa.Column("invoice_date_raw", sa.String(length=64), nullable=True),
        sa.Column("invoice_amount", sa.String(length=64), nullable=True),
        sa.Column("source_place", sa.String(length=150), nullable=True),
        sa.Column("valid_until_raw", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["gst_account_id"], ["gst_accounts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["consolidated_eway_bill_id"], ["consolidated_eway_bills.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("gst_account_id", "cewb_number", "ewb_number", name="uq_cewb_detail_cewb_ewb"),
    )
    op.create_index("ix_cewb_details_gst_account_id", "consolidated_eway_bill_details", ["gst_account_id"])
    op.create_index("ix_cewb_details_cewb_number", "consolidated_eway_bill_details", ["cewb_number"])
    op.create_index("ix_cewb_details_ewb_number", "consolidated_eway_bill_details", ["ewb_number"])

    op.create_table(
        "cewb_generation_jobs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("gst_account_id", sa.Integer(), nullable=False),
        sa.Column("mode", sa.String(length=16), nullable=False, server_default="single"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="running"),
        sa.Column("total_groups", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("succeeded_groups", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed_groups", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["gst_account_id"], ["gst_accounts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_cewb_generation_jobs_gst_account_id", "cewb_generation_jobs", ["gst_account_id"])

    op.create_table(
        "cewb_generation_groups",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("job_id", sa.Integer(), nullable=False),
        sa.Column("gst_account_id", sa.Integer(), nullable=False),
        sa.Column("group_id", sa.String(length=64), nullable=False),
        sa.Column("transport_mode", sa.String(length=32), nullable=False, server_default="Road"),
        sa.Column("from_state_code", sa.String(length=16), nullable=False),
        sa.Column("from_state_name", sa.String(length=100), nullable=True),
        sa.Column("from_place", sa.String(length=150), nullable=False),
        sa.Column("vehicle_number", sa.String(length=32), nullable=False),
        sa.Column("ewb_numbers_json", sa.Text(), nullable=False),
        sa.Column("execution_status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("generated_cewb_number", sa.String(length=32), nullable=True),
        sa.Column("portal_response", sa.Text(), nullable=True),
        sa.Column("vehicle_warning", sa.Text(), nullable=True),
        sa.Column("confirmed_vehicle_warning", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["cewb_generation_jobs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["gst_account_id"], ["gst_accounts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_cewb_generation_groups_job_id", "cewb_generation_groups", ["job_id"])
    op.create_index("ix_cewb_generation_groups_gst_account_id", "cewb_generation_groups", ["gst_account_id"])
    op.create_index("ix_cewb_generation_groups_cewb", "cewb_generation_groups", ["generated_cewb_number"])


def downgrade() -> None:
    op.drop_index("ix_cewb_generation_groups_cewb", table_name="cewb_generation_groups")
    op.drop_index("ix_cewb_generation_groups_gst_account_id", table_name="cewb_generation_groups")
    op.drop_index("ix_cewb_generation_groups_job_id", table_name="cewb_generation_groups")
    op.drop_table("cewb_generation_groups")
    op.drop_index("ix_cewb_generation_jobs_gst_account_id", table_name="cewb_generation_jobs")
    op.drop_table("cewb_generation_jobs")
    op.drop_index("ix_cewb_details_ewb_number", table_name="consolidated_eway_bill_details")
    op.drop_index("ix_cewb_details_cewb_number", table_name="consolidated_eway_bill_details")
    op.drop_index("ix_cewb_details_gst_account_id", table_name="consolidated_eway_bill_details")
    op.drop_table("consolidated_eway_bill_details")


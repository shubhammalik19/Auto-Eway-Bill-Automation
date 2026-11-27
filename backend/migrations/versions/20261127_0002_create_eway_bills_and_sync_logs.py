"""create eway_bills and eway_sync_logs tables

Revision ID: 20261127_0002
Revises: 20261127_0001
Create Date: 2026-11-27 04:48:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261127_0002"
down_revision: Union[str, None] = "20261127_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "eway_bills",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("gst_account_id", sa.Integer(), nullable=False),
        sa.Column("ewb_number", sa.String(length=32), nullable=False),
        sa.Column("ewb_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("generator_id", sa.String(length=64), nullable=True),
        sa.Column("supply_type", sa.String(length=64), nullable=True),
        sa.Column("doc_number", sa.String(length=64), nullable=True),
        sa.Column("doc_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("from_gstin_info", sa.Text(), nullable=True),
        sa.Column("to_gstin_info", sa.Text(), nullable=True),
        sa.Column("from_pincode", sa.String(length=10), nullable=True),
        sa.Column("to_pincode", sa.String(length=10), nullable=True),
        sa.Column("status", sa.String(length=64), nullable=True),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source", sa.String(length=64), nullable=True),
        sa.Column("first_synced_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["gst_account_id"], ["gst_accounts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("gst_account_id", "ewb_number", name="uq_eway_bills_account_ewb"),
    )
    op.create_index("ix_eway_bills_gst_account_id", "eway_bills", ["gst_account_id"], unique=False)
    op.create_index("ix_eway_bills_ewb_number", "eway_bills", ["ewb_number"], unique=False)
    op.create_index("ix_eway_bills_doc_number", "eway_bills", ["doc_number"], unique=False)
    op.create_index("ix_eway_bills_status", "eway_bills", ["status"], unique=False)
    op.create_index("ix_eway_bills_valid_until", "eway_bills", ["valid_until"], unique=False)

    op.create_table(
        "eway_sync_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("gst_account_id", sa.Integer(), nullable=False),
        sa.Column("sync_started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sync_completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("total_records", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("inserted_records", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_records", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed_records", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="running"),
        sa.Column("file_format", sa.String(length=32), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["gst_account_id"], ["gst_accounts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_eway_sync_logs_gst_account_id", "eway_sync_logs", ["gst_account_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_eway_sync_logs_gst_account_id", table_name="eway_sync_logs")
    op.drop_table("eway_sync_logs")
    op.drop_index("ix_eway_bills_valid_until", table_name="eway_bills")
    op.drop_index("ix_eway_bills_status", table_name="eway_bills")
    op.drop_index("ix_eway_bills_doc_number", table_name="eway_bills")
    op.drop_index("ix_eway_bills_ewb_number", table_name="eway_bills")
    op.drop_index("ix_eway_bills_gst_account_id", table_name="eway_bills")
    op.drop_table("eway_bills")


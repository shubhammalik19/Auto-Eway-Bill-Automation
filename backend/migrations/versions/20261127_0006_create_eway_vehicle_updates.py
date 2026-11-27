"""create eway_vehicle_updates table

Revision ID: 20261127_0006
Revises: 20261127_0005
Create Date: 2026-11-27 05:22:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261127_0006"
down_revision: Union[str, None] = "20261127_0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "eway_vehicle_updates",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("bulk_operation_id", sa.String(length=64), nullable=False),
        sa.Column("gst_account_id", sa.Integer(), nullable=False),
        sa.Column("row_index", sa.Integer(), nullable=False),
        sa.Column("ewb_number", sa.String(length=32), nullable=False),
        sa.Column("transport_mode", sa.String(length=32), nullable=False, server_default="Road"),
        sa.Column("previous_vehicle", sa.String(length=32), nullable=True),
        sa.Column("new_vehicle", sa.String(length=32), nullable=False),
        sa.Column("place_of_change", sa.String(length=150), nullable=False),
        sa.Column("reason_code", sa.String(length=8), nullable=False),
        sa.Column("reason_label", sa.String(length=64), nullable=False),
        sa.Column("trans_doc_no", sa.String(length=64), nullable=True),
        sa.Column("trans_doc_date", sa.String(length=32), nullable=True),
        sa.Column("execution_status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("portal_response", sa.Text(), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["gst_account_id"], ["gst_accounts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_eway_vehicle_updates_bulk_operation_id", "eway_vehicle_updates", ["bulk_operation_id"])
    op.create_index("ix_eway_vehicle_updates_gst_account_id", "eway_vehicle_updates", ["gst_account_id"])
    op.create_index("ix_eway_vehicle_updates_ewb_number", "eway_vehicle_updates", ["ewb_number"])
    op.create_index("ix_eway_vehicle_updates_execution_status", "eway_vehicle_updates", ["execution_status"])


def downgrade() -> None:
    op.drop_index("ix_eway_vehicle_updates_execution_status", table_name="eway_vehicle_updates")
    op.drop_index("ix_eway_vehicle_updates_ewb_number", table_name="eway_vehicle_updates")
    op.drop_index("ix_eway_vehicle_updates_gst_account_id", table_name="eway_vehicle_updates")
    op.drop_index("ix_eway_vehicle_updates_bulk_operation_id", table_name="eway_vehicle_updates")
    op.drop_table("eway_vehicle_updates")


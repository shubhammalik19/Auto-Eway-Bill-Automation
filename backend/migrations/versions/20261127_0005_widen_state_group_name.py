"""widen state_group_name to 500 chars

Revision ID: 20261127_0005
Revises: 20261127_0004
Create Date: 2026-11-27 05:17:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261127_0005"
down_revision: Union[str, None] = "20261127_0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "assigned_sync_batches",
        "state_group_name",
        existing_type=sa.String(length=120),
        type_=sa.String(length=500),
        existing_nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        "assigned_sync_batches",
        "state_group_name",
        existing_type=sa.String(length=500),
        type_=sa.String(length=120),
        existing_nullable=False,
    )


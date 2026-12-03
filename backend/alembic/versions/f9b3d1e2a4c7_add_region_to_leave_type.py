"""add region to leave_type

Revision ID: f9b3d1e2a4c7
Revises: e8a4c2f1b7d9
Create Date: 2026-12-03 19:30:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f9b3d1e2a4c7"
down_revision: Union[str, None] = "e8a4c2f1b7d9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("leave_type", sa.Column("region", sa.String(length=100), nullable=True))
    op.add_column(
        "employee",
        sa.Column("workload_visible", sa.Boolean(), server_default=sa.text("true"), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("employee", "workload_visible")
    op.drop_column("leave_type", "region")

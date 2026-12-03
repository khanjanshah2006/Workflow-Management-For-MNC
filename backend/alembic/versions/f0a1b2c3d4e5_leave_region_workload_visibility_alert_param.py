"""Add leave policy region, employee workload visibility, and failed login alert param.

Revision ID: f0a1b2c3d4e5
Revises: e8a4c2f1b7d9
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f0a1b2c3d4e5"
down_revision: Union[str, Sequence[str], None] = "e8a4c2f1b7d9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _columns(table: str) -> set[str] | None:
    if op.get_context().as_sql:
        return None
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(table)}


def upgrade() -> None:
    leave_cols = _columns("leave_type")
    if leave_cols is None or "region" not in leave_cols:
        op.add_column("leave_type", sa.Column("region", sa.String(length=100), nullable=True))

    emp_cols = _columns("employee")
    if emp_cols is None or "workload_visibility" not in emp_cols:
        op.add_column("employee", sa.Column("workload_visibility", sa.Text(), nullable=True))

    op.execute(
        sa.text(
            """
            INSERT INTO system_parameter (param_key, param_value, param_type, description)
            SELECT
                'failed_login_alert_threshold',
                '5',
                'integer',
                'Failed login count per IP/account in 1h before flagging a suspicious anomaly alert'
            WHERE NOT EXISTS (
                SELECT 1 FROM system_parameter WHERE param_key = 'failed_login_alert_threshold'
            )
            """
        )
    )


def downgrade() -> None:
    op.execute(sa.text("DELETE FROM system_parameter WHERE param_key = 'failed_login_alert_threshold'"))
    emp_cols = _columns("employee")
    if emp_cols is None or "workload_visibility" in emp_cols:
        op.drop_column("employee", "workload_visibility")
    leave_cols = _columns("leave_type")
    if leave_cols is None or "region" in leave_cols:
        op.drop_column("leave_type", "region")

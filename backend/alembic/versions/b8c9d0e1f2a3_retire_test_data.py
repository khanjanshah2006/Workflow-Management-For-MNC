"""Retire leftover test rows from shared data (R2-26, R2-36).

Leave types named "TEST ..." were shown to every employee, and a "TEST-Dept"
department and "TEST-PRJ-*" projects sat in the real lists. Leave types are
switched off (history keeps pointing at them), unused test departments are
removed, and test projects are cancelled. Only names that start with "TEST"
are touched, and re-running changes nothing.

Revision ID: b8c9d0e1f2a3
Revises: a7b8c9d0e1f2
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b8c9d0e1f2a3"
down_revision: Union[str, Sequence[str], None] = "a7b8c9d0e1f2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_table(name: str) -> bool:
    return name in sa.inspect(op.get_bind()).get_table_names()


def upgrade() -> None:
    bind = op.get_bind()
    if _has_table("leave_type"):
        bind.execute(sa.text("UPDATE leave_type SET is_active = :off WHERE UPPER(name) LIKE 'TEST%'"), {"off": False})
    if _has_table("department") and _has_table("employee"):
        bind.execute(sa.text(
            "DELETE FROM department WHERE UPPER(name) LIKE 'TEST%' "
            "AND dept_id NOT IN (SELECT dept_id FROM employee WHERE dept_id IS NOT NULL)"
            + (" AND dept_id NOT IN (SELECT dept_id FROM team WHERE dept_id IS NOT NULL)" if _has_table("team") else "")
        ))
    if _has_table("project"):
        bind.execute(sa.text(
            "UPDATE project SET status = 'CANCELLED' "
            "WHERE UPPER(project_code) LIKE 'TEST-%' AND status NOT IN ('CANCELLED', 'COMPLETED')"
        ))


def downgrade() -> None:
    # Retired test rows aren't worth restoring.
    pass

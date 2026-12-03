"""Employee self-service profile fields: address, emergency contact, bio (R2-1).

My Profile accepted these fields but the employee table had no columns for
them, so the API echoed the values once and dropped them.

Checks what already exists, so the upgrade is safe to re-run.

Revision ID: a7b8c9d0e1f2
Revises: f1a2b3c4d5e6
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a7b8c9d0e1f2"
down_revision: Union[str, Sequence[str], None] = "f1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_NEW_COLUMNS = (
    ("address", 255),
    ("emergency_contact", 100),
    ("bio", 500),
)


def _columns(table: str) -> set[str]:
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(table)}


def upgrade() -> None:
    existing = _columns("employee")
    for name, length in _NEW_COLUMNS:
        if name not in existing:
            op.add_column("employee", sa.Column(name, sa.String(length), nullable=True))


def downgrade() -> None:
    existing = _columns("employee")
    for name, _ in reversed(_NEW_COLUMNS):
        if name in existing:
            op.drop_column("employee", name)

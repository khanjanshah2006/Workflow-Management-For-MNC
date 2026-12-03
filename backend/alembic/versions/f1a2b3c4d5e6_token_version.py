"""Token version on user_account, so logout and password change end sessions (E-4).

Access and refresh tokens carry the account's token_version as "tv". Logout
and password change bump it, so tokens issued before stop working at once
instead of living until they expire.

Checks what already exists, so the upgrade is safe to re-run.

Revision ID: f1a2b3c4d5e6
Revises: e8a4c2f1b7d9
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f1a2b3c4d5e6"
down_revision: Union[str, Sequence[str], None] = "e8a4c2f1b7d9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _columns(table: str) -> set[str]:
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(table)}


def upgrade() -> None:
    if "token_version" not in _columns("user_account"):
        op.add_column(
            "user_account",
            sa.Column("token_version", sa.Integer(), nullable=False, server_default="0"),
        )


def downgrade() -> None:
    if "token_version" in _columns("user_account"):
        op.drop_column("user_account", "token_version")

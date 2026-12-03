"""merge develop and backend security heads

Revision ID: 747de2ae5af2
Revises: b8c9d0e1f2a3, f9b3d1e2a4c7
Create Date: 2026-12-03 22:48:29.789743

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '747de2ae5af2'
down_revision: Union[str, Sequence[str], None] = ('b8c9d0e1f2a3', 'f9b3d1e2a4c7')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass

"""Forced password change flag, and PM profiles for existing PM accounts.

- user_account.must_change_password: set when an admin or HR chooses a user's
  password (new account or reset); cleared when the user changes it.
- Backfills a project_manager row for every PM account that has none, so a PM
  created through User Admin can create projects. Uses the linked employee
  record when there is one.
- max_upload_size_mb said 25 while uploads were capped at 5 MB. Uploads now
  follow the parameter (capped by MAX_UPLOAD_MB), so the untouched seed value
  25 is set to 5 to keep today's limit.

Every step checks what already exists, so the upgrade is safe to re-run.

Revision ID: e8a4c2f1b7d9
Revises: 7e3574f83412
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e8a4c2f1b7d9"
down_revision: Union[str, Sequence[str], None] = "7e3574f83412"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _columns(table: str) -> set[str]:
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(table)}


def upgrade() -> None:
    if "must_change_password" not in _columns("user_account"):
        op.add_column(
            "user_account",
            sa.Column(
                "must_change_password",
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            ),
        )

    # PM accounts without a project_manager profile get one, copied from their
    # employee record when it exists.
    # Postgres won't assign a text literal to the enum column in INSERT ... SELECT.
    status_expr = (
        "CAST('ACTIVE' AS common_status_enum)"
        if op.get_context().dialect.name == "postgresql"
        else "'ACTIVE'"
    )
    op.execute(
        sa.text(
            f"""
            INSERT INTO project_manager
                (account_id, dept_id, emp_code, full_name, email, phone, date_of_joining, status)
            SELECT
                ua.account_id,
                e.dept_id,
                COALESCE(e.emp_code, 'PM-' || SUBSTRING(CAST(ua.account_id AS TEXT), 1, 8)),
                COALESCE(e.full_name, ua.email),
                ua.email,
                e.phone,
                COALESCE(e.date_of_joining, CURRENT_DATE),
                {status_expr}
            FROM user_account ua
            LEFT JOIN employee e ON e.account_id = ua.account_id
            WHERE CAST(ua.user_type AS TEXT) = 'PM'
              AND NOT EXISTS (
                  SELECT 1 FROM project_manager pm WHERE pm.account_id = ua.account_id
              )
              AND NOT EXISTS (
                  SELECT 1 FROM project_manager pm WHERE pm.email = ua.email
              )
            """
        )
    )

    op.execute(
        sa.text(
            "UPDATE system_parameter SET value = '5' "
            "WHERE key = 'max_upload_size_mb' AND value = '25'"
        )
    )


def downgrade() -> None:
    # The backfilled PM profiles are kept: projects may already point at them.
    if "must_change_password" in _columns("user_account"):
        op.drop_column("user_account", "must_change_password")

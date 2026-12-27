"""create login attempts

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-27 15:11:17.423724
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | Sequence[str] | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "login_attempts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_login_attempt_created_at", "login_attempts", ["created_at"], unique=False
    )
    op.create_index("ix_login_attempt_email", "login_attempts", ["email"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_login_attempt_email", table_name="login_attempts")
    op.drop_index("ix_login_attempt_created_at", table_name="login_attempts")
    op.drop_table("login_attempts")

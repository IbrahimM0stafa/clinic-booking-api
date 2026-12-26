"""link doctors and bookings to accounts

Old doctors and bookings have no account to link to. If any exist, PostgreSQL refuses
the required columns, the migration stops, and nothing is changed or lost.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-26
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | Sequence[str] | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "doctors",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
    )
    op.create_unique_constraint("uq_doctor_user", "doctors", ["user_id"])

    op.add_column(
        "bookings",
        sa.Column(
            "patient_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False
        ),
    )
    op.drop_column("bookings", "patient_name")
    op.drop_column("bookings", "patient_phone")


def downgrade() -> None:
    op.add_column(
        "bookings", sa.Column("patient_name", sa.String(length=100), nullable=False)
    )
    op.add_column(
        "bookings", sa.Column("patient_phone", sa.String(length=20), nullable=False)
    )
    op.drop_column("bookings", "patient_id")
    op.drop_column("doctors", "user_id")

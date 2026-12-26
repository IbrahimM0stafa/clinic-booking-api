"""create clinics

Written by hand, because existing doctors need a clinic before the column can be
required, and autogenerate does not detect check constraints.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-26
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "clinics",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("timezone", sa.String(length=50), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    # Staff belong to one clinic. Patients and platform owners belong to none.
    op.add_column(
        "users", sa.Column("clinic_id", sa.Integer(), sa.ForeignKey("clinics.id"))
    )
    op.create_check_constraint(
        "ck_user_clinic_matches_role",
        "users",
        "(role IN ('admin', 'doctor')) = (clinic_id IS NOT NULL)",
    )

    # Add the column as optional, give existing doctors a clinic, then require it.
    op.add_column(
        "doctors", sa.Column("clinic_id", sa.Integer(), sa.ForeignKey("clinics.id"))
    )
    op.execute(
        """
        INSERT INTO clinics (name, timezone)
        SELECT 'First clinic', 'Africa/Cairo' WHERE EXISTS (SELECT 1 FROM doctors)
        """
    )
    op.execute("UPDATE doctors SET clinic_id = (SELECT id FROM clinics)")
    op.alter_column("doctors", "clinic_id", nullable=False)


def downgrade() -> None:
    op.drop_column("doctors", "clinic_id")
    op.drop_constraint("ck_user_clinic_matches_role", "users")
    op.drop_column("users", "clinic_id")
    op.drop_table("clinics")

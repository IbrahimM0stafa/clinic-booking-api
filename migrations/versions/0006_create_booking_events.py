"""create booking events

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-26 12:39:14.635183
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | Sequence[str] | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "booking_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("booking_id", sa.Integer(), nullable=False),
        sa.Column("type", sa.String(length=20), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("slot_id", sa.Integer(), nullable=False),
        sa.Column("old_slot_id", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["booking_id"],
            ["bookings.id"],
        ),
        sa.ForeignKeyConstraint(
            ["old_slot_id"], ["slots.id"], name="booking_events_old_slot_id_fkey"
        ),
        sa.ForeignKeyConstraint(
            ["slot_id"], ["slots.id"], name="booking_events_slot_id_fkey"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_booking_events_booking_id"),
        "booking_events",
        ["booking_id"],
        unique=False,
    )
    # Start the history of existing bookings. When a cancelled one was cancelled was
    # never recorded, so its history only shows that it was booked.
    op.execute(
        """
        INSERT INTO booking_events (booking_id, type, user_id, slot_id, created_at)
        SELECT id, 'booked', patient_id, slot_id, created_at FROM bookings ORDER BY id
        """
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_booking_events_booking_id"), table_name="booking_events")
    op.drop_table("booking_events")

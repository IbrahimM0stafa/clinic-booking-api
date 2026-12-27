"""create notifications

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-27 06:13:51.652545
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | Sequence[str] | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("booking_id", sa.Integer(), nullable=False),
        sa.Column("send_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["booking_id"],
            ["bookings.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("booking_id", name="uq_notification_booking"),
    )
    op.create_index(
        "ix_notification_unsent",
        "notifications",
        ["send_at"],
        unique=False,
        postgresql_where=sa.text("sent_at IS NULL"),
    )
    # Plan reminders for existing bookings that are more than 24 hours ahead.
    op.execute(
        """
        INSERT INTO notifications (booking_id, send_at)
        SELECT bookings.id, slots.starts_at - INTERVAL '24 hours'
        FROM bookings JOIN slots ON slots.id = bookings.slot_id
        WHERE bookings.status = 'booked'
          AND slots.starts_at - INTERVAL '24 hours' > now()
        """
    )


def downgrade() -> None:
    op.drop_index(
        "ix_notification_unsent",
        table_name="notifications",
        postgresql_where=sa.text("sent_at IS NULL"),
    )
    op.drop_table("notifications")

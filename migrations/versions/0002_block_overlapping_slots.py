"""block overlapping slots

Written by hand, because autogenerate does not detect exclusion constraints.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-26
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # A gist index handles time ranges. This extension, which ships with PostgreSQL,
    # lets the same index also compare plain numbers such as doctor_id.
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.execute(
        """
        ALTER TABLE slots ADD CONSTRAINT ex_slot_no_overlap
        EXCLUDE USING gist (
            doctor_id WITH =,
            tstzrange(starts_at, ends_at) WITH &&
        )
        """
    )


def downgrade() -> None:
    op.drop_constraint("ex_slot_no_overlap", "slots")
    op.execute("DROP EXTENSION btree_gist")

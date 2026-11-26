"""Enforce one Calendar job per durable order.

Revision ID: 0004
Revises: 0003
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_index("ix_calendar_jobs_order_id", table_name="calendar_jobs")
    op.create_unique_constraint(
        "uq_calendar_jobs_order_id", "calendar_jobs", ["order_id"]
    )


def downgrade() -> None:
    op.drop_constraint("uq_calendar_jobs_order_id", "calendar_jobs", type_="unique")
    op.create_index(
        "ix_calendar_jobs_order_id", "calendar_jobs", ["order_id"], unique=False
    )

"""Add shared LLM budget reservations and request rate windows.

Revision ID: 20261223_0003
Revises: 20261222_0002
"""

import sqlalchemy as sa

from alembic import op

revision = "20261223_0003"
down_revision = "20261222_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "llm_daily_budgets",
        sa.Column("day_utc", sa.String(10), primary_key=True),
        sa.Column("reserved_usd", sa.Numeric(12, 6), nullable=False, server_default="0"),
        sa.Column("spent_usd", sa.Numeric(12, 6), nullable=False, server_default="0"),
        sa.CheckConstraint(
            "reserved_usd >= 0 AND spent_usd >= 0", name="ck_llm_budget_nonnegative"
        ),
        sa.CheckConstraint("reserved_usd + spent_usd <= 5", name="ck_llm_budget_daily_cap"),
    )
    op.create_table(
        "llm_reservations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("day_utc", sa.String(10), nullable=False),
        sa.Column("reserved_usd", sa.Numeric(12, 6), nullable=False),
        sa.Column("actual_usd", sa.Numeric(12, 6), nullable=True),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("reserved_usd >= 0", name="ck_llm_reservation_nonnegative"),
    )
    op.create_index("ix_llm_reservations_day_utc", "llm_reservations", ["day_utc"])
    op.create_table(
        "rate_limit_windows",
        sa.Column("key_hash", sa.String(64), primary_key=True),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("request_count", sa.Integer(), nullable=False),
        sa.CheckConstraint("request_count > 0", name="ck_rate_limit_positive_count"),
    )


def downgrade() -> None:
    op.drop_table("rate_limit_windows")
    op.drop_index("ix_llm_reservations_day_utc", table_name="llm_reservations")
    op.drop_table("llm_reservations")
    op.drop_table("llm_daily_budgets")

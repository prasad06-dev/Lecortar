"""Add ordered workload groups without changing existing workload records.

Revision ID: 20261224_0004
Revises: 20261223_0003
"""

import sqlalchemy as sa

from alembic import op

revision = "20261224_0004"
down_revision = "20261223_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "workload_groups",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
    )
    op.create_table(
        "workload_lines",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("group_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("workload_data", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["group_id"], ["workload_groups.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("group_id", "position", name="uq_workload_lines_group_position"),
    )
    op.create_index("ix_workload_lines_group_id", "workload_lines", ["group_id"])


def downgrade() -> None:
    op.drop_index("ix_workload_lines_group_id", table_name="workload_lines")
    op.drop_table("workload_lines")
    op.drop_table("workload_groups")

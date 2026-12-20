"""Create workload and immutable calculation snapshot tables.

Revision ID: 20261220_0001
"""

import sqlalchemy as sa

from alembic import op

revision = "20261220_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "workloads",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("provider_id", sa.String(40), nullable=False),
        sa.Column("model_id", sa.String(100), nullable=False),
        sa.Column("workload_data", sa.JSON(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("length(trim(name)) > 0", name="ck_workloads_name_not_blank"),
    )
    op.create_index("ix_workloads_provider_model", "workloads", ["provider_id", "model_id"])
    op.create_table(
        "cost_calculations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "workload_id",
            sa.Integer(),
            sa.ForeignKey("workloads.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("catalog_version", sa.String(80), nullable=False),
        sa.Column("pricing_version", sa.String(100), nullable=False),
        sa.Column("workload_snapshot", sa.JSON(), nullable=False),
        sa.Column("pricing_snapshot", sa.JSON(), nullable=False),
        sa.Column("result_snapshot", sa.JSON(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index(
        "ix_cost_calculations_workload_created", "cost_calculations", ["workload_id", "created_at"]
    )


def downgrade() -> None:
    op.drop_index("ix_cost_calculations_workload_created", table_name="cost_calculations")
    op.drop_table("cost_calculations")
    op.drop_index("ix_workloads_provider_model", table_name="workloads")
    op.drop_table("workloads")

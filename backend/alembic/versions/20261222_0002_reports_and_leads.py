"""Add immutable shared report snapshots and private lead contacts.

Revision ID: 20261222_0002
Revises: 20261220_0001
"""

import sqlalchemy as sa

from alembic import op

revision = "20261222_0002"
down_revision = "20261220_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "reports",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("management_token_hash", sa.String(64), nullable=False),
        sa.Column("report_data", sa.JSON(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("length(token_hash) = 64", name="ck_reports_token_hash_length"),
        sa.CheckConstraint(
            "length(management_token_hash) = 64", name="ck_reports_management_hash_length"
        ),
        sa.UniqueConstraint("token_hash", name="uq_reports_token_hash"),
    )
    op.create_table(
        "leads",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("report_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("company", sa.String(160), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("length(trim(name)) > 0", name="ck_leads_name_not_blank"),
        sa.CheckConstraint("length(trim(email)) > 2", name="ck_leads_email_not_blank"),
        sa.ForeignKeyConstraint(["report_id"], ["reports.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_leads_report_id", "leads", ["report_id"])


def downgrade() -> None:
    op.drop_index("ix_leads_report_id", table_name="leads")
    op.drop_table("leads")
    op.drop_table("reports")

"""Add account and secure session foundations without rewriting existing data.

Revision ID: 20261225_0006
Revises: 20261224_0005
"""

import sqlalchemy as sa

from alembic import op

revision = "20261225_0006"
down_revision = "20261224_0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "organizations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(160), nullable=False),
    )
    op.create_table(
        "account_users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(254), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(256), nullable=False),
        sa.Column("account_type", sa.String(20), nullable=False),
        sa.Column(
            "organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="SET NULL")
        ),
        sa.Column("email_verified_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "account_type IN ('individual', 'business')", name="ck_account_users_type"
        ),
    )
    op.create_index("ix_account_users_email", "account_users", ["email"], unique=True)
    op.create_table(
        "account_sessions",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("account_users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_account_sessions_user_id", "account_sessions", ["user_id"])
    op.create_table(
        "account_challenges",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("account_users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("purpose", sa.String(24), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "purpose IN ('verify_email', 'reset_password')", name="ck_account_challenge_purpose"
        ),
    )
    op.create_index("ix_account_challenges_user_id", "account_challenges", ["user_id"])
    for table in ("workloads", "workload_groups", "cost_calculations", "reports"):
        op.add_column(table, sa.Column("owner_user_id", sa.Integer(), nullable=True))
        op.create_foreign_key(
            f"fk_{table}_owner_user_id_account_users",
            table,
            "account_users",
            ["owner_user_id"],
            ["id"],
            ondelete="SET NULL",
        )
        op.create_index(f"ix_{table}_owner_user_id", table, ["owner_user_id"])
        op.add_column(table, sa.Column("owner_organization_id", sa.Integer(), nullable=True))
        op.create_foreign_key(
            f"fk_{table}_owner_organization_id_organizations",
            table,
            "organizations",
            ["owner_organization_id"],
            ["id"],
            ondelete="SET NULL",
        )
        op.create_index(f"ix_{table}_owner_organization_id", table, ["owner_organization_id"])


def downgrade() -> None:
    for table in ("reports", "cost_calculations", "workload_groups", "workloads"):
        op.drop_index(f"ix_{table}_owner_organization_id", table_name=table)
        op.drop_constraint(
            f"fk_{table}_owner_organization_id_organizations", table, type_="foreignkey"
        )
        op.drop_column(table, "owner_organization_id")
        op.drop_index(f"ix_{table}_owner_user_id", table_name=table)
        op.drop_constraint(f"fk_{table}_owner_user_id_account_users", table, type_="foreignkey")
        op.drop_column(table, "owner_user_id")
    op.drop_index("ix_account_challenges_user_id", table_name="account_challenges")
    op.drop_table("account_challenges")
    op.drop_index("ix_account_sessions_user_id", table_name="account_sessions")
    op.drop_table("account_sessions")
    op.drop_index("ix_account_users_email", table_name="account_users")
    op.drop_table("account_users")
    op.drop_table("organizations")

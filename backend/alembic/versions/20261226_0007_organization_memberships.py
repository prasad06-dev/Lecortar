"""Add organization membership roles and secure invitations.

Revision ID: 20261226_0007
Revises: 20261225_0006
"""

import sqlalchemy as sa

from alembic import op

revision = "20261226_0007"
down_revision = "20261225_0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "organization_memberships",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "organization_id",
            sa.Integer(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("account_users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("role IN ('owner', 'admin', 'member')", name="ck_org_membership_role"),
    )
    op.create_index(
        "uq_org_membership_org_user",
        "organization_memberships",
        ["organization_id", "user_id"],
        unique=True,
    )
    op.create_table(
        "organization_invitations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "organization_id",
            sa.Integer(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("invited_email", sa.String(254), nullable=False),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column(
            "invited_by_user_id",
            sa.Integer(),
            sa.ForeignKey("account_users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True)),
        sa.Column("rejected_at", sa.DateTime(timezone=True)),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("role IN ('admin', 'member')", name="ck_org_invitation_role"),
    )
    op.create_index(
        "ix_org_invitations_org_email",
        "organization_invitations",
        ["organization_id", "invited_email"],
    )
    op.execute(
        "INSERT INTO organization_memberships (organization_id, user_id, role) "
        "SELECT organization_id, id, 'owner' FROM account_users "
        "WHERE account_type = 'business' AND organization_id IS NOT NULL"
    )


def downgrade() -> None:
    op.drop_index("ix_org_invitations_org_email", table_name="organization_invitations")
    op.drop_table("organization_invitations")
    op.drop_index("uq_org_membership_org_user", table_name="organization_memberships")
    op.drop_table("organization_memberships")

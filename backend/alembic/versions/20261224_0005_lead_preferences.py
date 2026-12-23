"""Store optional lead qualification and price-drop preferences.

Revision ID: 20261224_0005
Revises: 20261224_0004
"""

import sqlalchemy as sa

from alembic import op

revision = "20261224_0005"
down_revision = "20261224_0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("leads", sa.Column("role", sa.String(120), nullable=True))
    op.add_column("leads", sa.Column("spend_band", sa.String(40), nullable=True))
    op.add_column(
        "leads",
        sa.Column("price_drop_signup", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_column("leads", "price_drop_signup")
    op.drop_column("leads", "spend_band")
    op.drop_column("leads", "role")

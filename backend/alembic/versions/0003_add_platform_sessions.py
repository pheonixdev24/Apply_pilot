"""add platform_sessions table and linkedin/naukri toggles on bot_settings

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-14 10:45:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("bot_settings", schema=None) as batch_op:
        batch_op.add_column(sa.Column("enable_linkedin", sa.Boolean(), nullable=False, server_default=sa.true()))
        batch_op.add_column(sa.Column("enable_naukri", sa.Boolean(), nullable=False, server_default=sa.true()))

    op.create_table(
        "platform_sessions",
        sa.Column("platform", sa.String(length=30), nullable=False),
        sa.Column("connected", sa.Boolean(), nullable=False),
        sa.Column("status_note", sa.String(length=300), nullable=False),
        sa.Column("connected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("platform"),
    )


def downgrade() -> None:
    op.drop_table("platform_sessions")
    with op.batch_alter_table("bot_settings", schema=None) as batch_op:
        batch_op.drop_column("enable_naukri")
        batch_op.drop_column("enable_linkedin")

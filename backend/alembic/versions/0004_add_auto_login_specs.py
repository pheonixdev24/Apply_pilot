"""add auto-login and linkedin/naukri specification columns on bot_settings

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-14 11:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("bot_settings", schema=None) as batch_op:
        batch_op.add_column(sa.Column("auto_verify_sessions", sa.Boolean(), nullable=False, server_default=sa.true()))
        batch_op.add_column(sa.Column("linkedin_easy_apply_only", sa.Boolean(), nullable=False, server_default=sa.true()))
        batch_op.add_column(sa.Column("auto_pause_on_gate", sa.Boolean(), nullable=False, server_default=sa.true()))


def downgrade() -> None:
    with op.batch_alter_table("bot_settings", schema=None) as batch_op:
        batch_op.drop_column("auto_pause_on_gate")
        batch_op.drop_column("linkedin_easy_apply_only")
        batch_op.drop_column("auto_verify_sessions")

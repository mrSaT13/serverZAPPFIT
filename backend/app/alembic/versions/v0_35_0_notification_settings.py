"""Per-user notification category settings.

Revision ID: a3b4c5d6e7f8
Revises: f2a3b4c5d6e7
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a3b4c5d6e7f8"
down_revision: str | None = "f2a3b4c5d6e7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "users_notification_settings",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("social_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("training_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("gear_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("service_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("security_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_index(
        op.f("ix_users_notification_settings_user_id"),
        "users_notification_settings",
        ["user_id"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_users_notification_settings_user_id"),
        table_name="users_notification_settings",
    )
    op.drop_table("users_notification_settings")

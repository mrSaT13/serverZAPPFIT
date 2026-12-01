"""Encrypted mobile backup blob (one per user).

The payload is produced and encrypted on the mobile device; this table
only stores the opaque ciphertext. Needed for a clean upgrade when the
Android package name changes from ``com.dev.endurain`` to
``com.dev.zapfit``.

Revision ID: e1f2a3b4c5d6
Revises: d0e1f2a3b4c5
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e1f2a3b4c5d6"
down_revision: str | None = "d0e1f2a3b4c5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "user_mobile_backups",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("schema_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("ciphertext", sa.Text(), nullable=False),
        sa.Column("algorithm", sa.String(length=40), nullable=False, server_default="AES-256-GCM+PBKDF2-SHA256"),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index(op.f("ix_user_mobile_backups_user_id"), "user_mobile_backups", ["user_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_user_mobile_backups_user_id"), table_name="user_mobile_backups")
    op.drop_table("user_mobile_backups")

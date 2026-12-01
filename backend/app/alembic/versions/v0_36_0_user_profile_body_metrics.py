"""Add user profile body metrics and health fields.

Revision ID: b4c5d6e7f8a9
Revises: a3b4c5d6e7f8
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b4c5d6e7f8a9"
down_revision: str | None = "a3b4c5d6e7f8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("weight", sa.Float(), nullable=True))
    op.add_column("users", sa.Column("resting_heart_rate", sa.Integer(), nullable=True))
    op.add_column("users", sa.Column("ftp", sa.Integer(), nullable=True))
    op.add_column("users", sa.Column("vo2max", sa.Float(), nullable=True))
    op.add_column("users", sa.Column("waist_cm", sa.Float(), nullable=True))
    op.add_column("users", sa.Column("hip_cm", sa.Float(), nullable=True))
    op.add_column("users", sa.Column("neck_cm", sa.Float(), nullable=True))
    op.add_column("users", sa.Column("systolic_bp", sa.Integer(), nullable=True))
    op.add_column("users", sa.Column("diastolic_bp", sa.Integer(), nullable=True))
    op.add_column("users", sa.Column("hrv_rmssd", sa.Float(), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "hrv_rmssd")
    op.drop_column("users", "diastolic_bp")
    op.drop_column("users", "systolic_bp")
    op.drop_column("users", "neck_cm")
    op.drop_column("users", "hip_cm")
    op.drop_column("users", "waist_cm")
    op.drop_column("users", "vo2max")
    op.drop_column("users", "ftp")
    op.drop_column("users", "resting_heart_rate")
    op.drop_column("users", "weight")

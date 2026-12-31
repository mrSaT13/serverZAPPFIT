"""Add coach recommendations, feedback and guided session tables.

Revision ID: d8f9a0b1c2d3
Revises: b4c5d6e7f8a9
Create Date: 2026-12-31

The coach module adds:
- coach_recommendations: daily/workout/nutrition payloads shown to clients,
- coach_feedback: explicit/implicit outcomes (future ML training signal),
- coach_guided_sessions: resumable step-by-step strength workout runtime,
- coach_activity_sessions: resumable indoor-activity timer (bike/treadmill/...).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d8f9a0b1c2d3"
down_revision: str | None = "b4c5d6e7f8a9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "coach_recommendations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("kind", sa.String(length=30), nullable=False),
        sa.Column("action", sa.String(length=40), nullable=True),
        sa.Column("title", sa.String(length=250), nullable=True),
        sa.Column("speech", sa.Text(), nullable=True),
        sa.Column("payload", sa.JSON(), nullable=True),
        sa.Column("score_raw", sa.Float(), nullable=True),
        sa.Column("score_breakdown", sa.JSON(), nullable=True),
        sa.Column("context", sa.JSON(), nullable=True),
        sa.Column("model_version", sa.String(length=40), nullable=False),
        *_timestamps(),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_coach_recommendations_user_id", "coach_recommendations", ["user_id"])
    op.create_index("ix_coach_recommendations_date", "coach_recommendations", ["date"])
    op.create_index("ix_coach_recommendations_kind", "coach_recommendations", ["kind"])

    op.create_table(
        "coach_feedback",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("recommendation_id", sa.Integer(), nullable=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("client", sa.String(length=30), nullable=False),
        sa.Column("event", sa.String(length=40), nullable=False),
        sa.Column("kind", sa.String(length=40), nullable=True),
        sa.Column("rating", sa.Integer(), nullable=True),
        sa.Column("payload", sa.JSON(), nullable=True),
        sa.Column("context", sa.JSON(), nullable=True),
        sa.Column("client_event_id", sa.String(length=80), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["recommendation_id"], ["coach_recommendations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "client_event_id", name="uq_coach_feedback_client_event"),
    )
    op.create_index("ix_coach_feedback_recommendation_id", "coach_feedback", ["recommendation_id"])
    op.create_index("ix_coach_feedback_user_id", "coach_feedback", ["user_id"])
    op.create_index("ix_coach_feedback_event", "coach_feedback", ["event"])
    op.create_index("ix_coach_feedback_kind", "coach_feedback", ["kind"])

    op.create_table(
        "coach_guided_sessions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("workout_session_id", sa.Integer(), nullable=True),
        sa.Column("plan_id", sa.Integer(), nullable=True),
        sa.Column("schedule_id", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("day_label", sa.String(length=100), nullable=True),
        sa.Column("exercises_count", sa.Integer(), nullable=False),
        sa.Column("current_index", sa.Integer(), nullable=False),
        sa.Column("current_set_no", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_resumed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("step_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_set_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("paused_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("pause_total_sec", sa.Integer(), nullable=False),
        sa.Column("step_pause_total_sec", sa.Integer(), nullable=False),
        sa.Column("state", sa.JSON(), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workout_session_id"], ["workout_sessions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["plan_id"], ["workout_plans.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["schedule_id"], ["workout_schedule.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_coach_guided_sessions_user_id", "coach_guided_sessions", ["user_id"])
    op.create_index("ix_coach_guided_sessions_workout_session_id", "coach_guided_sessions", ["workout_session_id"])
    op.create_index("ix_coach_guided_sessions_plan_id", "coach_guided_sessions", ["plan_id"])
    op.create_index("ix_coach_guided_sessions_status", "coach_guided_sessions", ["status"])

    op.create_table(
        "coach_activity_sessions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("activity_type", sa.String(length=40), nullable=False),
        sa.Column("activity_type_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_resumed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("paused_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("pause_total_sec", sa.Integer(), nullable=False),
        sa.Column("target_duration_sec", sa.Integer(), nullable=True),
        sa.Column("intervals", sa.JSON(), nullable=True),
        sa.Column("current_interval_index", sa.Integer(), nullable=False),
        sa.Column("interval_anchor_sec", sa.Integer(), nullable=False),
        sa.Column("metrics", sa.JSON(), nullable=True),
        sa.Column("laps", sa.JSON(), nullable=True),
        sa.Column("activity_id", sa.Integer(), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["activity_id"], ["activities.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_coach_activity_sessions_user_id", "coach_activity_sessions", ["user_id"])
    op.create_index("ix_coach_activity_sessions_status", "coach_activity_sessions", ["status"])
    op.create_index("ix_coach_activity_sessions_activity_id", "coach_activity_sessions", ["activity_id"])


def downgrade() -> None:
    op.drop_index("ix_coach_activity_sessions_activity_id", table_name="coach_activity_sessions")
    op.drop_index("ix_coach_activity_sessions_status", table_name="coach_activity_sessions")
    op.drop_index("ix_coach_activity_sessions_user_id", table_name="coach_activity_sessions")
    op.drop_table("coach_activity_sessions")

    op.drop_index("ix_coach_guided_sessions_status", table_name="coach_guided_sessions")
    op.drop_index("ix_coach_guided_sessions_plan_id", table_name="coach_guided_sessions")
    op.drop_index("ix_coach_guided_sessions_workout_session_id", table_name="coach_guided_sessions")
    op.drop_index("ix_coach_guided_sessions_user_id", table_name="coach_guided_sessions")
    op.drop_table("coach_guided_sessions")

    op.drop_index("ix_coach_feedback_kind", table_name="coach_feedback")
    op.drop_index("ix_coach_feedback_event", table_name="coach_feedback")
    op.drop_index("ix_coach_feedback_user_id", table_name="coach_feedback")
    op.drop_index("ix_coach_feedback_recommendation_id", table_name="coach_feedback")
    op.drop_table("coach_feedback")

    op.drop_index("ix_coach_recommendations_kind", table_name="coach_recommendations")
    op.drop_index("ix_coach_recommendations_date", table_name="coach_recommendations")
    op.drop_index("ix_coach_recommendations_user_id", table_name="coach_recommendations")
    op.drop_table("coach_recommendations")

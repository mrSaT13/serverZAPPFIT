"""Coach ORM models: generated recommendations, feedback and guided sessions.

The recommendation row stores the exact payload the client received plus the
score breakdown, so feedback rows can later become labelled training pairs
(the same pattern as ``rec_feedback`` in KumaFlow Brain). Guided sessions are
the resumable runtime behind the voice-speaker skill and live workout UI; the
actual sets still land in the existing ``workout_sessions`` / ``workout_sets``
tables so progress stats keep working unchanged.
"""

from datetime import date as date_type
from datetime import datetime as datetime_type

from sqlalchemy import (
    JSON,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from core.database import Base


class CoachRecommendation(Base):
    """One generated coach payload (daily brief, workout or nutrition card)."""

    __tablename__ = "coach_recommendations"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    # Day this recommendation is for (UTC date the server generated it on).
    date: Mapped[date_type] = mapped_column(Date, nullable=False, index=True)
    # today | workout | nutrition | insight
    kind: Mapped[str] = mapped_column(String(30), nullable=False, default="today", index=True)
    action: Mapped[str | None] = mapped_column(String(40), nullable=True)
    title: Mapped[str | None] = mapped_column(String(250), nullable=True)
    speech: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Full wire payload returned to the client (schema versioned by `model`).
    payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    score_raw: Mapped[float | None] = mapped_column(Float, nullable=True)
    score_breakdown: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    context: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    model_version: Mapped[str] = mapped_column(String(40), nullable=False, default="rules-v1")
    created_at: Mapped[datetime_type] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime_type] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class CoachFeedback(Base):
    """Explicit/implicit outcome of a recommendation (the ML training signal)."""

    __tablename__ = "coach_feedback"
    __table_args__ = (
        # Offline clients retry events; a client-generated id makes retries
        # idempotent. Postgres treats NULLs as distinct, so events without an
        # id are still allowed to repeat.
        UniqueConstraint("user_id", "client_event_id", name="uq_coach_feedback_client_event"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    recommendation_id: Mapped[int | None] = mapped_column(
        ForeignKey("coach_recommendations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    client: Mapped[str] = mapped_column(String(30), nullable=False, default="api")
    event: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    kind: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    context: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    client_event_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    occurred_at: Mapped[datetime_type | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime_type] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class CoachGuidedSession(Base):
    """Resumable state of a step-by-step guided workout (speaker/live UI)."""

    __tablename__ = "coach_guided_sessions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    workout_session_id: Mapped[int | None] = mapped_column(
        ForeignKey("workout_sessions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    plan_id: Mapped[int | None] = mapped_column(
        ForeignKey("workout_plans.id", ondelete="SET NULL"), nullable=True, index=True
    )
    schedule_id: Mapped[int | None] = mapped_column(
        ForeignKey("workout_schedule.id", ondelete="SET NULL"), nullable=True
    )
    # active | paused | finished | abandoned
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active", index=True)
    day_label: Mapped[str | None] = mapped_column(String(100), nullable=True)
    exercises_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    current_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    current_set_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    started_at: Mapped[datetime_type] = mapped_column(DateTime(timezone=True), nullable=False)
    last_resumed_at: Mapped[datetime_type] = mapped_column(DateTime(timezone=True), nullable=False)
    # When the current exercise step became active (reset on next/previous).
    step_started_at: Mapped[datetime_type | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Anchor of the most recent logged set; drives the rest countdown.
    last_set_at: Mapped[datetime_type | None] = mapped_column(DateTime(timezone=True), nullable=True)
    paused_at: Mapped[datetime_type | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Accumulated paused seconds from completed pause/resume cycles.
    pause_total_sec: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Paused seconds accumulated within the current exercise step (reset on
    # step navigation), so step_elapsed excludes pauses too.
    step_pause_total_sec: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Free-form runtime state (completed positions, last cues, device slot...).
    state: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    finished_at: Mapped[datetime_type | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime_type] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime_type] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class CoachActivitySession(Base):
    """Resumable timer for guided indoor activities (bike/treadmill/rower).

    Unlike strength sessions there are no exercises/sets: the runtime tracks
    active elapsed time, optional structured intervals and optional metrics,
    then writes a normal ``activities`` row on finish so PMC/stats/feed work.
    """

    __tablename__ = "coach_activity_sessions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    # Stable coach code (indoor_cycling, treadmill_running, ...).
    activity_type: Mapped[str] = mapped_column(String(40), nullable=False)
    # Numeric Endurain activity_type written to activities on finish.
    activity_type_id: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active", index=True)
    started_at: Mapped[datetime_type] = mapped_column(DateTime(timezone=True), nullable=False)
    last_resumed_at: Mapped[datetime_type] = mapped_column(DateTime(timezone=True), nullable=False)
    paused_at: Mapped[datetime_type | None] = mapped_column(DateTime(timezone=True), nullable=True)
    pause_total_sec: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    target_duration_sec: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Structured intervals: [{name, duration_sec, intensity, targets...}].
    intervals: Mapped[list | None] = mapped_column(JSON, nullable=True)
    current_interval_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Active-elapsed anchor of the current interval (pause-safe).
    interval_anchor_sec: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    metrics: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    laps: Mapped[list | None] = mapped_column(JSON, nullable=True)
    activity_id: Mapped[int | None] = mapped_column(
        ForeignKey("activities.id", ondelete="SET NULL"), nullable=True, index=True
    )
    finished_at: Mapped[datetime_type | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime_type] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime_type] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

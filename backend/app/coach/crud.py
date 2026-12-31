"""Persistence for coach recommendations and feedback events."""

from __future__ import annotations

from datetime import UTC, datetime
from datetime import date as date_type
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

import core.decorators as core_decorators
from coach import models as coach_models
from coach import schemas as coach_schemas


@core_decorators.handle_db_errors
def upsert_daily_recommendation(
    db: Session,
    *,
    user_id: int,
    day: date_type,
    kind: str,
    action: str | None,
    title: str | None,
    speech: str | None,
    payload: dict[str, Any] | None,
    score_raw: float | None = None,
    score_breakdown: dict[str, Any] | None = None,
    context: dict[str, Any] | None = None,
    model_version: str = "rules-v1",
) -> coach_models.CoachRecommendation:
    """One row per (user, day, kind): refresh the payload instead of spamming."""
    existing = db.scalars(
        select(coach_models.CoachRecommendation)
        .where(
            coach_models.CoachRecommendation.user_id == user_id,
            coach_models.CoachRecommendation.date == day,
            coach_models.CoachRecommendation.kind == kind,
        )
        .order_by(coach_models.CoachRecommendation.id.desc())
    ).first()

    if existing is None:
        existing = coach_models.CoachRecommendation(
            user_id=user_id,
            date=day,
            kind=kind,
            model_version=model_version,
        )
        db.add(existing)

    existing.action = action
    existing.title = title
    existing.speech = speech
    existing.payload = payload
    existing.score_raw = score_raw
    existing.score_breakdown = score_breakdown
    existing.context = context
    existing.model_version = model_version
    db.commit()
    db.refresh(existing)
    return existing


@core_decorators.handle_db_errors
def get_recommendation(db: Session, user_id: int, recommendation_id: int) -> coach_models.CoachRecommendation | None:
    return db.scalars(
        select(coach_models.CoachRecommendation).where(
            coach_models.CoachRecommendation.id == recommendation_id,
            coach_models.CoachRecommendation.user_id == user_id,
        )
    ).first()


@core_decorators.handle_db_errors
def add_feedback(db: Session, user_id: int, data: coach_schemas.FeedbackIn) -> tuple[coach_models.CoachFeedback, bool]:
    """Insert one feedback event.

    Returns ``(row, duplicated)``. A repeated ``client_event_id`` for the same
    user returns the original row with ``duplicated=True`` so offline retries
    do not create duplicate training pairs.
    """
    if data.client_event_id:
        duplicate = db.scalars(
            select(coach_models.CoachFeedback).where(
                coach_models.CoachFeedback.user_id == user_id,
                coach_models.CoachFeedback.client_event_id == data.client_event_id,
            )
        ).first()
        if duplicate is not None:
            return duplicate, True

    occurred = data.occurred_at
    if occurred is not None and occurred.tzinfo is None:
        occurred = occurred.replace(tzinfo=UTC)

    row = coach_models.CoachFeedback(
        recommendation_id=data.recommendation_id,
        user_id=user_id,
        client=data.client,
        event=data.event,
        kind=data.kind,
        rating=data.rating,
        payload=data.payload,
        context=data.context,
        client_event_id=data.client_event_id,
        occurred_at=occurred or datetime.now(UTC),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row, False

"""Guided indoor-activity timer runtime.

Covers home equipment without GPS (stationary bike, treadmill, rower,
elliptical, jump rope). The skill starts a session, optionally with a target
duration or structured intervals, polls timing/interval state, reports metrics
or laps, and finishes into a normal ``activities`` row — so indoor training
feeds PMC, statistics and the feed exactly like imported activities.

Timing mirrors :mod:`coach.guided`: the server owns ``started_at`` and pause
accounting; interval progress is derived from pause-safe active elapsed time,
so pausing also freezes the interval countdown.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

import activities.activity.models as activity_models
from coach import i18n
from coach import models as coach_models
from coach import schemas as coach_schemas

# coach code -> (Endurain numeric activity_type, localised default name)
ACTIVITY_TYPES: dict[str, tuple[int, dict[str, str]]] = {
    "indoor_cycling": (28, {"ru": "Велотренажёр", "en": "Indoor ride"}),
    "treadmill_running": (40, {"ru": "Беговая дорожка", "en": "Treadmill run"}),
    "indoor_walking": (31, {"ru": "Ходьба в помещении", "en": "Indoor walk"}),
    "rowing": (13, {"ru": "Гребной тренажёр", "en": "Rowing"}),
    "elliptical": (41, {"ru": "Эллиптический тренажёр", "en": "Elliptical"}),
    "stair_stepper": (41, {"ru": "Степпер", "en": "Stair stepper"}),
    "jump_rope": (47, {"ru": "Скакалка", "en": "Jump rope"}),
    "other_indoor": (41, {"ru": "Домашняя кардио-тренировка", "en": "Indoor cardio"}),
}

_ACTIVE = ("active", "paused")


def _now() -> datetime:
    return datetime.now(UTC)


def _utc(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def default_name(code: str, lang: str) -> str:
    entry = ACTIVITY_TYPES.get(code)
    if entry is None:
        return code
    return entry[1].get(lang) or entry[1]["en"]


def _elapsed(row: coach_models.CoachActivitySession, now: datetime | None = None) -> int:
    now = now or _now()
    started = _utc(row.started_at)
    pause_total = int(row.pause_total_sec or 0)
    if row.status == "paused" and row.paused_at is not None:
        active = (_utc(row.paused_at) - started).total_seconds() - pause_total
    else:
        active = (now - started).total_seconds() - pause_total
    return max(0, int(active))


def get_session(db: Session, user_id: int, session_id: int) -> coach_models.CoachActivitySession:
    row = db.scalars(
        select(coach_models.CoachActivitySession).where(
            coach_models.CoachActivitySession.id == session_id,
            coach_models.CoachActivitySession.user_id == user_id,
        )
    ).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Activity session not found")
    return row


def get_active(db: Session, user_id: int) -> coach_models.CoachActivitySession | None:
    return db.scalars(
        select(coach_models.CoachActivitySession)
        .where(
            coach_models.CoachActivitySession.user_id == user_id,
            coach_models.CoachActivitySession.status.in_(_ACTIVE),
        )
        .order_by(coach_models.CoachActivitySession.id.desc())
    ).first()


def _interval_state(
    row: coach_models.CoachActivitySession, elapsed: int
) -> tuple[int, int, coach_schemas.ActivityInterval | None, int | None]:
    """Return (index, interval_elapsed, interval, interval_remaining)."""
    raw = row.intervals or []
    intervals = [coach_schemas.ActivityInterval(**item) for item in raw] if raw else []
    if not intervals:
        return 0, 0, None, None
    index = min(max(row.current_interval_index, 0), len(intervals) - 1)
    interval = intervals[index]
    interval_elapsed = max(0, elapsed - int(row.interval_anchor_sec or 0))
    remaining = max(0, interval.duration_sec - interval_elapsed)
    return index, interval_elapsed, interval, remaining


def build_state(
    db: Session,
    row: coach_models.CoachActivitySession,
    lang: str,
    *,
    speech_override: str | None = None,
) -> coach_schemas.GuidedActivityState:
    now = _now()
    elapsed = _elapsed(row, now)
    index, interval_elapsed, interval, interval_remaining = _interval_state(row, elapsed)
    target = row.target_duration_sec
    intervals = [coach_schemas.ActivityInterval(**item) for item in (row.intervals or [])]
    speech = speech_override
    if speech is None:
        if interval is not None and interval.name:
            speech = i18n.t(lang, "act_interval_now", name=interval.name)
        else:
            speech = row.name or default_name(row.activity_type, lang)

    return coach_schemas.GuidedActivityState(
        id=row.id,
        status=row.status,  # type: ignore[arg-type]
        activity_type=row.activity_type,
        name=row.name,
        server_time=now,
        started_at=_utc(row.started_at),
        elapsed_sec=elapsed,
        pause_total_sec=int(row.pause_total_sec or 0),
        target_duration_sec=target,
        remaining_sec=max(0, target - elapsed) if target else None,
        intervals=intervals,
        interval_index=index,
        interval_elapsed_sec=interval_elapsed,
        interval_remaining_sec=interval_remaining,
        current_interval=interval,
        metrics=dict(row.metrics or {}),
        laps=list(row.laps or []),
        activity_id=row.activity_id,
        speech=speech,
        lang=lang,
    )


def start(
    db: Session,
    user: Any,
    payload: coach_schemas.GuidedActivityStartIn,
    lang: str,
) -> coach_schemas.GuidedActivityState:
    if payload.resume_active:
        active = get_active(db, user.id)
        if active is not None:
            return build_state(db, active, lang, speech_override=i18n.t(lang, "act_resumed"))

    type_id, names = ACTIVITY_TYPES.get(payload.activity_type, ACTIVITY_TYPES["other_indoor"])
    name = payload.name or names.get(lang) or names["en"]
    intervals = [iv.model_dump() for iv in payload.intervals] if payload.intervals else None

    now = _now()
    row = coach_models.CoachActivitySession(
        user_id=user.id,
        activity_type=payload.activity_type,
        activity_type_id=type_id,
        name=name,
        status="active",
        started_at=now,
        last_resumed_at=now,
        target_duration_sec=payload.target_duration_sec,
        intervals=intervals,
        current_interval_index=0,
        interval_anchor_sec=0,
        metrics={},
        laps=[],
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    if payload.target_duration_sec:
        detail = i18n.t(lang, "act_target_minutes", minutes=round(payload.target_duration_sec / 60))
    elif intervals:
        total = sum(iv.duration_sec for iv in payload.intervals)
        detail = i18n.t(lang, "act_target_minutes", minutes=round(total / 60))
    else:
        detail = i18n.t(lang, "act_free")
    return build_state(db, row, lang, speech_override=i18n.t(lang, "act_started", name=name, detail=detail))


def add_metric(
    db: Session,
    user: Any,
    session_id: int | None,
    payload: coach_schemas.GuidedActivityMetricIn,
    lang: str,
) -> coach_schemas.GuidedActivityState:
    row = get_session(db, user.id, session_id) if session_id else get_active(db, user.id)
    if row is None:
        raise HTTPException(status_code=404, detail={"code": "no_active_activity", "message": "No active activity"})

    metrics = dict(row.metrics or {})
    for key in ("distance_m", "calories", "avg_hr", "max_hr", "cadence", "power_w"):
        value = getattr(payload, key)
        if value is not None:
            metrics[key] = value
    row.metrics = metrics

    if payload.lap:
        laps = list(row.laps or [])
        laps.append({"at_sec": _elapsed(row), "note": payload.note})
        row.laps = laps
    db.commit()
    db.refresh(row)
    speech = i18n.t(lang, "act_lap") if payload.lap else None
    return build_state(db, row, lang, speech_override=speech)


def control(
    db: Session,
    user: Any,
    session_id: int,
    payload: coach_schemas.GuidedActivityControlIn,
    lang: str,
) -> coach_schemas.GuidedActivityState:
    row = get_session(db, user.id, session_id)
    now = _now()
    elapsed = _elapsed(row, now)
    action = payload.action

    if action == "pause" and row.status == "active":
        row.status = "paused"
        row.paused_at = now
    elif action == "resume" and row.status == "paused":
        if row.paused_at is not None:
            row.pause_total_sec = int(row.pause_total_sec or 0) + int((now - _utc(row.paused_at)).total_seconds())
        row.paused_at = None
        row.status = "active"
        row.last_resumed_at = now
    elif action in ("next_interval", "previous_interval", "repeat_interval") and row.intervals:
        count = len(row.intervals)
        if action == "next_interval":
            row.current_interval_index = min(row.current_interval_index + 1, count - 1)
        elif action == "previous_interval":
            row.current_interval_index = max(row.current_interval_index - 1, 0)
        # repeat keeps the index; all navigation restarts the interval clock.
        row.interval_anchor_sec = elapsed

    db.commit()
    db.refresh(row)
    speech = None
    if action == "pause":
        speech = i18n.t(lang, "act_paused")
    elif action == "resume":
        speech = i18n.t(lang, "act_resumed")
    return build_state(db, row, lang, speech_override=speech)


def finish(
    db: Session,
    user: Any,
    session_id: int,
    payload: coach_schemas.GuidedActivityFinishIn,
    lang: str,
) -> coach_schemas.GuidedActivityFinishResult:
    row = get_session(db, user.id, session_id)
    now = _now()
    elapsed = _elapsed(row, now)
    metrics = dict(row.metrics or {})

    distance = payload.distance_m if payload.distance_m is not None else metrics.get("distance_m")
    calories = payload.calories if payload.calories is not None else metrics.get("calories")
    avg_hr = payload.avg_hr if payload.avg_hr is not None else metrics.get("avg_hr")
    max_hr = payload.max_hr if payload.max_hr is not None else metrics.get("max_hr")
    cadence = payload.avg_cadence if payload.avg_cadence is not None else metrics.get("cadence")
    power = payload.avg_power if payload.avg_power is not None else metrics.get("power_w")

    start = _utc(row.started_at)
    activity = activity_models.Activity(
        user_id=user.id,
        name=row.name,
        description=payload.note,
        distance=round(distance or 0),
        activity_type=row.activity_type_id,
        start_time=start,
        end_time=now,
        created_at=now,
        total_elapsed_time=Decimal(elapsed),
        total_timer_time=Decimal(elapsed),
        calories=round(calories) if calories is not None else None,
        average_hr=int(avg_hr) if avg_hr is not None else None,
        max_hr=int(max_hr) if max_hr is not None else None,
        average_cad=int(cadence) if cadence is not None else None,
        average_power=int(power) if power is not None else None,
        # Endurain stores RPE on a 10-100 scale; voice/clients send 1-10.
        workout_rpe=int(payload.rpe * 10) if payload.rpe is not None else None,
        workout_feeling=payload.feeling,
        import_info={"source": "coach_guided_activity", "guided_activity_id": row.id},
        # Privacy flags are NOT NULL without Python defaults on some columns;
        # coach-created indoor activities are private-by-default on the map.
        is_hidden=False,
        hide_start_time=False,
        hide_location=False,
        hide_map=True,
        hide_hr=False,
        hide_power=False,
        hide_cadence=False,
        hide_elevation=False,
        hide_speed=False,
        hide_pace=False,
        hide_laps=False,
        hide_workout_sets_steps=False,
        hide_gear=False,
    )
    db.add(activity)
    db.flush()  # assign activity.id

    row.activity_id = activity.id
    row.status = "finished"
    row.finished_at = now
    db.commit()
    db.refresh(row)

    speech = i18n.t(lang, "act_finished", duration=i18n.format_duration(elapsed, lang))
    return coach_schemas.GuidedActivityFinishResult(
        guided_activity_id=row.id,
        activity_id=activity.id,
        duration_sec=elapsed,
        distance_m=float(distance) if distance is not None else None,
        calories=round(calories) if calories is not None else None,
        speech=speech,
    )


def abandon(db: Session, user: Any, session_id: int, lang: str) -> coach_schemas.GuidedAck:
    row = get_session(db, user.id, session_id)
    row.status = "abandoned"
    row.finished_at = _now()
    db.commit()
    return coach_schemas.GuidedAck(id=row.id, status="abandoned")

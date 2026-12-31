"""Stateful guided-workout runtime.

A guided session is the resumable backend behind the speaker skill and the
live workout screen: it knows the current exercise/set, elapsed active time,
pause state and the next action. Actual set rows are written to the existing
``workout_sessions`` / ``workout_sets`` tables so every progress statistic and
the mobile/PC clients keep working.

The runtime is intentionally thin: plan/exercise data and progression come from
:mod:`coach.training_engine`, persistence of the pointer row lives here.
"""

from __future__ import annotations

import contextlib
from datetime import UTC, datetime, timedelta
from datetime import date as date_type
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

import workouts.crud as workouts_crud
import workouts.models as workouts_models
import workouts.schema as workouts_schema
from coach import i18n, training_engine
from coach import models as coach_models
from coach import schemas as coach_schemas

_ACTIVE_STATUSES = ("active", "paused")


def _now() -> datetime:
    return datetime.now(UTC)


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def _elapsed_sec(row: coach_models.CoachGuidedSession, now: datetime | None = None) -> int:
    """Active workout seconds: wall time minus completed and current pauses."""
    now = now or _now()
    started = _as_utc(row.started_at)
    pause_total = int(row.pause_total_sec or 0)
    if row.status == "paused" and row.paused_at is not None:
        paused_at = _as_utc(row.paused_at)
        active = (paused_at - started).total_seconds() - pause_total
    else:
        active = (now - started).total_seconds() - pause_total
    return max(0, int(active))


def _step_elapsed_sec(row: coach_models.CoachGuidedSession, now: datetime | None = None) -> int:
    """Active seconds spent on the current exercise step (pauses excluded)."""
    if row.step_started_at is None:
        return 0
    now = now or _now()
    started = _as_utc(row.step_started_at)
    pause_total = int(row.step_pause_total_sec or 0)
    end = _as_utc(row.paused_at) if row.status == "paused" and row.paused_at is not None else now
    return max(0, int((end - started).total_seconds() - pause_total))


def _rest_state(
    row: coach_models.CoachGuidedSession,
    rest_s: int | None,
    now: datetime | None = None,
) -> tuple[int | None, datetime | None, int | None]:
    """Return ``(rest_s, rest_ends_at, rest_remaining_sec)`` from last set."""
    if not rest_s or row.last_set_at is None:
        return rest_s, None, None
    now = now or _now()
    ends = _as_utc(row.last_set_at) + timedelta(seconds=int(rest_s))
    remaining = max(0, int((ends - now).total_seconds()))
    return int(rest_s), ends, remaining


def get_guided(db: Session, user_id: int, guided_id: int) -> coach_models.CoachGuidedSession:
    row = db.scalars(
        select(coach_models.CoachGuidedSession).where(
            coach_models.CoachGuidedSession.id == guided_id,
            coach_models.CoachGuidedSession.user_id == user_id,
        )
    ).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Guided session not found")
    return row


def get_active(db: Session, user_id: int) -> coach_models.CoachGuidedSession | None:
    return db.scalars(
        select(coach_models.CoachGuidedSession)
        .where(
            coach_models.CoachGuidedSession.user_id == user_id,
            coach_models.CoachGuidedSession.status.in_(_ACTIVE_STATUSES),
        )
        .order_by(coach_models.CoachGuidedSession.id.desc())
    ).first()


def _resolve_plan(
    db: Session,
    user_id: int,
    payload: coach_schemas.GuidedStartIn,
    today: date_type,
) -> tuple[workouts_models.WorkoutPlan, workouts_models.WorkoutSchedule | None, str | None]:
    schedule: workouts_models.WorkoutSchedule | None = None
    plan_id = payload.plan_id

    if payload.schedule_id is not None:
        schedule = db.scalars(
            select(workouts_models.WorkoutSchedule).where(
                workouts_models.WorkoutSchedule.id == payload.schedule_id,
                workouts_models.WorkoutSchedule.user_id == user_id,
            )
        ).first()
        if schedule is None:
            raise HTTPException(status_code=404, detail="Schedule entry not found")
        plan_id = schedule.plan_id

    if plan_id is None:
        schedule = training_engine.today_schedule(db, user_id, today)
        if schedule is not None:
            plan_id = schedule.plan_id

    if plan_id is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "no_workout_today", "message": "No workout plan or schedule entry for today"},
        )

    plan = workouts_crud.get_plan(user_id, plan_id, db)
    return plan, schedule, payload.day_label


def _day_exercises(
    db: Session, guided: coach_models.CoachGuidedSession
) -> tuple[workouts_models.WorkoutPlan, list[workouts_models.WorkoutExercise]]:
    plan = workouts_crud.get_plan(guided.user_id, guided.plan_id, db) if guided.plan_id else None
    if plan is None:
        raise HTTPException(status_code=409, detail={"code": "plan_missing", "message": "Workout plan was deleted"})
    label = guided.day_label or None
    label, exercises, _, _ = training_engine.select_day(plan, day_label=label, completed_sessions=0)
    if not exercises:
        raise HTTPException(
            status_code=409, detail={"code": "empty_day", "message": "The selected day has no exercises"}
        )
    return plan, exercises


def _session_sets(db: Session, workout_session_id: int | None) -> list[workouts_models.WorkoutSetLog]:
    if workout_session_id is None:
        return []
    return list(
        db.scalars(
            select(workouts_models.WorkoutSetLog)
            .where(workouts_models.WorkoutSetLog.session_id == workout_session_id)
            .order_by(workouts_models.WorkoutSetLog.id.asc())
        ).all()
    )


def build_state(
    db: Session,
    guided: coach_models.CoachGuidedSession,
    lang: str,
    *,
    speech_override: str | None = None,
) -> coach_schemas.GuidedSessionState:
    _plan, exercises = _day_exercises(db, guided)
    ordered = sorted(exercises, key=lambda e: (e.position, e.id))
    index = min(max(guided.current_index, 0), len(ordered) - 1)
    current_orm = ordered[index]

    catalog = training_engine._catalog_rows(db, ordered)
    current = training_engine.build_exercise(db, guided.user_id, current_orm, catalog, lang, index)
    next_exercise = None
    if index + 1 < len(ordered):
        next_orm = ordered[index + 1]
        next_exercise = training_engine.build_exercise(db, guided.user_id, next_orm, catalog, lang, index + 1)

    sets = _session_sets(db, guided.workout_session_id)
    completed_sets = [
        {
            "id": s.id,
            "exercise_name": s.exercise_name,
            "set_no": s.set_no,
            "weight_kg": s.weight_kg,
            "reps": s.reps,
            "rpe": s.rpe,
            "completed": s.completed,
        }
        for s in sets
    ]

    now = _now()
    rest_s, rest_ends, rest_remaining = _rest_state(guided, current.rest_s, now)
    speech = speech_override or current.speech
    return coach_schemas.GuidedSessionState(
        id=guided.id,
        status=guided.status,  # type: ignore[arg-type]
        plan_id=guided.plan_id,
        workout_session_id=guided.workout_session_id,
        schedule_id=guided.schedule_id,
        day_label=guided.day_label,
        server_time=now,
        started_at=_as_utc(guided.started_at),
        elapsed_sec=_elapsed_sec(guided, now),
        step_elapsed_sec=_step_elapsed_sec(guided, now),
        pause_total_sec=int(guided.pause_total_sec or 0),
        current_index=index,
        exercises_count=len(ordered),
        current_set_no=guided.current_set_no,
        rest_s=rest_s,
        rest_ends_at=rest_ends,
        rest_remaining_sec=rest_remaining,
        current_exercise=current,
        next_exercise=next_exercise,
        completed_sets=completed_sets,
        sets_logged=len(sets),
        speech=speech,
        lang=lang,
    )


def timing(db: Session, guided: coach_models.CoachGuidedSession) -> coach_schemas.GuidedTiming:
    """Cheap timing-only poll (no exercise enrichment)."""
    _plan, exercises = _day_exercises(db, guided)
    ordered = sorted(exercises, key=lambda e: (e.position, e.id))
    index = min(max(guided.current_index, 0), len(ordered) - 1)
    rest_s = ordered[index].rest_s if ordered else None
    now = _now()
    rest_s, rest_ends, rest_remaining = _rest_state(guided, rest_s, now)
    return coach_schemas.GuidedTiming(
        guided_session_id=guided.id,
        status=guided.status,  # type: ignore[arg-type]
        server_time=now,
        started_at=_as_utc(guided.started_at),
        elapsed_sec=_elapsed_sec(guided, now),
        step_started_at=_as_utc(guided.step_started_at) if guided.step_started_at else None,
        step_elapsed_sec=_step_elapsed_sec(guided, now),
        current_index=index,
        current_set_no=guided.current_set_no,
        rest_s=rest_s,
        rest_ends_at=rest_ends,
        rest_remaining_sec=rest_remaining,
    )


def start(
    db: Session,
    user: Any,
    payload: coach_schemas.GuidedStartIn,
    lang: str,
) -> coach_schemas.GuidedSessionState:
    today = date_type.today()

    if payload.resume_active:
        active = get_active(db, user.id)
        if active is not None:
            return build_state(
                db,
                active,
                lang,
                speech_override=i18n.t(lang, "session_resumed", exercise=""),
            )

    plan, schedule, requested_label = _resolve_plan(db, user.id, payload, today)
    sessions_count = training_engine.plan_session_count(db, user.id, plan.id)
    label, exercises, day_index, days_total = training_engine.select_day(
        plan, day_label=requested_label, completed_sessions=sessions_count
    )
    if not exercises:
        raise HTTPException(
            status_code=409, detail={"code": "empty_day", "message": "The selected day has no exercises"}
        )

    # The canonical workout session owns the set rows and feeds progress stats.
    session_row = workouts_crud.create_session(
        user.id,
        workouts_schema.WorkoutSessionCreate(date=today, plan_id=plan.id),
        db,
    )

    now = _now()
    guided = coach_models.CoachGuidedSession(
        user_id=user.id,
        workout_session_id=session_row.id,
        plan_id=plan.id,
        schedule_id=schedule.id if schedule else None,
        status="active",
        day_label=label,
        exercises_count=len(exercises),
        current_index=0,
        current_set_no=1,
        started_at=now,
        last_resumed_at=now,
        step_started_at=now,
        step_pause_total_sec=0,
        state={"day_index": day_index, "days_total": days_total, "source": payload.source, "client": payload.client},
    )
    db.add(guided)
    db.commit()
    db.refresh(guided)

    state = build_state(db, guided, lang)
    state.speech = i18n.t(
        lang, "session_started", exercise=state.current_exercise.speech if state.current_exercise else ""
    )
    return state


def log_set(
    db: Session,
    user: Any,
    guided_id: int | None,
    payload: coach_schemas.GuidedSetIn,
    lang: str,
) -> coach_schemas.GuidedSetResult:
    guided = get_guided(db, user.id, guided_id) if guided_id else get_active(db, user.id)
    if guided is None:
        raise HTTPException(
            status_code=404, detail={"code": "no_active_session", "message": "No active guided session"}
        )

    _plan, exercises = _day_exercises(db, guided)
    ordered = sorted(exercises, key=lambda e: (e.position, e.id))
    index = payload.exercise_position if payload.exercise_position is not None else guided.current_index
    index = min(max(index, 0), len(ordered) - 1)
    exercise = ordered[index]

    existing = _session_sets(db, guided.workout_session_id)
    exercise_sets = [s for s in existing if s.exercise_name == exercise.name]
    set_no = payload.set_no or (max((s.set_no for s in exercise_sets), default=0) + 1)

    set_row = workouts_models.WorkoutSetLog(
        session_id=guided.workout_session_id,
        exercise_name=exercise.name,
        wger_exercise_id=exercise.wger_exercise_id,
        set_no=set_no,
        weight_kg=payload.weight_kg,
        reps=payload.reps,
        rpe=payload.rpe,
        completed=payload.completed,
    )
    db.add(set_row)

    guided.current_index = index
    guided.current_set_no = set_no + 1
    guided.last_set_at = _now()
    state_json = dict(guided.state or {})
    state_json["last_logged"] = {
        "exercise": exercise.name,
        "set_no": set_no,
        "at": _now().isoformat(),
    }
    guided.state = state_json
    db.commit()
    db.refresh(guided)
    db.refresh(set_row)

    logged_for_exercise = [s for s in _session_sets(db, guided.workout_session_id) if s.exercise_name == exercise.name]
    target_sets = exercise.target_sets or 3
    exercise_completed = len(logged_for_exercise) >= target_sets

    if not exercise_completed:
        next_action = "another_set"
    elif index + 1 < len(ordered):
        next_action = "next_exercise"
    else:
        next_action = "finish"

    state = build_state(db, guided, lang)
    if payload.weight_kg is not None:
        speech = i18n.t(
            lang,
            "set_logged_speech",
            set_no=set_no,
            weight=i18n.format_weight(payload.weight_kg) or "",
            reps=payload.reps or 0,
        )
    else:
        speech = i18n.t(lang, "set_logged_no_weight_speech", set_no=set_no, reps=payload.reps or 0)

    return coach_schemas.GuidedSetResult(
        state=state,
        logged_set={
            "id": set_row.id,
            "exercise_name": set_row.exercise_name,
            "set_no": set_row.set_no,
            "weight_kg": set_row.weight_kg,
            "reps": set_row.reps,
            "rpe": set_row.rpe,
        },
        exercise_completed=exercise_completed,
        next_action=next_action,  # type: ignore[arg-type]
        speech=speech,
    )


def control(
    db: Session,
    user: Any,
    guided_id: int,
    payload: coach_schemas.GuidedControlIn,
    lang: str,
) -> coach_schemas.GuidedSessionState:
    guided = get_guided(db, user.id, guided_id)
    now = _now()
    action = payload.action

    if action == "next":
        _plan, exercises = _day_exercises(db, guided)
        guided.current_index = min(guided.current_index + 1, len(exercises) - 1)
        guided.current_set_no = 1
        guided.step_started_at = now
        guided.step_pause_total_sec = 0
        guided.last_set_at = None
    elif action == "previous":
        guided.current_index = max(guided.current_index - 1, 0)
        guided.current_set_no = 1
        guided.step_started_at = now
        guided.step_pause_total_sec = 0
        guided.last_set_at = None
    elif action == "pause" and guided.status == "active":
        guided.status = "paused"
        guided.paused_at = now
    elif action == "resume" and guided.status == "paused":
        if guided.paused_at is not None:
            paused_delta = int((now - _as_utc(guided.paused_at)).total_seconds())
            guided.pause_total_sec = int(guided.pause_total_sec or 0) + paused_delta
            guided.step_pause_total_sec = int(guided.step_pause_total_sec or 0) + paused_delta
        guided.paused_at = None
        guided.status = "active"
        guided.last_resumed_at = now
    # "repeat" needs no state change.

    db.commit()
    db.refresh(guided)

    speech_override = None
    if action == "pause":
        speech_override = i18n.t(lang, "session_paused")
    elif action == "resume":
        speech_override = i18n.t(lang, "session_resumed", exercise="")
    elif action in ("next", "repeat"):
        _plan, exercises = _day_exercises(db, guided)
        ordered = sorted(exercises, key=lambda e: (e.position, e.id))
        current = ordered[min(guided.current_index, len(ordered) - 1)]
        catalog = training_engine._catalog_rows(db, ordered)
        cue = training_engine.build_exercise(db, user.id, current, catalog, lang, guided.current_index)
        speech_override = cue.speech
        if action == "next":
            speech_override = (
                i18n.t(lang, "next_exercise_speech", name=cue.name, sets_reps="") + " " + (cue.speech or "")
            )

    return build_state(db, guided, lang, speech_override=speech_override)


def finish(
    db: Session,
    user: Any,
    guided_id: int,
    payload: coach_schemas.GuidedFinishIn,
    lang: str,
) -> coach_schemas.GuidedFinishResult:
    guided = get_guided(db, user.id, guided_id)
    now = _now()
    elapsed_sec = _elapsed_sec(guided, now)
    duration_min = round(elapsed_sec / 60.0, 1)

    guided.status = "finished"
    guided.finished_at = now
    state_json = dict(guided.state or {})
    state_json["finish_rpe"] = payload.rpe
    guided.state = state_json

    volume = 0.0
    sets_count = 0
    if guided.workout_session_id is not None:
        session_row = db.get(workouts_models.WorkoutSession, guided.workout_session_id)
        if session_row is not None:
            if session_row.duration_min is None:
                session_row.duration_min = duration_min
            if payload.calories is not None:
                session_row.calories = payload.calories
            if payload.comment:
                session_row.comment = payload.comment[:1000]
            sets = _session_sets(db, guided.workout_session_id)
            sets_count = len(sets)
            volume = sum((s.weight_kg or 0) * (s.reps or 0) for s in sets)

    if guided.schedule_id is not None:
        schedule = db.get(workouts_models.WorkoutSchedule, guided.schedule_id)
        if schedule is not None and schedule.user_id == user.id:
            schedule.completed = True

    db.commit()

    speech = i18n.t(
        lang,
        "session_finished",
        sets=sets_count,
        volume=round(volume),
        minutes=round(duration_min),
    )
    return coach_schemas.GuidedFinishResult(
        guided_session_id=guided.id,
        workout_session_id=guided.workout_session_id,
        duration_min=duration_min,
        sets_logged=sets_count,
        total_volume_kg=round(volume, 1),
        speech=speech,
    )


def abandon(db: Session, user: Any, guided_id: int, lang: str) -> coach_schemas.GuidedAck:
    guided = get_guided(db, user.id, guided_id)
    workout_session_id = guided.workout_session_id
    guided.status = "abandoned"
    guided.finished_at = _now()
    db.commit()

    # Remove the auto-created empty session so abandoned starts do not pollute
    # progress charts; sessions with logged sets are kept.
    if workout_session_id is not None:
        sets = _session_sets(db, workout_session_id)
        if not sets:
            with contextlib.suppress(HTTPException):
                workouts_crud.delete_session(user.id, workout_session_id, db)

    return coach_schemas.GuidedAck(id=guided.id, status="abandoned", speech=i18n.t(lang, "session_abandoned"))

"""Deterministic training coaching engine.

Covers:
- readiness score from PMC (CTL/ATL/TSB/ACWR), sleep and profile vitals,
- plan day selection (explicit label or session-count rotation),
- exercise enrichment: localised name/instructions/tips, muscle/equipment
  labels, last performance and conservative weight progression,
- the day's training decision (planned / suggested / rest / easy cardio),
- training-related insights.

Everything here is explainable: callers receive the numeric inputs and a list
of human-readable reasons. A learned ranker can later reorder candidates
without replacing this safety baseline.
"""

from __future__ import annotations

import re
from datetime import date as date_type
from datetime import timedelta
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

import activities.activity.crud as activities_crud
import activities.activity.training_metrics as training_metrics
import health.health_sleep.models as health_sleep_models
import workouts.exercise_catalog as exercise_catalog
import workouts.models as workouts_models
from coach import i18n
from coach import schemas as coach_schemas

PMC_WARMUP_DAYS = 180
PMC_REPORT_DAYS = 7


# ---------------------------------------------------------------------------
# Small pure helpers
# ---------------------------------------------------------------------------


def parse_rep_range(value: str | int | None) -> tuple[int, int]:
    """Parse ``"8-12"`` / ``"5"`` / ``"12–15"`` into ``(low, high)`` reps."""
    if value is None:
        return 8, 12
    if isinstance(value, int):
        return value, value
    numbers = [int(n) for n in re.findall(r"\d+", str(value))]
    if not numbers:
        return 8, 12
    if len(numbers) == 1:
        return numbers[0], numbers[0]
    return min(numbers[0], numbers[1]), max(numbers[0], numbers[1])


def epley_1rm(weight_kg: float | None, reps: int | None) -> float | None:
    if not weight_kg or not reps or reps <= 0:
        return weight_kg
    return round(float(weight_kg) * (1 + reps / 30.0), 1)


def round_plate_weight(value: float) -> float:
    """Round a suggested load to the nearest 2.5 kg plate jump."""
    return max(0.0, round(value / 2.5) * 2.5)


def plan_day_groups(
    plan: workouts_models.WorkoutPlan,
) -> list[tuple[str | None, list[workouts_models.WorkoutExercise]]]:
    """Ordered ``(day_label, exercises)`` groups for a plan."""
    groups: dict[str, list[workouts_models.WorkoutExercise]] = {}
    order: list[str] = []
    for ex in sorted(plan.exercises, key=lambda e: (e.position, e.id)):
        label = ex.day_label or ""
        if label not in groups:
            groups[label] = []
            order.append(label)
        groups[label].append(ex)
    return [(label or None, groups[label]) for label in order]


def select_day(
    plan: workouts_models.WorkoutPlan,
    *,
    day_label: str | None = None,
    completed_sessions: int = 0,
) -> tuple[str | None, list[workouts_models.WorkoutExercise], int, int]:
    """Pick one day's exercises.

    Returns ``(label, exercises, day_index, days_total)``. With several day
    labels and no explicit choice, the day rotates by the number of completed
    sessions for the plan, so a speaker asking "what is today's workout" gets a
    stable answer within a day and progresses across sessions.
    """
    groups = plan_day_groups(plan)
    if not groups:
        return None, [], 0, 1
    if day_label:
        wanted = day_label.strip().lower()
        for idx, (label, exercises) in enumerate(groups):
            if label and label.lower() == wanted:
                return label, exercises, idx, len(groups)
    if len(groups) == 1:
        label, exercises = groups[0]
        return label, exercises, 0, 1
    idx = completed_sessions % len(groups)
    label, exercises = groups[idx]
    return label, exercises, idx, len(groups)


def estimate_minutes(exercises: list[workouts_models.WorkoutExercise]) -> int:
    total = 0.0
    for ex in exercises:
        sets = ex.target_sets or 3
        rest = ex.rest_s or 90
        # ~40 s of work per set plus the prescribed rest.
        total += sets * (40 + rest)
    minutes = int(round(total / 60.0 / 5.0) * 5)
    return max(10, min(180, minutes or 30))


# ---------------------------------------------------------------------------
# Readiness
# ---------------------------------------------------------------------------


def _latest_sleep_hours(db: Session, user_id: int) -> float | None:
    row = db.scalars(
        select(health_sleep_models.HealthSleep)
        .where(health_sleep_models.HealthSleep.user_id == user_id)
        .order_by(health_sleep_models.HealthSleep.date.desc())
        .limit(1)
    ).first()
    if row and row.total_sleep_seconds:
        return round(row.total_sleep_seconds / 3600.0, 1)
    return None


def compute_readiness(db: Session, user: Any, today: date_type, lang: str) -> coach_schemas.Readiness:
    """Build the explainable readiness card."""
    start = today - timedelta(days=PMC_WARMUP_DAYS)
    activities = activities_crud.get_user_activities_for_pmc(user.id, start, db)
    metrics = training_metrics.compute_training_metrics(activities, today=today, days=PMC_REPORT_DAYS)

    ctl = float(metrics.ctl or 0)
    atl = float(metrics.atl or 0)
    tsb = float(metrics.tsb or 0)
    acwr = round(atl / ctl, 2) if ctl > 0.1 else None
    sleep_hours = _latest_sleep_hours(db, user.id)
    hrv = getattr(user, "hrv_rmssd", None)
    rhr = getattr(user, "resting_heart_rate", None)

    factors: list[coach_schemas.CoachFactor] = []
    score = 72

    # TSB / form
    if tsb <= -15:
        factors.append(
            coach_schemas.CoachFactor(
                code="tsb", status="bad", label=i18n.t(lang, "factor_tsb_fatigued"), value=round(tsb, 1)
            )
        )
        score += -25 if tsb < -25 else -16
    elif tsb < -5:
        factors.append(
            coach_schemas.CoachFactor(
                code="tsb", status="warn", label=i18n.t(lang, "factor_tsb_fatigued"), value=round(tsb, 1)
            )
        )
        score -= 8
    elif tsb >= 10:
        factors.append(
            coach_schemas.CoachFactor(
                code="tsb", status="good", label=i18n.t(lang, "factor_tsb_fresh"), value=round(tsb, 1)
            )
        )
        score += 12
    else:
        factors.append(
            coach_schemas.CoachFactor(
                code="tsb", status="ok", label=i18n.t(lang, "factor_tsb_fresh"), value=round(tsb, 1)
            )
        )

    # ACWR
    if acwr is not None:
        if acwr > 2.0:
            factors.append(
                coach_schemas.CoachFactor(code="acwr", status="bad", label=i18n.t(lang, "factor_acwr_high"), value=acwr)
            )
            score -= 15
        elif acwr > 1.5:
            factors.append(
                coach_schemas.CoachFactor(
                    code="acwr", status="warn", label=i18n.t(lang, "factor_acwr_high"), value=acwr
                )
            )
            score -= 8
        elif 0.8 <= acwr <= 1.3:
            factors.append(
                coach_schemas.CoachFactor(
                    code="acwr", status="good", label=i18n.t(lang, "factor_acwr_safe"), value=acwr
                )
            )
            score += 3
        else:
            factors.append(
                coach_schemas.CoachFactor(
                    code="acwr", status="info", label=i18n.t(lang, "factor_acwr_safe"), value=acwr
                )
            )

    # Sleep
    if sleep_hours is not None:
        if sleep_hours < 6:
            factors.append(
                coach_schemas.CoachFactor(
                    code="sleep", status="bad", label=i18n.t(lang, "factor_sleep_low"), value=sleep_hours
                )
            )
            score -= 12
        elif sleep_hours < 7:
            factors.append(
                coach_schemas.CoachFactor(
                    code="sleep", status="warn", label=i18n.t(lang, "factor_sleep_low"), value=sleep_hours
                )
            )
            score -= 5
        else:
            factors.append(
                coach_schemas.CoachFactor(
                    code="sleep", status="good", label=i18n.t(lang, "factor_sleep_good"), value=sleep_hours
                )
            )
            score += 5 if sleep_hours < 8 else 8

    # Profile vitals are current values without a personal baseline: show them,
    # but do not pretend to detect a deviation.
    if hrv is not None:
        factors.append(coach_schemas.CoachFactor(code="hrv", status="info", label="HRV RMSSD", value=hrv))
    if rhr is not None:
        factors.append(coach_schemas.CoachFactor(code="rhr", status="info", label="Resting HR", value=rhr))
    if getattr(metrics, "tss_today", 0):
        factors.append(
            coach_schemas.CoachFactor(
                code="load_today", status="info", label=i18n.t(lang, "factor_load_today"), value=metrics.tss_today
            )
        )

    score = max(5, min(98, score))
    if score >= 80:
        level = "high"
    elif score >= 65:
        level = "good"
    elif score >= 45:
        level = "moderate"
    else:
        level = "low"

    return coach_schemas.Readiness(
        score=score,
        level=level,
        label=i18n.t(lang, f"readiness_{level}"),
        hint=i18n.t(lang, f"readiness_{level}_hint"),
        factors=factors,
        ctl=round(ctl, 1),
        atl=round(atl, 1),
        tsb=round(tsb, 1),
        acwr=acwr,
        sleep_hours=sleep_hours,
        hrv_rmssd=float(hrv) if hrv is not None else None,
        resting_hr=int(rhr) if rhr is not None else None,
    )


# ---------------------------------------------------------------------------
# Exercise enrichment + progression
# ---------------------------------------------------------------------------


def _catalog_rows(
    db: Session, exercises: list[workouts_models.WorkoutExercise]
) -> dict[int, exercise_catalog.ExerciseCatalog]:
    ids = {ex.wger_exercise_id for ex in exercises if ex.wger_exercise_id}
    if not ids:
        return {}
    rows = db.scalars(
        select(exercise_catalog.ExerciseCatalog).where(exercise_catalog.ExerciseCatalog.wger_id.in_(ids))
    ).all()
    return {row.wger_id: row for row in rows}


def _strip_html(text: str) -> str:
    no_tags = re.sub(r"<br\s*/?>", "\n", text or "")
    no_tags = re.sub(r"</p>", "\n\n", no_tags)
    no_tags = re.sub(r"<[^>]+>", "", no_tags)
    return re.sub(r"\n{3,}", "\n\n", no_tags).strip()


def _recent_sets(
    db: Session,
    user_id: int,
    exercise: workouts_models.WorkoutExercise,
    limit_sessions: int = 6,
) -> list[tuple[workouts_models.WorkoutSetLog, date_type]]:
    """Set logs for one exercise across recent sessions (newest first)."""
    name = exercise.name
    wger_id = exercise.wger_exercise_id
    stmt = (
        select(workouts_models.WorkoutSetLog, workouts_models.WorkoutSession.date)
        .join(
            workouts_models.WorkoutSession,
            workouts_models.WorkoutSetLog.session_id == workouts_models.WorkoutSession.id,
        )
        .where(workouts_models.WorkoutSession.user_id == user_id)
    )
    if wger_id is not None:
        stmt = stmt.where(
            or_(
                workouts_models.WorkoutSetLog.wger_exercise_id == wger_id,
                workouts_models.WorkoutSetLog.exercise_name == name,
            )
        )
    else:
        stmt = stmt.where(workouts_models.WorkoutSetLog.exercise_name == name)
    stmt = stmt.order_by(workouts_models.WorkoutSession.date.desc(), workouts_models.WorkoutSetLog.id.desc()).limit(
        limit_sessions * 12
    )
    return [(row[0], row[1]) for row in db.execute(stmt).all()]


def _progression(
    db: Session,
    user_id: int,
    exercise: workouts_models.WorkoutExercise,
    category_id: int | None,
    lang: str,
) -> tuple[coach_schemas.ExerciseLastPerformance | None, float | None, str | None]:
    rows = _recent_sets(db, user_id, exercise)
    if not rows:
        if exercise.target_weight_kg:
            return None, float(exercise.target_weight_kg), "plan_target"
        return None, None, "no_history"

    # Rows are newest-first; the first date group is the latest session.
    latest_date = rows[0][1]
    latest = [s for s, d in rows if d == latest_date and s.completed]
    if not latest:
        latest = [s for s, _ in rows if s.completed][:1]
    top = max(latest, key=lambda s: ((s.weight_kg or 0), (s.reps or 0)))
    rpe_values = [s.rpe for s in latest if s.rpe is not None]
    avg_rpe = round(sum(rpe_values) / len(rpe_values), 1) if rpe_values else None
    last = coach_schemas.ExerciseLastPerformance(
        weight_kg=top.weight_kg,
        reps=top.reps,
        rpe=avg_rpe,
        est_1rm=epley_1rm(top.weight_kg, top.reps),
        performed_at=latest_date,
    )

    rep_low, rep_high = parse_rep_range(exercise.target_reps)
    target_sets = exercise.target_sets or 3
    completed_sets = len(latest)

    suggested = top.weight_kg
    reason = "hold_reps"
    if top.weight_kg and top.reps:
        hit_top = top.reps >= rep_high
        enough_sets = completed_sets >= max(1, int(target_sets * 0.75))
        easy = avg_rpe is None or avg_rpe <= 8
        if hit_top and enough_sets and easy:
            jump = 5.0 if category_id in (9, 12, 11) else 2.5
            suggested = round_plate_weight(top.weight_kg + jump)
            reason = "progress_double_progression"
        elif top.reps < rep_low or (avg_rpe is not None and avg_rpe >= 9):
            suggested = top.weight_kg
            reason = "hold_recovery"
        else:
            suggested = top.weight_kg
            reason = "hold_reps"
    elif exercise.target_weight_kg:
        suggested = float(exercise.target_weight_kg)
        reason = "plan_target"

    return last, suggested, reason


def build_exercise(
    db: Session,
    user_id: int,
    exercise: workouts_models.WorkoutExercise,
    catalog: dict[int, exercise_catalog.ExerciseCatalog],
    lang: str,
    position: int,
) -> coach_schemas.CoachExercise:
    row = catalog.get(exercise.wger_exercise_id) if exercise.wger_exercise_id else None

    category_id = row.category_id if row else None
    if row is not None:
        tr = row.translations or {}
        localized = tr.get(lang) or {}
        name = localized.get("name") or row.name or exercise.name
        description = _strip_html(str(localized.get("description") or ""))
        tips = [str(t) for t in ((row.tips or {}).get(lang) or []) if t]
        muscles = i18n.localize_muscles(row.muscle_ids, lang) if lang == "ru" else []
        equipment = i18n.localize_equipment(row.equipment_ids, lang) if lang == "ru" else []
        if lang != "ru":
            # English labels come from the baked snapshot dictionaries.
            try:
                snapshot = exercise_catalog.load_snapshot()
                muscle_map = {m["id"]: (m.get("name_en") or m["name"]) for m in snapshot["muscles"]}
                equip_map = {e["id"]: e["name"] for e in snapshot["equipment"]}
                cat_map = {c["id"]: c["name"] for c in snapshot["categories"]}
                muscles = [muscle_map[i] for i in row.muscle_ids if i in muscle_map]
                equipment = [equip_map[i] for i in row.equipment_ids if i in equip_map]
                muscle_group = cat_map.get(row.category_id) or exercise.muscle_group
            except Exception:
                muscle_group = exercise.muscle_group
        else:
            muscle_group = i18n.localize_category(category_id, lang) or exercise.muscle_group
    else:
        name = exercise.name
        description = ""
        tips = []
        muscles = []
        equipment = []
        muscle_group = exercise.muscle_group

    instructions: list[str] = []
    source = "none"
    if description:
        instructions = [line.strip(" -•\t") for line in description.splitlines() if line.strip()][:5]
        source = "catalog"
    if not instructions:
        cues = list(i18n.category_cues(category_id, lang))
        if cues:
            instructions = cues[:3]
            source = "generated"
    if exercise.notes:
        instructions.append(exercise.notes.strip())

    last, suggested_weight, progression_reason = _progression(db, user_id, exercise, category_id, lang)

    sets_reps = " ".join(
        part
        for part in (
            i18n.t(lang, "sets_target", sets=exercise.target_sets) if exercise.target_sets else "",
            i18n.t(lang, "reps_target", reps=exercise.target_reps) if exercise.target_reps else "",
        )
        if part
    )
    rest = i18n.format_rest(exercise.rest_s, lang)
    cue = instructions[0] if instructions else ""
    speech = i18n.t(
        lang,
        "current_exercise_speech",
        name=name,
        sets_reps=sets_reps,
        rest=rest or "",
        cue=cue,
    ).strip()

    return coach_schemas.CoachExercise(
        position=position,
        plan_exercise_id=exercise.id,
        wger_exercise_id=exercise.wger_exercise_id,
        name=name,
        muscle_group=muscle_group,
        muscles=muscles,
        equipment=equipment,
        category_id=category_id,
        day_label=exercise.day_label,
        target_sets=exercise.target_sets,
        target_reps=exercise.target_reps,
        target_weight_kg=exercise.target_weight_kg,
        rest_s=exercise.rest_s,
        notes=exercise.notes,
        instructions=instructions,
        tips=tips[:3],
        instructions_source=source,
        last_performance=last,
        suggested_weight_kg=suggested_weight,
        progression_reason=progression_reason,
        speech=speech,
    )


def build_workout(
    db: Session,
    user: Any,
    plan: workouts_models.WorkoutPlan,
    exercises: list[workouts_models.WorkoutExercise],
    lang: str,
    *,
    day_label: str | None = None,
    day_index: int = 0,
    days_total: int = 1,
    schedule_id: int | None = None,
    scheduled_date: date_type | None = None,
    completed: bool = False,
) -> coach_schemas.CoachWorkout:
    catalog = _catalog_rows(db, exercises)
    coach_exercises = [
        build_exercise(db, user.id, ex, catalog, lang, position=idx)
        for idx, ex in enumerate(sorted(exercises, key=lambda e: (e.position, e.id)))
    ]
    total_sets = sum(ex.target_sets or 3 for ex in coach_exercises)
    minutes = estimate_minutes(exercises)
    label = day_label
    name = plan.name
    if label and days_total > 1:
        name = f"{plan.name} — {i18n.t(lang, 'day_label', label=label)}"

    first = coach_exercises[0].speech if coach_exercises else ""
    speech = i18n.t(
        lang,
        "brief_workout",
        workout_name=plan.name,
        exercises_count=len(coach_exercises),
        minutes=minutes,
    )
    if first:
        speech += " " + first

    return coach_schemas.CoachWorkout(
        plan_id=plan.id,
        schedule_id=schedule_id,
        name=name,
        description=plan.description,
        day_label=label,
        day_index=day_index,
        days_total=days_total,
        scheduled_date=scheduled_date,
        completed=completed,
        estimated_minutes=minutes,
        total_sets=total_sets,
        exercises=coach_exercises,
        speech=speech,
    )


# ---------------------------------------------------------------------------
# Schedule / plan resolution
# ---------------------------------------------------------------------------


def today_schedule(db: Session, user_id: int, day: date_type) -> workouts_models.WorkoutSchedule | None:
    return db.scalars(
        select(workouts_models.WorkoutSchedule)
        .where(
            workouts_models.WorkoutSchedule.user_id == user_id,
            workouts_models.WorkoutSchedule.date == day,
        )
        .order_by(workouts_models.WorkoutSchedule.id.asc())
    ).first()


def plan_session_count(db: Session, user_id: int, plan_id: int) -> int:
    return len(
        list(
            db.scalars(
                select(workouts_models.WorkoutSession.id).where(
                    workouts_models.WorkoutSession.user_id == user_id,
                    workouts_models.WorkoutSession.plan_id == plan_id,
                )
            ).all()
        )
    )


def latest_plan(db: Session, user_id: int) -> workouts_models.WorkoutPlan | None:
    return db.scalars(
        select(workouts_models.WorkoutPlan)
        .where(workouts_models.WorkoutPlan.user_id == user_id)
        .order_by(workouts_models.WorkoutPlan.created_at.desc())
        .limit(1)
    ).first()


def resolve_today_workout(
    db: Session,
    user: Any,
    lang: str,
    today: date_type,
    *,
    day_label: str | None = None,
) -> tuple[coach_schemas.CoachWorkout | None, workouts_models.WorkoutSchedule | None]:
    """Return the scheduled (or rotated) workout for today, if any."""
    schedule = today_schedule(db, user.id, today)
    plan = None
    if schedule and schedule.plan_id:
        plan = db.scalars(
            select(workouts_models.WorkoutPlan).where(
                workouts_models.WorkoutPlan.id == schedule.plan_id,
                workouts_models.WorkoutPlan.user_id == user.id,
            )
        ).first()
    if plan is None:
        # No schedule row: still expose the most recent plan as a suggestion
        # only when the caller explicitly asks for the workout of the day via
        # the training decision; the dedicated workout endpoint stays strict.
        return None, schedule

    sessions = plan_session_count(db, user.id, plan.id)
    label, exercises, idx, total = select_day(plan, day_label=day_label, completed_sessions=sessions)
    if not exercises:
        return None, schedule
    workout = build_workout(
        db,
        user,
        plan,
        exercises,
        lang,
        day_label=label,
        day_index=idx,
        days_total=total,
        schedule_id=schedule.id if schedule else None,
        scheduled_date=today,
        completed=bool(schedule.completed) if schedule else False,
    )
    return workout, schedule


def build_training(
    db: Session,
    user: Any,
    lang: str,
    today: date_type,
    readiness: coach_schemas.Readiness,
    *,
    day_label: str | None = None,
) -> coach_schemas.CoachTraining:
    """Decide the training action and attach the workout when appropriate."""
    workout, _schedule = resolve_today_workout(db, user, lang, today, day_label=day_label)
    reasons: list[str] = []

    severe_fatigue = (
        readiness.score < 40 or (readiness.acwr is not None and readiness.acwr > 2.0) or readiness.tsb < -30
    )

    if workout is not None and not severe_fatigue:
        action = "planned_workout"
        title = i18n.t(lang, "action_planned_workout")
        speech = workout.speech or title
        if readiness.level in ("moderate", "low"):
            reasons.append(readiness.hint)
        return coach_schemas.CoachTraining(action=action, title=title, speech=speech, reasons=reasons, workout=workout)

    if workout is not None and severe_fatigue:
        reasons.append(i18n.t(lang, "rest_reason_fatigue"))
        if readiness.sleep_hours is not None and readiness.sleep_hours < 6:
            reasons.append(i18n.t(lang, "rest_reason_sleep"))
        return coach_schemas.CoachTraining(
            action="rest",
            title=i18n.t(lang, "action_rest"),
            speech=i18n.t(lang, "rest_reason_fatigue"),
            reasons=reasons,
            workout=None,
            alternatives=[i18n.t(lang, "action_easy_cardio")],
        )

    # No scheduled workout: suggest the latest plan when recovered enough.
    plan = latest_plan(db, user.id)
    if plan is not None and not severe_fatigue:
        sessions = plan_session_count(db, user.id, plan.id)
        label, exercises, idx, total = select_day(plan, day_label=day_label, completed_sessions=sessions)
        if exercises:
            suggested = build_workout(
                db,
                user,
                plan,
                exercises,
                lang,
                day_label=label,
                day_index=idx,
                days_total=total,
                scheduled_date=today,
            )
            return coach_schemas.CoachTraining(
                action="suggested_workout",
                title=i18n.t(lang, "action_suggested_workout"),
                speech=suggested.speech or i18n.t(lang, "action_suggested_workout"),
                reasons=[readiness.hint],
                workout=suggested,
            )

    if severe_fatigue:
        return coach_schemas.CoachTraining(
            action="rest",
            title=i18n.t(lang, "action_rest"),
            speech=i18n.t(lang, "rest_reason_fatigue"),
            reasons=[i18n.t(lang, "rest_reason_fatigue")],
            alternatives=[i18n.t(lang, "action_easy_cardio")],
        )

    if readiness.level in ("moderate", "low"):
        return coach_schemas.CoachTraining(
            action="easy_cardio",
            title=i18n.t(lang, "action_easy_cardio"),
            speech=i18n.t(lang, "easy_cardio_reason"),
            reasons=[readiness.hint],
        )

    if plan is None:
        return coach_schemas.CoachTraining(
            action="no_plan",
            title=i18n.t(lang, "action_no_plan"),
            speech=i18n.t(lang, "no_plan_hint"),
            reasons=[i18n.t(lang, "no_plan_hint")],
        )

    return coach_schemas.CoachTraining(
        action="rest",
        title=i18n.t(lang, "action_rest"),
        speech=i18n.t(lang, "rest_reason_default"),
        reasons=[i18n.t(lang, "rest_reason_default")],
        alternatives=[i18n.t(lang, "action_easy_cardio")],
    )


def training_insights(
    readiness: coach_schemas.Readiness,
    lang: str,
) -> list[coach_schemas.CoachInsight]:
    insights: list[coach_schemas.CoachInsight] = []
    if readiness.acwr is not None and readiness.acwr > 1.5:
        insights.append(
            coach_schemas.CoachInsight(
                code="acwr_high",
                severity="warning" if readiness.acwr <= 2 else "critical",
                title=i18n.t(lang, "factor_acwr_high"),
                message=i18n.t(lang, "rest_reason_fatigue"),
                data={"acwr": readiness.acwr, "tsb": readiness.tsb},
            )
        )
    if readiness.sleep_hours is not None and readiness.sleep_hours < 6:
        insights.append(
            coach_schemas.CoachInsight(
                code="sleep_low",
                severity="warning",
                title=i18n.t(lang, "factor_sleep_low"),
                message=i18n.t(lang, "readiness_low_hint"),
                data={"sleep_hours": readiness.sleep_hours},
            )
        )
    return insights

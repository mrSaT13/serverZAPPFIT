"""Coach API — daily guidance, guided workouts and nutrition coaching.

This router is the integration point for every client (web, PC, mobile and the
separate voice-skill service). It is intentionally REST/JSON-first:

- every read response carries localised ``speech`` strings a voice skill can
  speak verbatim,
- guided workouts are resumable server-side, so a speaker and a phone can
  drive the same session,
- every recommendation can be answered with a feedback event, which is the
  labelled signal for a future learned ranker.

The voice/NLU layer itself lives in the external skill service; this server
only exposes stable, versioned endpoints under ``/api/v1/coach``.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date as date_type
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Security, status
from sqlalchemy.orm import Session

import auth.dependencies as auth_dependencies
import core.database as core_database
import core.logger as core_logger
import nutrition.off_client as nutrition_off_client
import users.users.models as users_models
import workouts.crud as workouts_crud
from coach import activity_sessions as coach_activity
from coach import crud as coach_crud
from coach import engine as coach_engine
from coach import guided as coach_guided
from coach import i18n, nutrition_engine, training_engine
from coach import schemas as coach_schemas

router = APIRouter()


# ---------------------------------------------------------------------------
# Shared dependencies / helpers
# ---------------------------------------------------------------------------


def _user(db: Session, user_id: int) -> users_models.Users:
    user = db.get(users_models.Users, user_id)
    if user is None:
        from fastapi import HTTPException

        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


def _language(user: users_models.Users, explicit: str | None) -> str:
    return i18n.resolve_language(explicit, getattr(user, "preferred_language", None))


def _persist(
    db: Session,
    *,
    user_id: int,
    day: date_type,
    kind: str,
    action: str | None,
    title: str | None,
    speech: str | None,
    payload: dict[str, Any],
    score_raw: float | None = None,
    score_breakdown: dict[str, Any] | None = None,
) -> int | None:
    """Best-effort recommendation persistence; never breaks a read."""
    try:
        row = coach_crud.upsert_daily_recommendation(
            db,
            user_id=user_id,
            day=day,
            kind=kind,
            action=action,
            title=title,
            speech=speech,
            payload=payload,
            score_raw=score_raw,
            score_breakdown=score_breakdown,
        )
        return row.id
    except Exception as exc:
        core_logger.print_to_log(f"Coach recommendation persist failed: {exc}", "error", exc=exc)
        return None


# ---------------------------------------------------------------------------
# Daily aggregate
# ---------------------------------------------------------------------------


@router.get("/today", response_model=coach_schemas.CoachTodayResponse)
async def get_today(
    _check_scopes: Annotated[Callable, Security(auth_dependencies.check_auth_scopes, scopes=["coach:read"])],
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
    lang: Annotated[str | None, Query(max_length=10)] = None,
) -> coach_schemas.CoachTodayResponse:
    """Full daily bundle: readiness, training decision, nutrition and insights."""
    user = _user(db, token_user_id)
    language = _language(user, lang)
    bundle = coach_engine.build_today(db, user, language)
    bundle.recommendation_id = _persist(
        db,
        user_id=user.id,
        day=bundle.date,
        kind="today",
        action=bundle.training.action,
        title=bundle.training.title,
        speech=bundle.speech_brief,
        payload=bundle.model_dump(mode="json"),
        score_raw=float(bundle.readiness.score),
        score_breakdown={
            "ctl": bundle.readiness.ctl,
            "atl": bundle.readiness.atl,
            "tsb": bundle.readiness.tsb,
            "acwr": bundle.readiness.acwr,
            "sleep_hours": bundle.readiness.sleep_hours,
        },
    )
    return bundle


@router.get("/insights", response_model=list[coach_schemas.CoachInsight])
async def get_insights(
    _check_scopes: Annotated[Callable, Security(auth_dependencies.check_auth_scopes, scopes=["coach:read"])],
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
    lang: Annotated[str | None, Query(max_length=10)] = None,
) -> list[coach_schemas.CoachInsight]:
    """Just the rule-based insights (load, sleep, nutrition gaps)."""
    user = _user(db, token_user_id)
    language = _language(user, lang)
    return coach_engine.build_today(db, user, language).insights


# ---------------------------------------------------------------------------
# Workout of the day / plan guide
# ---------------------------------------------------------------------------


@router.get("/workout/today", response_model=coach_schemas.WorkoutTodayResponse)
async def get_workout_today(
    _check_scopes: Annotated[Callable, Security(auth_dependencies.check_auth_scopes, scopes=["coach:read"])],
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
    lang: Annotated[str | None, Query(max_length=10)] = None,
    day_label: Annotated[str | None, Query(max_length=100)] = None,
) -> coach_schemas.WorkoutTodayResponse:
    """The scheduled/rotated workout for today, enriched for coaching/voice."""
    user = _user(db, token_user_id)
    language = _language(user, lang)
    today = date_type.today()
    workout, _schedule = training_engine.resolve_today_workout(db, user, language, today, day_label=day_label)
    speech = workout.speech if workout is not None else i18n.t(language, "no_workout_today")
    recommendation_id = None
    if workout is not None:
        recommendation_id = _persist(
            db,
            user_id=user.id,
            day=today,
            kind="workout",
            action="planned_workout",
            title=workout.name,
            speech=speech,
            payload=workout.model_dump(mode="json"),
        )
    return coach_schemas.WorkoutTodayResponse(
        date=today,
        lang=language,
        action="planned_workout" if workout is not None else "none",
        workout=workout,
        speech=speech,
        recommendation_id=recommendation_id,
    )


@router.get("/workout/plans/{plan_id}/guide", response_model=coach_schemas.CoachWorkout)
async def get_plan_guide(
    plan_id: int,
    _check_scopes: Annotated[Callable, Security(auth_dependencies.check_auth_scopes, scopes=["coach:read"])],
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
    lang: Annotated[str | None, Query(max_length=10)] = None,
    day_label: Annotated[str | None, Query(max_length=100)] = None,
) -> coach_schemas.CoachWorkout:
    """A specific plan as a guided workout (day rotation or explicit label)."""
    user = _user(db, token_user_id)
    language = _language(user, lang)
    plan = workouts_crud.get_plan(user.id, plan_id, db)
    sessions_count = training_engine.plan_session_count(db, user.id, plan.id)
    label, exercises, day_index, days_total = training_engine.select_day(
        plan, day_label=day_label, completed_sessions=sessions_count
    )
    return training_engine.build_workout(
        db,
        user,
        plan,
        exercises,
        language,
        day_label=label,
        day_index=day_index,
        days_total=days_total,
    )


# ---------------------------------------------------------------------------
# Guided workout runtime (speaker / live screen)
# ---------------------------------------------------------------------------


@router.post(
    "/sessions/start",
    response_model=coach_schemas.GuidedSessionState,
    status_code=status.HTTP_201_CREATED,
)
async def start_guided_session(
    payload: coach_schemas.GuidedStartIn,
    _check_scopes: Annotated[Callable, Security(auth_dependencies.check_auth_scopes, scopes=["coach:write"])],
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
    lang: Annotated[str | None, Query(max_length=10)] = None,
) -> coach_schemas.GuidedSessionState:
    user = _user(db, token_user_id)
    language = i18n.resolve_language(payload.lang, lang, user.preferred_language)
    return coach_guided.start(db, user, payload, language)


@router.get("/sessions/active", response_model=coach_schemas.GuidedSessionState | None)
async def get_active_session(
    _check_scopes: Annotated[Callable, Security(auth_dependencies.check_auth_scopes, scopes=["coach:read"])],
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
    lang: Annotated[str | None, Query(max_length=10)] = None,
) -> coach_schemas.GuidedSessionState | None:
    user = _user(db, token_user_id)
    language = _language(user, lang)
    row = coach_guided.get_active(db, user.id)
    if row is None:
        return None
    return coach_guided.build_state(db, row, language)


@router.get("/sessions/{guided_id}", response_model=coach_schemas.GuidedSessionState)
async def get_guided_session(
    guided_id: int,
    _check_scopes: Annotated[Callable, Security(auth_dependencies.check_auth_scopes, scopes=["coach:read"])],
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
    lang: Annotated[str | None, Query(max_length=10)] = None,
) -> coach_schemas.GuidedSessionState:
    user = _user(db, token_user_id)
    language = _language(user, lang)
    row = coach_guided.get_guided(db, user.id, guided_id)
    return coach_guided.build_state(db, row, language)


@router.get("/sessions/{guided_id}/timing", response_model=coach_schemas.GuidedTiming)
async def get_guided_timing(
    guided_id: int,
    _check_scopes: Annotated[Callable, Security(auth_dependencies.check_auth_scopes, scopes=["coach:read"])],
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
) -> coach_schemas.GuidedTiming:
    """Cheap timing/rest countdown poll for a guided strength session."""
    user = _user(db, token_user_id)
    row = coach_guided.get_guided(db, user.id, guided_id)
    return coach_guided.timing(db, row)


@router.post("/sessions/{guided_id}/sets", response_model=coach_schemas.GuidedSetResult)
async def log_guided_set(
    guided_id: int,
    payload: coach_schemas.GuidedSetIn,
    _check_scopes: Annotated[Callable, Security(auth_dependencies.check_auth_scopes, scopes=["coach:write"])],
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
    lang: Annotated[str | None, Query(max_length=10)] = None,
) -> coach_schemas.GuidedSetResult:
    user = _user(db, token_user_id)
    language = _language(user, lang)
    return coach_guided.log_set(db, user, guided_id, payload, language)


@router.post("/sessions/{guided_id}/control", response_model=coach_schemas.GuidedSessionState)
async def control_guided_session(
    guided_id: int,
    payload: coach_schemas.GuidedControlIn,
    _check_scopes: Annotated[Callable, Security(auth_dependencies.check_auth_scopes, scopes=["coach:write"])],
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
) -> coach_schemas.GuidedSessionState:
    user = _user(db, token_user_id)
    language = i18n.resolve_language(payload.lang, user.preferred_language)
    return coach_guided.control(db, user, guided_id, payload, language)


@router.post("/sessions/{guided_id}/finish", response_model=coach_schemas.GuidedFinishResult)
async def finish_guided_session(
    guided_id: int,
    payload: coach_schemas.GuidedFinishIn,
    _check_scopes: Annotated[Callable, Security(auth_dependencies.check_auth_scopes, scopes=["coach:write"])],
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
) -> coach_schemas.GuidedFinishResult:
    user = _user(db, token_user_id)
    language = i18n.resolve_language(payload.lang, user.preferred_language)
    return coach_guided.finish(db, user, guided_id, payload, language)


@router.post("/sessions/{guided_id}/abandon", response_model=coach_schemas.GuidedAck)
async def abandon_guided_session(
    guided_id: int,
    _check_scopes: Annotated[Callable, Security(auth_dependencies.check_auth_scopes, scopes=["coach:write"])],
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
    lang: Annotated[str | None, Query(max_length=10)] = None,
) -> coach_schemas.GuidedAck:
    user = _user(db, token_user_id)
    language = _language(user, lang)
    return coach_guided.abandon(db, user, guided_id, language)


# ---------------------------------------------------------------------------
# Guided indoor activities (bike / treadmill / rower / elliptical)
# ---------------------------------------------------------------------------


@router.post(
    "/activities/start",
    response_model=coach_schemas.GuidedActivityState,
    status_code=status.HTTP_201_CREATED,
)
async def start_activity_session(
    payload: coach_schemas.GuidedActivityStartIn,
    _check_scopes: Annotated[Callable, Security(auth_dependencies.check_auth_scopes, scopes=["coach:write"])],
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
    lang: Annotated[str | None, Query(max_length=10)] = None,
) -> coach_schemas.GuidedActivityState:
    user = _user(db, token_user_id)
    language = i18n.resolve_language(payload.lang, lang, user.preferred_language)
    return coach_activity.start(db, user, payload, language)


@router.get("/activities/active", response_model=coach_schemas.GuidedActivityState | None)
async def get_active_activity(
    _check_scopes: Annotated[Callable, Security(auth_dependencies.check_auth_scopes, scopes=["coach:read"])],
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
    lang: Annotated[str | None, Query(max_length=10)] = None,
) -> coach_schemas.GuidedActivityState | None:
    user = _user(db, token_user_id)
    language = _language(user, lang)
    row = coach_activity.get_active(db, user.id)
    if row is None:
        return None
    return coach_activity.build_state(db, row, language)


@router.get("/activities/{activity_session_id}", response_model=coach_schemas.GuidedActivityState)
async def get_activity_session(
    activity_session_id: int,
    _check_scopes: Annotated[Callable, Security(auth_dependencies.check_auth_scopes, scopes=["coach:read"])],
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
    lang: Annotated[str | None, Query(max_length=10)] = None,
) -> coach_schemas.GuidedActivityState:
    user = _user(db, token_user_id)
    language = _language(user, lang)
    row = coach_activity.get_session(db, user.id, activity_session_id)
    return coach_activity.build_state(db, row, language)


@router.post("/activities/{activity_session_id}/metrics", response_model=coach_schemas.GuidedActivityState)
async def report_activity_metrics(
    activity_session_id: int,
    payload: coach_schemas.GuidedActivityMetricIn,
    _check_scopes: Annotated[Callable, Security(auth_dependencies.check_auth_scopes, scopes=["coach:write"])],
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
    lang: Annotated[str | None, Query(max_length=10)] = None,
) -> coach_schemas.GuidedActivityState:
    user = _user(db, token_user_id)
    language = _language(user, lang)
    return coach_activity.add_metric(db, user, activity_session_id, payload, language)


@router.post("/activities/{activity_session_id}/control", response_model=coach_schemas.GuidedActivityState)
async def control_activity_session(
    activity_session_id: int,
    payload: coach_schemas.GuidedActivityControlIn,
    _check_scopes: Annotated[Callable, Security(auth_dependencies.check_auth_scopes, scopes=["coach:write"])],
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
) -> coach_schemas.GuidedActivityState:
    user = _user(db, token_user_id)
    language = i18n.resolve_language(payload.lang, user.preferred_language)
    return coach_activity.control(db, user, activity_session_id, payload, language)


@router.post("/activities/{activity_session_id}/finish", response_model=coach_schemas.GuidedActivityFinishResult)
async def finish_activity_session(
    activity_session_id: int,
    payload: coach_schemas.GuidedActivityFinishIn,
    _check_scopes: Annotated[Callable, Security(auth_dependencies.check_auth_scopes, scopes=["coach:write"])],
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
) -> coach_schemas.GuidedActivityFinishResult:
    user = _user(db, token_user_id)
    language = i18n.resolve_language(payload.lang, user.preferred_language)
    return coach_activity.finish(db, user, activity_session_id, payload, language)


@router.post("/activities/{activity_session_id}/abandon", response_model=coach_schemas.GuidedAck)
async def abandon_activity_session(
    activity_session_id: int,
    _check_scopes: Annotated[Callable, Security(auth_dependencies.check_auth_scopes, scopes=["coach:write"])],
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
    lang: Annotated[str | None, Query(max_length=10)] = None,
) -> coach_schemas.GuidedAck:
    user = _user(db, token_user_id)
    language = _language(user, lang)
    return coach_activity.abandon(db, user, activity_session_id, language)


# ---------------------------------------------------------------------------
# Feedback (the future ML training signal)
# ---------------------------------------------------------------------------


@router.post(
    "/feedback",
    response_model=coach_schemas.FeedbackAck,
    status_code=status.HTTP_201_CREATED,
)
async def post_feedback(
    payload: coach_schemas.FeedbackIn,
    _check_scopes: Annotated[Callable, Security(auth_dependencies.check_auth_scopes, scopes=["coach:write"])],
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
) -> coach_schemas.FeedbackAck:
    _user(db, token_user_id)
    row, duplicated = coach_crud.add_feedback(db, token_user_id, payload)
    return coach_schemas.FeedbackAck(received=1, ids=[row.id], duplicated=1 if duplicated else 0)


@router.post(
    "/feedback/bulk",
    response_model=coach_schemas.FeedbackAck,
    status_code=status.HTTP_201_CREATED,
)
async def post_feedback_bulk(
    payload: coach_schemas.FeedbackBulkIn,
    _check_scopes: Annotated[Callable, Security(auth_dependencies.check_auth_scopes, scopes=["coach:write"])],
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
) -> coach_schemas.FeedbackAck:
    _user(db, token_user_id)
    ids: list[int] = []
    duplicated = 0
    for event in payload.events:
        row, is_duplicate = coach_crud.add_feedback(db, token_user_id, event)
        ids.append(row.id)
        duplicated += int(is_duplicate)
    return coach_schemas.FeedbackAck(received=len(ids), ids=ids, duplicated=duplicated)


# ---------------------------------------------------------------------------
# Nutrition coaching
# ---------------------------------------------------------------------------


@router.get("/nutrition/today", response_model=coach_schemas.CoachNutrition)
async def get_nutrition_today(
    _check_scopes: Annotated[Callable, Security(auth_dependencies.check_auth_scopes, scopes=["coach:read"])],
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
    lang: Annotated[str | None, Query(max_length=10)] = None,
    target_date: Annotated[date_type | None, Query(alias="date")] = None,
) -> coach_schemas.CoachNutrition:
    user = _user(db, token_user_id)
    language = _language(user, lang)
    return nutrition_engine.build_nutrition(db, user, language, target_date)


@router.post(
    "/nutrition/quick-log",
    response_model=coach_schemas.QuickMealResult,
    status_code=status.HTTP_201_CREATED,
)
async def quick_log_meal(
    payload: coach_schemas.QuickMealIn,
    _check_scopes: Annotated[Callable, Security(auth_dependencies.check_auth_scopes, scopes=["coach:write"])],
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
) -> coach_schemas.QuickMealResult:
    """Voice/quick meal entry: resolves common foods and OFF barcodes."""
    user = _user(db, token_user_id)
    language = i18n.resolve_language(payload.lang, user.preferred_language)
    day = payload.date or date_type.today()

    calories = payload.calories
    protein = payload.protein
    carbs = payload.carbs
    fat = payload.fat
    off_used = False

    if payload.barcode and calories is None and protein is None:
        try:
            product = await nutrition_off_client.get_product(payload.barcode)
        except Exception as exc:
            core_logger.print_to_log(f"OFF lookup failed for {payload.barcode}: {exc}", "warning")
            product = None
        if product and product.get("calories_100g") is not None:
            portion = payload.portion_g or 100.0
            factor = portion / 100.0
            calories = float(product["calories_100g"]) * factor
            protein = (float(product["proteins_100g"]) * factor) if product.get("proteins_100g") is not None else None
            carbs = (float(product["carbs_100g"]) * factor) if product.get("carbs_100g") is not None else None
            fat = (float(product["fat_100g"]) * factor) if product.get("fat_100g") is not None else None
            off_used = True
            if not payload.product_name or payload.product_name == payload.barcode:
                payload.product_name = product.get("product_name") or payload.product_name

    row, matched, source, speech = nutrition_engine.quick_log_meal(
        db,
        user.id,
        product_name=payload.product_name,
        meal_type=payload.meal_type,
        portion_g=payload.portion_g,
        calories=calories,
        protein=protein,
        carbs=carbs,
        fat=fat,
        barcode=payload.barcode,
        day=day,
        lang=language,
    )
    nutrition = nutrition_engine.build_nutrition(db, user, language, day)
    meal = coach_schemas.MealItem(
        id=row.id,
        meal_type=row.meal_type,
        product_name=row.product_name,
        calories=row.calories,
        protein=row.protein,
        carbs=row.carbs,
        fat=row.fat,
        portion_g=row.portion_g,
        time=getattr(row, "created_at", None),
    )
    return coach_schemas.QuickMealResult(
        meal=meal,
        matched=matched or off_used,
        source="off" if off_used else source,  # type: ignore[arg-type]
        nutrition=nutrition,
        speech=speech,
    )

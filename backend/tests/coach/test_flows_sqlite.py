"""End-to-end coach flows against an in-memory SQLite database.

The production database is PostgreSQL, but the coach logic only uses generic
SQLAlchemy constructs, so a scoped subset of the schema can run the full
guided-session / activity / nutrition / feedback lifecycle without mocks.
"""

from __future__ import annotations

import os
from datetime import date
from importlib import import_module
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ.setdefault("DB_PASSWORD", "test-password")

import coach as _coach_pkg
from core.database import Base

# Import every ORM model (same approach as alembic/env.py) so cross-module
# relationships such as Users -> PasswordResetToken resolve during mapper setup.
_APP_DIR = Path(_coach_pkg.__file__).resolve().parents[1]
for _model_file in sorted(_APP_DIR.glob("**/models.py")):
    _module = ".".join(_model_file.relative_to(_APP_DIR).with_suffix("").parts)
    import_module(_module)

from coach import activity_sessions, guided, nutrition_engine, schemas
from coach import crud as coach_crud
from workouts import crud as workouts_crud
from workouts import schema as workouts_schema

TABLE_NAMES = [
    "workout_plans",
    "workout_plan_exercises",
    "workout_schedule",
    "workout_sessions",
    "workout_sets",
    "exercise_catalog",
    "meal_logs",
    "health_water",
    "health_weight",
    "health_targets",
    "activities",
    "coach_recommendations",
    "coach_feedback",
    "coach_guided_sessions",
    "coach_activity_sessions",
]


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    tables = [Base.metadata.tables[name] for name in TABLE_NAMES]
    Base.metadata.create_all(engine, tables=tables)
    session = sessionmaker(bind=engine)()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture
def user():
    return SimpleNamespace(
        id=1,
        preferred_language="ru",
        height=180,
        weight=80.0,
        birthdate=date(1990, 1, 1),
        gender="male",
        resting_heart_rate=55,
        hrv_rmssd=60,
    )


def _make_plan(db):
    return workouts_crud.create_plan(
        1,
        workouts_schema.WorkoutPlanCreate(
            name="Full body",
            exercises=[
                workouts_schema.WorkoutExerciseIn(
                    position=0, name="Жим лёжа", target_sets=3, target_reps="8-12", rest_s=90
                ),
                workouts_schema.WorkoutExerciseIn(
                    position=1, name="Тяга штанги", target_sets=3, target_reps="8-12", rest_s=90
                ),
            ],
        ),
        db,
    )


class TestGuidedStrengthFlow:
    def test_start_log_sets_next_timing_finish(self, db, user):
        plan = _make_plan(db)

        state = guided.start(db, user, schemas.GuidedStartIn(plan_id=plan.id, client="test"), "ru")
        assert state.exercises_count == 2
        assert state.current_index == 0
        assert state.current_exercise is not None
        assert state.server_time is not None
        assert state.elapsed_sec >= 0

        # Three sets complete the first exercise.
        result = None
        for _ in range(3):
            result = guided.log_set(db, user, state.id, schemas.GuidedSetIn(reps=10, weight_kg=60), "ru")
        assert result is not None
        assert result.exercise_completed is True
        assert result.next_action == "next_exercise"
        assert result.state.rest_s == 90

        # Rest countdown is anchored after the last set.
        timing = guided.timing(db, guided.get_guided(db, user.id, state.id))
        assert timing.rest_s == 90
        assert timing.rest_remaining_sec is not None

        moved = guided.control(db, user, state.id, schemas.GuidedControlIn(action="next"), "ru")
        assert moved.current_index == 1
        assert moved.step_elapsed_sec >= 0

        finished = guided.finish(db, user, state.id, schemas.GuidedFinishIn(), "ru")
        assert finished.sets_logged == 3
        assert finished.workout_session_id is not None
        assert "Тренировка завершена" in finished.speech

        session = workouts_crud.get_session(user.id, finished.workout_session_id, db)
        assert len(session.sets) == 3
        assert session.duration_min is not None

    def test_abandon_without_sets_removes_empty_session(self, db, user):
        plan = _make_plan(db)
        state = guided.start(db, user, schemas.GuidedStartIn(plan_id=plan.id), "ru")
        session_id = state.workout_session_id
        ack = guided.abandon(db, user, state.id, "ru")
        assert ack.status == "abandoned"
        with pytest.raises(HTTPException):
            workouts_crud.get_session(user.id, session_id, db)

    def test_resume_active_session(self, db, user):
        plan = _make_plan(db)
        first = guided.start(db, user, schemas.GuidedStartIn(plan_id=plan.id), "ru")
        second = guided.start(db, user, schemas.GuidedStartIn(plan_id=plan.id), "ru")
        assert second.id == first.id


class TestGuidedActivityFlow:
    def test_indoor_cycling_lifecycle_creates_activity(self, db, user):
        state = activity_sessions.start(
            db,
            user,
            schemas.GuidedActivityStartIn(
                activity_type="indoor_cycling",
                target_duration_sec=600,
                intervals=[
                    schemas.ActivityInterval(name="Разминка", duration_sec=300),
                    schemas.ActivityInterval(name="Работа", duration_sec=300),
                ],
            ),
            "ru",
        )
        assert state.activity_type == "indoor_cycling"
        assert state.current_interval is not None
        assert state.current_interval.duration_sec == 300
        assert state.remaining_sec == 600

        metrics = activity_sessions.add_metric(
            db,
            user,
            state.id,
            schemas.GuidedActivityMetricIn(distance_m=5000, calories=300, lap=True),
            "ru",
        )
        assert metrics.metrics["distance_m"] == 5000
        assert len(metrics.laps) == 1

        paused = activity_sessions.control(db, user, state.id, schemas.GuidedActivityControlIn(action="pause"), "ru")
        assert paused.status == "paused"
        resumed = activity_sessions.control(db, user, state.id, schemas.GuidedActivityControlIn(action="resume"), "ru")
        assert resumed.status == "active"

        finished = activity_sessions.finish(
            db,
            user,
            state.id,
            schemas.GuidedActivityFinishIn(rpe=7, avg_hr=142, calories=320),
            "ru",
        )
        assert finished.activity_id is not None
        assert finished.duration_sec >= 0

        from activities.activity.models import Activity

        activity = db.get(Activity, finished.activity_id)
        assert activity.activity_type == 28  # indoor ride
        assert activity.workout_rpe == 70  # 1-10 -> 10-100 scale
        assert activity.average_hr == 142
        assert activity.calories == 320
        assert activity.import_info["source"] == "coach_guided_activity"


class TestNutritionFlow:
    def test_quick_log_common_food_and_build(self, db, user):
        row, matched, source, speech = nutrition_engine.quick_log_meal(
            db,
            user.id,
            product_name="Куриная грудка",
            meal_type="lunch",
            portion_g=200,
            lang="ru",
        )
        assert matched is True and source == "common"
        assert row.protein == 46.0
        assert "Куриная грудка" in speech

        nutrition = nutrition_engine.build_nutrition(db, user, "ru")
        assert nutrition.totals.protein_g == 46.0
        assert nutrition.targets.calories > 0
        assert nutrition.targets.protein_g == 144.0  # 80 kg * 1.8 maintain
        assert len(nutrition.meals) == 1
        assert nutrition.speech  # non-empty localised summary

    def test_unknown_food_logs_without_macros(self, db, user):
        row, matched, source, _ = nutrition_engine.quick_log_meal(
            db, user.id, product_name="Бабушкин пирожок", meal_type="snack", lang="ru"
        )
        assert matched is False and source == "none"
        assert row.calories is None


class TestFeedbackIdempotency:
    def test_duplicate_client_event_returns_same_row(self, db, user):
        payload = schemas.FeedbackIn(event="completed", client_event_id="evt-1")
        first, dup1 = coach_crud.add_feedback(db, user.id, payload)
        second, dup2 = coach_crud.add_feedback(db, user.id, payload)
        assert dup1 is False
        assert dup2 is True
        assert first.id == second.id

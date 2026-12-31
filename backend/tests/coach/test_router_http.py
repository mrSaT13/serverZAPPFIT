"""HTTP-level tests for the coach router with a shared SQLite database.

The same in-memory schema backs the dependency-overridden ``get_db`` and the
test data setup, so the full request/response and serialisation path is
exercised without PostgreSQL or a running server.
"""

from __future__ import annotations

import os
from datetime import date
from importlib import import_module
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ.setdefault("DB_PASSWORD", "test-password")

import coach as _coach_pkg
import core.database as core_database
from auth import dependencies as auth_dependencies
from core.database import Base

_APP_DIR = Path(_coach_pkg.__file__).resolve().parents[1]
for _model_file in sorted(_APP_DIR.glob("**/models.py")):
    import_module(".".join(_model_file.relative_to(_APP_DIR).with_suffix("").parts))

from coach import router as coach_router  # noqa: E402
from workouts import crud as workouts_crud  # noqa: E402
from workouts import schema as workouts_schema  # noqa: E402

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
    "health_sleep",
    "activities",
    "coach_recommendations",
    "coach_feedback",
    "coach_guided_sessions",
    "coach_activity_sessions",
]

USER = SimpleNamespace(
    id=1,
    preferred_language="ru",
    height=180,
    weight=80.0,
    birthdate=date(1990, 1, 1),
    gender="male",
    resting_heart_rate=55,
    hrv_rmssd=60,
)


@pytest.fixture
def client(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    tables = [Base.metadata.tables[name] for name in TABLE_NAMES]
    Base.metadata.create_all(engine, tables=tables)
    db = sessionmaker(bind=engine)()

    monkeypatch.setattr(coach_router, "_user", lambda _db, _uid: USER)

    def _override_get_db():
        yield db

    app = FastAPI()
    app.include_router(coach_router.router, prefix="/coach")
    app.dependency_overrides[core_database.get_db] = _override_get_db
    app.dependency_overrides[auth_dependencies.get_user_id_from_auth] = lambda: 1
    app.dependency_overrides[auth_dependencies.check_auth_scopes] = lambda: None

    with TestClient(app) as test_client:
        yield test_client, db

    db.close()
    engine.dispose()


def _plan_with_schedule(db) -> int:
    plan = workouts_crud.create_plan(
        1,
        workouts_schema.WorkoutPlanCreate(
            name="Full body",
            exercises=[
                workouts_schema.WorkoutExerciseIn(
                    position=0, name="Жим лёжа", target_sets=3, target_reps="8-12", rest_s=90
                ),
                workouts_schema.WorkoutExerciseIn(
                    position=1, name="Тяга", target_sets=3, target_reps="8-12", rest_s=90
                ),
            ],
        ),
        db,
    )
    workouts_crud.upsert_schedule(
        1,
        [workouts_schema.WorkoutScheduleEntryIn(plan_id=plan.id, date=date.today())],
        db,
    )
    return plan.id


def test_daily_bundle_and_insights(client):
    http, _db = client
    resp = http.get("/coach/today")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["lang"] == "ru"
    assert "readiness" in body and 0 <= body["readiness"]["score"] <= 100
    assert "training" in body and "nutrition" in body
    assert body["speech_brief"]
    assert body["recommendation_id"] is not None

    insights = http.get("/coach/insights")
    assert insights.status_code == 200
    assert isinstance(insights.json(), list)


def test_workout_today_and_plan_guide(client):
    http, db = client
    plan_id = _plan_with_schedule(db)

    today = http.get("/coach/workout/today")
    assert today.status_code == 200, today.text
    workout = today.json()["workout"]
    assert workout is not None
    assert len(workout["exercises"]) == 2
    assert workout["exercises"][0]["speech"]

    guide = http.get(f"/coach/workout/plans/{plan_id}/guide")
    assert guide.status_code == 200
    assert guide.json()["plan_id"] == plan_id


def test_guided_strength_full_flow(client):
    http, db = client
    plan_id = _plan_with_schedule(db)

    started = http.post("/coach/sessions/start", json={"plan_id": plan_id})
    assert started.status_code == 201, started.text
    session_id = started.json()["id"]
    assert started.json()["current_exercise"]["name"]

    assert http.get("/coach/sessions/active").status_code == 200
    assert http.get(f"/coach/sessions/{session_id}").status_code == 200
    timing = http.get(f"/coach/sessions/{session_id}/timing")
    assert timing.status_code == 200 and timing.json()["elapsed_sec"] >= 0

    for _ in range(3):
        logged = http.post(f"/coach/sessions/{session_id}/sets", json={"reps": 10, "weight_kg": 60})
        assert logged.status_code == 200, logged.text
    assert logged.json()["exercise_completed"] is True

    moved = http.post(f"/coach/sessions/{session_id}/control", json={"action": "next"})
    assert moved.status_code == 200 and moved.json()["current_index"] == 1

    finished = http.post(f"/coach/sessions/{session_id}/finish", json={})
    assert finished.status_code == 200, finished.text
    assert finished.json()["sets_logged"] == 3


def test_guided_strength_abandon(client):
    http, db = client
    plan_id = _plan_with_schedule(db)
    started = http.post("/coach/sessions/start", json={"plan_id": plan_id})
    session_id = started.json()["id"]
    abandoned = http.post(f"/coach/sessions/{session_id}/abandon")
    assert abandoned.status_code == 200
    assert abandoned.json()["status"] == "abandoned"


def test_feedback_single_and_bulk(client):
    http, _db = client
    one = http.post("/coach/feedback", json={"event": "completed", "kind": "workout_today"})
    assert one.status_code == 201, one.text
    assert one.json()["received"] == 1

    bulk = http.post(
        "/coach/feedback/bulk",
        json={"events": [{"event": "accepted"}, {"event": "skipped", "rating": 2}]},
    )
    assert bulk.status_code == 201
    assert bulk.json()["received"] == 2


def test_nutrition_today_and_quick_log(client):
    http, _db = client
    before = http.get("/coach/nutrition/today")
    assert before.status_code == 200
    assert before.json()["targets"]["calories"] > 0

    logged = http.post(
        "/coach/nutrition/quick-log",
        json={"product_name": "Банан", "portion_g": 120, "meal_type": "snack"},
    )
    assert logged.status_code == 201, logged.text
    body = logged.json()
    assert body["matched"] is True
    assert body["nutrition"]["totals"]["calories"] > 0


def test_indoor_activity_full_flow_and_abandon(client):
    http, _db = client
    started = http.post(
        "/coach/activities/start",
        json={
            "activity_type": "indoor_cycling",
            "target_duration_sec": 600,
            "intervals": [{"name": "Разминка", "duration_sec": 300}],
        },
    )
    assert started.status_code == 201, started.text
    activity_id = started.json()["id"]

    assert http.get("/coach/activities/active").status_code == 200
    assert http.get(f"/coach/activities/{activity_id}").status_code == 200

    metrics = http.post(
        f"/coach/activities/{activity_id}/metrics",
        json={"distance_m": 4000, "calories": 250, "lap": True},
    )
    assert metrics.status_code == 200 and metrics.json()["laps"]

    assert http.post(f"/coach/activities/{activity_id}/control", json={"action": "pause"}).status_code == 200
    assert http.post(f"/coach/activities/{activity_id}/control", json={"action": "resume"}).status_code == 200

    finished = http.post(f"/coach/activities/{activity_id}/finish", json={"rpe": 6, "avg_hr": 138})
    assert finished.status_code == 200, finished.text
    assert finished.json()["activity_id"] is not None

    # A second session can be abandoned.
    other = http.post("/coach/activities/start", json={"activity_type": "rowing"})
    other_id = other.json()["id"]
    abandoned = http.post(f"/coach/activities/{other_id}/abandon")
    assert abandoned.status_code == 200

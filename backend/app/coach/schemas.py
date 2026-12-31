"""Pydantic contracts for the coach API.

The shapes are client-first: every response carries stable machine codes
(``action`` / ``severity`` / ``intent``), localised human text (``title`` /
``message`` / ``speech``) and the raw numbers behind the decision so web,
mobile, PC and the voice skill can render or speak the same payload.
"""

from __future__ import annotations

from datetime import date as date_type
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

# ---------------------------------------------------------------------------
# Readiness / insights
# ---------------------------------------------------------------------------


class CoachFactor(BaseModel):
    """One explainable input to the readiness score."""

    code: str
    status: Literal["good", "ok", "warn", "bad", "info"] = "info"
    label: str
    value: float | int | str | None = None
    detail: str | None = None


class Readiness(BaseModel):
    """Recovery/readiness snapshot (0-100 plus the factors behind it)."""

    score: int = Field(..., ge=0, le=100)
    level: Literal["high", "good", "moderate", "low"]
    label: str
    hint: str
    factors: list[CoachFactor] = []
    ctl: float | None = None
    atl: float | None = None
    tsb: float | None = None
    acwr: float | None = None
    sleep_hours: float | None = None
    hrv_rmssd: float | None = None
    resting_hr: int | None = None


class CoachInsight(BaseModel):
    """A standalone observation (load spike, weight trend, protein gap...)."""

    code: str
    severity: Literal["info", "success", "warning", "critical"] = "info"
    title: str
    message: str
    data: dict[str, Any] = {}


# ---------------------------------------------------------------------------
# Training
# ---------------------------------------------------------------------------


class ExerciseLastPerformance(BaseModel):
    weight_kg: float | None = None
    reps: int | None = None
    rpe: float | None = None
    est_1rm: float | None = None
    performed_at: date_type | None = None


class CoachExercise(BaseModel):
    """One exercise inside a guided workout, enriched for coaching/voice."""

    position: int
    plan_exercise_id: int | None = None
    wger_exercise_id: int | None = None
    name: str
    muscle_group: str | None = None
    muscles: list[str] = []
    equipment: list[str] = []
    category_id: int | None = None
    day_label: str | None = None
    target_sets: int | None = None
    target_reps: str | None = None
    target_weight_kg: float | None = None
    rest_s: int | None = None
    notes: str | None = None
    # Coaching enrichment
    instructions: list[str] = []
    tips: list[str] = []
    instructions_source: Literal["catalog", "generated", "none"] = "none"
    last_performance: ExerciseLastPerformance | None = None
    suggested_weight_kg: float | None = None
    progression_reason: str | None = None
    # Voice-ready strings (already localised, no emoji)
    speech: str | None = None


class CoachWorkout(BaseModel):
    """A day's workout ready to render or guide."""

    plan_id: int | None = None
    schedule_id: int | None = None
    name: str
    description: str | None = None
    day_label: str | None = None
    day_index: int = 0
    days_total: int = 1
    scheduled_date: date_type | None = None
    completed: bool = False
    estimated_minutes: int | None = None
    total_sets: int = 0
    exercises: list[CoachExercise] = []
    speech: str | None = None


class CoachTraining(BaseModel):
    """The training decision for the day: what to do and why."""

    action: Literal[
        "planned_workout",
        "suggested_workout",
        "guided_active",
        "rest",
        "easy_cardio",
        "no_plan",
    ]
    title: str
    speech: str
    reasons: list[str] = []
    workout: CoachWorkout | None = None
    alternatives: list[str] = []


class WorkoutTodayResponse(BaseModel):
    date: date_type
    lang: str
    action: str
    workout: CoachWorkout | None = None
    speech: str
    recommendation_id: int | None = None


# ---------------------------------------------------------------------------
# Nutrition
# ---------------------------------------------------------------------------


class NutritionTargets(BaseModel):
    calories: float
    protein_g: float
    carbs_g: float
    fat_g: float
    water_ml: int
    bmr: float | None = None
    tdee: float | None = None
    goal: Literal["lose", "maintain", "gain"] = "maintain"
    activity_factor: float | None = None
    basis: str = "mifflin_st_jeor"


class NutritionTotals(BaseModel):
    calories: float = 0
    protein_g: float = 0
    carbs_g: float = 0
    fat_g: float = 0
    water_ml: int = 0


class MealItem(BaseModel):
    id: int
    meal_type: str
    product_name: str
    calories: float | None = None
    protein: float | None = None
    carbs: float | None = None
    fat: float | None = None
    portion_g: float | None = None
    time: datetime | None = None


class MealGroup(BaseModel):
    meal_type: str
    items: list[MealItem] = []
    calories: float = 0
    protein_g: float = 0
    carbs_g: float = 0
    fat_g: float = 0


class FoodSuggestion(BaseModel):
    product_name: str
    reason: str
    portion_g: float
    calories: float
    protein_g: float
    carbs_g: float
    fat_g: float
    source: Literal["history", "common", "off"] = "common"
    speech: str | None = None


class CoachNutrition(BaseModel):
    date: date_type
    lang: str
    targets: NutritionTargets
    totals: NutritionTotals
    remaining: NutritionTotals
    progress: dict[str, float] = {}
    meals: list[MealGroup] = []
    suggestions: list[FoodSuggestion] = []
    speech: str
    logged: bool = False


class QuickMealIn(BaseModel):
    """Voice/quick meal logging.

    Macros are optional: when omitted the server tries the built-in common
    food table (and OFF for barcodes); unknown products are logged with
    ``null`` macros instead of blocking the utterance.
    """

    product_name: str = Field(..., min_length=1, max_length=250)
    meal_type: Literal["breakfast", "lunch", "dinner", "snack"] = "snack"
    portion_g: float | None = Field(default=None, ge=0, le=5000)
    calories: float | None = Field(default=None, ge=0, le=10000)
    protein: float | None = Field(default=None, ge=0, le=2000)
    carbs: float | None = Field(default=None, ge=0, le=2000)
    fat: float | None = Field(default=None, ge=0, le=2000)
    barcode: str | None = Field(default=None, max_length=50)
    date: date_type | None = None
    lang: str | None = Field(default=None, max_length=10)
    client: str = Field(default="api", max_length=30)


class QuickMealResult(BaseModel):
    meal: MealItem
    matched: bool
    source: Literal["provided", "common", "off", "none"]
    nutrition: CoachNutrition | None = None
    speech: str


# ---------------------------------------------------------------------------
# Daily aggregate
# ---------------------------------------------------------------------------


class CoachTodayResponse(BaseModel):
    date: date_type
    lang: str
    generated_at: datetime
    model: str = "rules-v1"
    ttl_sec: int = 21600
    recommendation_id: int | None = None
    readiness: Readiness
    training: CoachTraining
    nutrition: CoachNutrition
    insights: list[CoachInsight] = []
    speech_brief: str


# ---------------------------------------------------------------------------
# Feedback
# ---------------------------------------------------------------------------


class FeedbackIn(BaseModel):
    recommendation_id: int | None = None
    client_event_id: str | None = Field(default=None, max_length=80)
    client: str = Field(default="api", max_length=30)
    event: Literal[
        "impression",
        "accepted",
        "started",
        "completed",
        "partial",
        "skipped",
        "snoozed",
        "dismissed",
        "rated",
    ]
    kind: str | None = Field(default=None, max_length=40)
    rating: int | None = Field(default=None, ge=1, le=5)
    payload: dict[str, Any] = {}
    context: dict[str, Any] = {}
    occurred_at: datetime | None = None


class FeedbackBulkIn(BaseModel):
    events: list[FeedbackIn] = Field(..., min_length=1, max_length=200)


class FeedbackAck(BaseModel):
    received: int
    ids: list[int] = []
    duplicated: int = 0


# ---------------------------------------------------------------------------
# Guided workout runtime (speaker / live coaching)
# ---------------------------------------------------------------------------


class GuidedStartIn(BaseModel):
    plan_id: int | None = None
    schedule_id: int | None = None
    day_label: str | None = Field(default=None, max_length=100)
    source: str = Field(default="api", max_length=30)
    client: str = Field(default="api", max_length=30)
    lang: str | None = Field(default=None, max_length=10)
    resume_active: bool = True


class GuidedSetIn(BaseModel):
    exercise_position: int | None = Field(default=None, ge=0)
    set_no: int | None = Field(default=None, ge=1)
    weight_kg: float | None = Field(default=None, ge=0, le=1000)
    reps: int | None = Field(default=None, ge=0, le=1000)
    rpe: float | None = Field(default=None, ge=0, le=10)
    completed: bool = True


class GuidedControlIn(BaseModel):
    action: Literal["next", "previous", "repeat", "pause", "resume"]
    lang: str | None = Field(default=None, max_length=10)


class GuidedSessionState(BaseModel):
    id: int
    status: Literal["active", "paused", "finished", "abandoned"]
    plan_id: int | None = None
    workout_session_id: int | None = None
    schedule_id: int | None = None
    day_label: str | None = None
    # Server clock + timing (authoritative for voice skill timers).
    server_time: datetime
    started_at: datetime
    elapsed_sec: int
    step_elapsed_sec: int = 0
    pause_total_sec: int = 0
    current_index: int
    exercises_count: int
    current_set_no: int
    # Rest countdown anchored to the last logged set.
    rest_s: int | None = None
    rest_ends_at: datetime | None = None
    rest_remaining_sec: int | None = None
    current_exercise: CoachExercise | None = None
    next_exercise: CoachExercise | None = None
    completed_sets: list[dict[str, Any]] = []
    sets_logged: int = 0
    speech: str | None = None
    lang: str = "en"

    model_config = ConfigDict(from_attributes=True)


class GuidedTiming(BaseModel):
    """Lightweight timing poll for a guided strength session."""

    guided_session_id: int
    status: Literal["active", "paused", "finished", "abandoned"]
    server_time: datetime
    started_at: datetime
    elapsed_sec: int
    step_started_at: datetime | None = None
    step_elapsed_sec: int = 0
    current_index: int
    current_set_no: int
    rest_s: int | None = None
    rest_ends_at: datetime | None = None
    rest_remaining_sec: int | None = None


class GuidedSetResult(BaseModel):
    state: GuidedSessionState
    logged_set: dict[str, Any]
    exercise_completed: bool = False
    next_action: Literal["another_set", "next_exercise", "finish"]
    speech: str


class GuidedFinishIn(BaseModel):
    comment: str | None = Field(default=None, max_length=1000)
    calories: float | None = Field(default=None, ge=0)
    rpe: float | None = Field(default=None, ge=0, le=10)
    lang: str | None = Field(default=None, max_length=10)


class GuidedFinishResult(BaseModel):
    guided_session_id: int
    workout_session_id: int | None = None
    duration_min: float
    sets_logged: int
    total_volume_kg: float
    speech: str


class GuidedAck(BaseModel):
    ok: bool = True
    id: int
    status: str
    speech: str | None = None


# ---------------------------------------------------------------------------
# Guided indoor activity (stationary bike / treadmill / rower / elliptical)
# ---------------------------------------------------------------------------


class ActivityInterval(BaseModel):
    """One structured interval step (warm-up, work, rest, cool-down)."""

    name: str | None = Field(default=None, max_length=100)
    duration_sec: int = Field(..., ge=5, le=6 * 3600)
    intensity: Literal["easy", "moderate", "hard", "max"] | None = None
    target_power_w: int | None = Field(default=None, ge=0, le=2000)
    target_hr_bpm: int | None = Field(default=None, ge=0, le=250)
    target_cadence: int | None = Field(default=None, ge=0, le=300)


class GuidedActivityStartIn(BaseModel):
    # Stable string codes; mapped to Endurain activity_type ints on finish.
    activity_type: Literal[
        "indoor_cycling",
        "treadmill_running",
        "indoor_walking",
        "rowing",
        "elliptical",
        "stair_stepper",
        "jump_rope",
        "other_indoor",
    ] = "indoor_cycling"
    name: str | None = Field(default=None, max_length=200)
    # Free timer when no target duration / intervals are given.
    target_duration_sec: int | None = Field(default=None, ge=30, le=12 * 3600)
    intervals: list[ActivityInterval] | None = Field(default=None, max_length=100)
    client: str = Field(default="speaker", max_length=30)
    lang: str | None = Field(default=None, max_length=10)
    resume_active: bool = True


class GuidedActivityMetricIn(BaseModel):
    """Optional metric/lap update the skill or device can report mid-session."""

    distance_m: float | None = Field(default=None, ge=0, le=1_000_000)
    calories: float | None = Field(default=None, ge=0, le=20000)
    avg_hr: int | None = Field(default=None, ge=0, le=250)
    max_hr: int | None = Field(default=None, ge=0, le=250)
    cadence: int | None = Field(default=None, ge=0, le=400)
    power_w: int | None = Field(default=None, ge=0, le=3000)
    lap: bool = False
    note: str | None = Field(default=None, max_length=500)


class GuidedActivityControlIn(BaseModel):
    action: Literal["pause", "resume", "next_interval", "previous_interval", "repeat_interval"]
    lang: str | None = Field(default=None, max_length=10)


class GuidedActivityFinishIn(BaseModel):
    distance_m: float | None = Field(default=None, ge=0, le=1_000_000)
    calories: int | None = Field(default=None, ge=0, le=20000)
    avg_hr: int | None = Field(default=None, ge=0, le=250)
    max_hr: int | None = Field(default=None, ge=0, le=250)
    avg_cadence: int | None = Field(default=None, ge=0, le=400)
    avg_power: int | None = Field(default=None, ge=0, le=3000)
    rpe: int | None = Field(default=None, ge=1, le=10)
    feeling: int | None = Field(default=None, ge=1, le=5)
    note: str | None = Field(default=None, max_length=1000)
    lang: str | None = Field(default=None, max_length=10)


class GuidedActivityState(BaseModel):
    id: int
    status: Literal["active", "paused", "finished", "abandoned"]
    activity_type: str
    name: str | None = None
    server_time: datetime
    started_at: datetime
    elapsed_sec: int
    pause_total_sec: int = 0
    target_duration_sec: int | None = None
    remaining_sec: int | None = None
    intervals: list[ActivityInterval] = []
    interval_index: int = 0
    interval_elapsed_sec: int = 0
    interval_remaining_sec: int | None = None
    current_interval: ActivityInterval | None = None
    metrics: dict[str, Any] = {}
    laps: list[dict[str, Any]] = []
    activity_id: int | None = None
    speech: str | None = None
    lang: str = "en"


class GuidedActivityFinishResult(BaseModel):
    guided_activity_id: int
    activity_id: int | None = None
    duration_sec: int
    distance_m: float | None = None
    calories: int | None = None
    speech: str


# ---------------------------------------------------------------------------
# Voice
# ---------------------------------------------------------------------------


class VoiceAskIn(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)
    session_id: int | None = None
    lang: str | None = Field(default=None, max_length=10)
    client: str = Field(default="speaker", max_length=30)
    # Optional speaker/device context (room, device id, ...).
    context: dict[str, Any] = {}


class VoiceAskOut(BaseModel):
    intent: str
    confidence: float = 1.0
    speech: str
    data: dict[str, Any] | None = None
    action: str | None = None
    session_id: int | None = None
    lang: str

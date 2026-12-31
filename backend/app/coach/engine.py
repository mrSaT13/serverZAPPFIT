"""Daily coach orchestration: readiness + training + nutrition + insights."""

from __future__ import annotations

from datetime import UTC, datetime
from datetime import date as date_type
from typing import Any

from sqlalchemy.orm import Session

from coach import i18n, nutrition_engine, training_engine
from coach import schemas as coach_schemas

MODEL_VERSION = "rules-v1"
TODAY_TTL_SEC = 6 * 3600


def nutrition_insights(
    nutrition: coach_schemas.CoachNutrition,
    lang: str,
) -> list[coach_schemas.CoachInsight]:
    """Cross-check intake against the day's targets."""
    insights: list[coach_schemas.CoachInsight] = []

    protein_target = nutrition.targets.protein_g
    protein = nutrition.totals.protein_g
    if protein_target >= 60 and protein < protein_target * 0.6:
        remaining = max(0, round(protein_target - protein))
        insights.append(
            coach_schemas.CoachInsight(
                code="protein_gap",
                severity="warning",
                title=i18n.t(lang, "insight_protein_title"),
                message=i18n.t(lang, "insight_protein_gap", grams=remaining),
                data={"protein_g": round(protein, 1), "target_g": round(protein_target)},
            )
        )

    over = nutrition.totals.calories - nutrition.targets.calories
    if over > 100:
        insights.append(
            coach_schemas.CoachInsight(
                code="calorie_surplus",
                severity="warning",
                title=i18n.t(lang, "insight_calorie_title"),
                message=i18n.t(lang, "insight_calorie_over", kcal=round(over)),
                data={"calories": round(nutrition.totals.calories), "target": round(nutrition.targets.calories)},
            )
        )

    water_target = nutrition.targets.water_ml
    water = nutrition.totals.water_ml
    if water_target and water < water_target * 0.6:
        insights.append(
            coach_schemas.CoachInsight(
                code="water_low",
                severity="info",
                title=i18n.t(lang, "insight_water_title"),
                message=i18n.t(lang, "insight_water_low", ml=max(0, water_target - water)),
                data={"water_ml": water, "target_ml": water_target},
            )
        )

    return insights


def _brief(
    lang: str,
    readiness: coach_schemas.Readiness,
    training: coach_schemas.CoachTraining,
    nutrition: coach_schemas.CoachNutrition,
) -> str:
    parts = [
        i18n.t(lang, "brief_greeting"),
        i18n.t(
            lang,
            "brief_readiness",
            score=readiness.score,
            readiness_label=readiness.label,
        ),
    ]
    if training.workout is not None:
        workout = training.workout
        parts.append(
            i18n.t(
                lang,
                "brief_workout",
                workout_name=workout.name,
                exercises_count=len(workout.exercises),
                minutes=workout.estimated_minutes or 30,
            )
        )
    else:
        parts.append(i18n.t(lang, "brief_no_workout"))

    if lang == "ru":
        nutrition_summary = (
            f"{round(nutrition.totals.calories)}/{round(nutrition.targets.calories)} ккал, "
            f"белок {round(nutrition.totals.protein_g)}/{round(nutrition.targets.protein_g)} г"
        )
    else:
        nutrition_summary = (
            f"{round(nutrition.totals.calories)}/{round(nutrition.targets.calories)} kcal, "
            f"protein {round(nutrition.totals.protein_g)}/{round(nutrition.targets.protein_g)} g"
        )
    parts.append(i18n.t(lang, "brief_nutrition", nutrition_summary=nutrition_summary))
    return " ".join(parts)


def build_today(
    db: Session,
    user: Any,
    lang: str,
    today: date_type | None = None,
) -> coach_schemas.CoachTodayResponse:
    """Assemble the full daily coach bundle (no persistence here)."""
    day = today or date_type.today()
    readiness = training_engine.compute_readiness(db, user, day, lang)
    training = training_engine.build_training(db, user, lang, day, readiness)
    nutrition = nutrition_engine.build_nutrition(db, user, lang, day)
    insights = training_engine.training_insights(readiness, lang) + nutrition_insights(nutrition, lang)
    brief = _brief(lang, readiness, training, nutrition)

    return coach_schemas.CoachTodayResponse(
        date=day,
        lang=lang,
        generated_at=datetime.now(UTC),
        model=MODEL_VERSION,
        ttl_sec=TODAY_TTL_SEC,
        readiness=readiness,
        training=training,
        nutrition=nutrition,
        insights=insights,
        speech_brief=brief,
    )

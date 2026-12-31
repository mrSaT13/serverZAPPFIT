"""Deterministic nutrition coaching engine.

Responsibilities:
- daily energy/macro targets (Mifflin-St Jeor BMR, activity factor, goal),
- today's intake aggregation grouped by meal,
- water tracking,
- portion-aware food suggestions from the user's history and a small built-in
  common-food table (so voice logging works before any OFF lookup),
- speech strings for the speaker skill.

The math is pure where possible (``bmr_mifflin`` / ``macro_targets``) so it can
be unit tested without a database.
"""

from __future__ import annotations

import re
from datetime import date as date_type
from datetime import timedelta
from typing import Any

from sqlalchemy import func as sa_func
from sqlalchemy import select
from sqlalchemy.orm import Session

import health.health_targets.models as health_targets_models
import health.health_water.models as health_water_models
import health.health_weight.crud as health_weight_crud
import nutrition.crud as nutrition_crud
import nutrition.schema as nutrition_schema
from coach import i18n
from coach import schemas as coach_schemas

# ---------------------------------------------------------------------------
# Built-in common foods (per 100 g). Small, generic and offline on purpose.
# ---------------------------------------------------------------------------

# Each entry: id, ru/en display names, match aliases, kcal/P/C/F per 100 g,
# default voice portion in grams.
COMMON_FOODS: tuple[dict[str, Any], ...] = (
    {
        "id": "chicken_breast",
        "name_ru": "Куриная грудка",
        "name_en": "Chicken breast",
        "aliases_ru": ("куриная грудка", "курица", "грудка куриная", "филе курицы", "куриное филе"),
        "aliases_en": ("chicken breast", "chicken", "chicken fillet"),
        "kcal": 110,
        "protein": 23.0,
        "carbs": 0.0,
        "fat": 1.2,
        "portion_g": 200,
    },
    {
        "id": "turkey_fillet",
        "name_ru": "Филе индейки",
        "name_en": "Turkey fillet",
        "aliases_ru": ("индейка", "филе индейки", "грудка индейки"),
        "aliases_en": ("turkey", "turkey fillet"),
        "kcal": 120,
        "protein": 24.0,
        "carbs": 0.0,
        "fat": 2.0,
        "portion_g": 200,
    },
    {
        "id": "cottage_cheese_5",
        "name_ru": "Творог 5%",
        "name_en": "Cottage cheese 5%",
        "aliases_ru": ("творог", "творог 5", "творог пятипроцентный"),
        "aliases_en": ("cottage cheese", "curd cheese"),
        "kcal": 121,
        "protein": 17.0,
        "carbs": 1.8,
        "fat": 5.0,
        "portion_g": 150,
    },
    {
        "id": "cottage_cheese_0",
        "name_ru": "Творог обезжиренный",
        "name_en": "Low-fat cottage cheese",
        "aliases_ru": ("обезжиренный творог", "творог 0", "творог нулевой"),
        "aliases_en": ("low fat cottage cheese", "fat free cottage cheese"),
        "kcal": 79,
        "protein": 18.0,
        "carbs": 1.8,
        "fat": 0.3,
        "portion_g": 150,
    },
    {
        "id": "eggs",
        "name_ru": "Куриные яйца",
        "name_en": "Eggs",
        "aliases_ru": ("яйца", "яйцо", "куриные яйца", "омлет", "яичница"),
        "aliases_en": ("egg", "eggs", "omelette", "omelet"),
        "kcal": 155,
        "protein": 13.0,
        "carbs": 1.1,
        "fat": 11.0,
        "portion_g": 100,
    },
    {
        "id": "tuna",
        "name_ru": "Тунец в собственном соку",
        "name_en": "Tuna in water",
        "aliases_ru": ("тунец", "тунец консервированный", "тунец в собственном соку"),
        "aliases_en": ("tuna", "canned tuna"),
        "kcal": 116,
        "protein": 25.5,
        "carbs": 0.0,
        "fat": 1.0,
        "portion_g": 140,
    },
    {
        "id": "greek_yogurt",
        "name_ru": "Греческий йогурт",
        "name_en": "Greek yogurt",
        "aliases_ru": ("греческий йогурт", "йогурт греческий", "белый йогурт"),
        "aliases_en": ("greek yogurt", "greek yoghurt"),
        "kcal": 73,
        "protein": 10.0,
        "carbs": 3.6,
        "fat": 2.0,
        "portion_g": 170,
    },
    {
        "id": "oatmeal",
        "name_ru": "Овсяная каша (сухие хлопья)",
        "name_en": "Oatmeal (dry oats)",
        "aliases_ru": ("овсянка", "овсяная каша", "геркулес", "овсяные хлопья"),
        "aliases_en": ("oatmeal", "oats", "porridge"),
        "kcal": 370,
        "protein": 13.0,
        "carbs": 62.0,
        "fat": 7.0,
        "portion_g": 60,
    },
    {
        "id": "rice",
        "name_ru": "Рис (сухой)",
        "name_en": "Rice (dry)",
        "aliases_ru": ("рис", "рис белый", "рис сухой"),
        "aliases_en": ("rice", "white rice"),
        "kcal": 360,
        "protein": 7.0,
        "carbs": 79.0,
        "fat": 0.5,
        "portion_g": 80,
    },
    {
        "id": "buckwheat",
        "name_ru": "Гречка (сухая)",
        "name_en": "Buckwheat (dry)",
        "aliases_ru": ("гречка", "гречневая каша", "греча"),
        "aliases_en": ("buckwheat", "kasha"),
        "kcal": 343,
        "protein": 13.0,
        "carbs": 72.0,
        "fat": 3.0,
        "portion_g": 80,
    },
    {
        "id": "banana",
        "name_ru": "Банан",
        "name_en": "Banana",
        "aliases_ru": ("банан", "бананы"),
        "aliases_en": ("banana", "bananas"),
        "kcal": 89,
        "protein": 1.1,
        "carbs": 23.0,
        "fat": 0.3,
        "portion_g": 120,
    },
    {
        "id": "apple",
        "name_ru": "Яблоко",
        "name_en": "Apple",
        "aliases_ru": ("яблоко", "яблоки"),
        "aliases_en": ("apple", "apples"),
        "kcal": 52,
        "protein": 0.3,
        "carbs": 14.0,
        "fat": 0.2,
        "portion_g": 150,
    },
    {
        "id": "potato",
        "name_ru": "Картофель отварной",
        "name_en": "Boiled potato",
        "aliases_ru": ("картофель", "картошка", "отварной картофель", "пюре"),
        "aliases_en": ("potato", "boiled potato", "mashed potato"),
        "kcal": 82,
        "protein": 2.0,
        "carbs": 17.0,
        "fat": 0.4,
        "portion_g": 200,
    },
    {
        "id": "salmon",
        "name_ru": "Лосось",
        "name_en": "Salmon",
        "aliases_ru": ("лосось", "сёмга", "семга", "красная рыба"),
        "aliases_en": ("salmon",),
        "kcal": 208,
        "protein": 20.0,
        "carbs": 0.0,
        "fat": 13.0,
        "portion_g": 150,
    },
    {
        "id": "white_fish",
        "name_ru": "Белая рыба (треска)",
        "name_en": "White fish (cod)",
        "aliases_ru": ("треска", "белая рыба", "минтай", "пикша"),
        "aliases_en": ("cod", "white fish", "pollock"),
        "kcal": 82,
        "protein": 18.0,
        "carbs": 0.0,
        "fat": 0.7,
        "portion_g": 180,
    },
    {
        "id": "tofu",
        "name_ru": "Тофу",
        "name_en": "Tofu",
        "aliases_ru": ("тофу", "соевый сыр"),
        "aliases_en": ("tofu",),
        "kcal": 76,
        "protein": 8.0,
        "carbs": 1.9,
        "fat": 4.8,
        "portion_g": 150,
    },
    {
        "id": "milk",
        "name_ru": "Молоко 2.5%",
        "name_en": "Milk 2.5%",
        "aliases_ru": ("молоко",),
        "aliases_en": ("milk",),
        "kcal": 52,
        "protein": 3.0,
        "carbs": 4.7,
        "fat": 2.5,
        "portion_g": 250,
    },
    {
        "id": "kefir",
        "name_ru": "Кефир 2.5%",
        "name_en": "Kefir 2.5%",
        "aliases_ru": ("кефир",),
        "aliases_en": ("kefir",),
        "kcal": 50,
        "protein": 3.0,
        "carbs": 4.0,
        "fat": 2.5,
        "portion_g": 250,
    },
    {
        "id": "bread_whole_grain",
        "name_ru": "Цельнозерновой хлеб",
        "name_en": "Whole-grain bread",
        "aliases_ru": ("хлеб", "цельнозерновой хлеб", "хлебцы"),
        "aliases_en": ("bread", "whole grain bread", "toast"),
        "kcal": 240,
        "protein": 9.0,
        "carbs": 45.0,
        "fat": 3.0,
        "portion_g": 60,
    },
    {
        "id": "vegetables",
        "name_ru": "Овощи (огурец, помидор, салат)",
        "name_en": "Vegetables (cucumber, tomato, salad)",
        "aliases_ru": ("овощи", "огурец", "огурцы", "помидор", "помидоры", "салат", "зелень"),
        "aliases_en": ("vegetables", "cucumber", "tomato", "salad", "greens"),
        "kcal": 20,
        "protein": 1.0,
        "carbs": 3.5,
        "fat": 0.2,
        "portion_g": 200,
    },
    {
        "id": "nuts",
        "name_ru": "Орехи",
        "name_en": "Nuts",
        "aliases_ru": ("орехи", "миндаль", "грецкие орехи", "арахис"),
        "aliases_en": ("nuts", "almonds", "walnuts", "peanuts"),
        "kcal": 600,
        "protein": 20.0,
        "carbs": 20.0,
        "fat": 50.0,
        "portion_g": 30,
    },
    {
        "id": "protein_powder",
        "name_ru": "Протеиновый порошок",
        "name_en": "Protein powder",
        "aliases_ru": ("протеин", "протеиновый коктейль", "протеиновый порошок"),
        "aliases_en": ("protein powder", "whey", "protein shake"),
        "kcal": 380,
        "protein": 80.0,
        "carbs": 5.0,
        "fat": 3.0,
        "portion_g": 30,
    },
)

_MEAL_ORDER = {"breakfast": 0, "lunch": 1, "dinner": 2, "snack": 3}


# ---------------------------------------------------------------------------
# Pure math
# ---------------------------------------------------------------------------


def age_from_birthdate(birthdate: date_type | None, today: date_type | None = None) -> int | None:
    if not birthdate:
        return None
    today = today or date_type.today()
    return today.year - birthdate.year - ((today.month, today.day) < (birthdate.month, birthdate.day))


def bmr_mifflin(weight_kg: float, height_cm: float, age: int, gender: str | None) -> float:
    """Mifflin-St Jeor resting energy expenditure (kcal/day)."""
    g = (gender or "unspecified").lower()
    if g == "male":
        offset = 5
    elif g == "female":
        offset = -161
    else:
        offset = -78  # midpoint for unspecified
    return max(0.0, 10 * weight_kg + 6.25 * height_cm - 5 * age + offset)


def activity_factor(active_days_7d: int, avg_daily_tss_7d: float) -> float:
    """Conservative activity factor from the last 7 days of training."""
    if active_days_7d >= 4 or avg_daily_tss_7d >= 70:
        return 1.5
    if active_days_7d >= 2 or avg_daily_tss_7d >= 35:
        return 1.4
    return 1.3


def macro_targets(
    tdee: float,
    weight_kg: float,
    goal: str,
) -> tuple[float, float, float, float]:
    """Return (calories, protein_g, fat_g, carbs_g) for a goal."""
    if goal == "lose":
        calories = tdee * 0.82
        protein_per_kg = 2.0
    elif goal == "gain":
        calories = tdee * 1.10
        protein_per_kg = 1.8
    else:
        calories = tdee
        protein_per_kg = 1.8
    protein_g = weight_kg * protein_per_kg
    fat_g = weight_kg * 0.8
    carbs_g = max(0.0, (calories - protein_g * 4 - fat_g * 9) / 4)
    return round(calories), round(protein_g), round(fat_g), round(carbs_g)


def goal_from_target_weight(current_kg: float | None, target_kg: float | None) -> str:
    if not current_kg or not target_kg:
        return "maintain"
    if current_kg - target_kg >= 2:
        return "lose"
    if target_kg - current_kg >= 2:
        return "gain"
    return "maintain"


def _lcp_len(a: str, b: str) -> int:
    """Longest common prefix length (Russian inflection-tolerant stem match)."""
    n = 0
    for x, y in zip(a, b, strict=False):
        if x != y:
            break
        n += 1
    return n


def _token_matches(alias_token: str, text_tokens: list[str]) -> bool:
    """True if some text token is the same word in another grammatical form."""
    a = alias_token.lower()
    if len(a) < 3:
        return any(a == t for t in text_tokens)
    # Exact prefix covers most suffix inflections (риса/рисом, бананы).
    need = min(5, max(3, len(a) - 2))
    for t in text_tokens:
        if t == a or t.startswith(a) or (a.startswith(t) and len(t) >= 3):
            return True
        if _lcp_len(a, t) >= need:
            return True
    return False


def match_common_food(text: str, lang: str = "ru") -> dict[str, Any] | None:
    """Match a free-text food phrase to the built-in table.

    Uses exact substring first, then inflection-tolerant token stems so Russian
    accusative forms ("куриную грудку") still match dictionary ("куриная
    грудка"). Multi-word aliases must match every content token.
    """
    if not text:
        return None
    normalized = re.sub(r"[^a-zа-яё0-9 ]", " ", text.lower().replace("ё", "е"))
    compact = re.sub(r"\s+", " ", normalized).strip()
    padded = f" {compact} "

    # Fast path: exact alias substring (strongest signal).
    best_exact: tuple[int, dict[str, Any]] | None = None
    for food in COMMON_FOODS:
        aliases = list(food["aliases_ru"]) + list(food["aliases_en"])
        for alias in aliases:
            a = alias.lower().replace("ё", "е")
            if len(a) >= 3 and (f" {a} " in padded or a in compact):
                score = len(a)
                if best_exact is None or score > best_exact[0]:
                    best_exact = (score, food)
    if best_exact is not None:
        return best_exact[1]

    # Stem/token fallback for inflected or re-ordered phrases.
    text_tokens = [tok for tok in compact.split() if len(tok) >= 3 and not tok.isdigit()]
    if not text_tokens:
        return None

    best: tuple[int, int, dict[str, Any]] | None = None  # (matched_tokens, alias_len, food)
    for food in COMMON_FOODS:
        aliases = list(food["aliases_ru"]) + list(food["aliases_en"])
        for alias in aliases:
            alias_tokens = [w for w in re.split(r"\s+", alias.lower().replace("ё", "е")) if len(w) >= 3]
            if not alias_tokens:
                continue
            matched = sum(1 for w in alias_tokens if _token_matches(w, text_tokens))
            if matched == len(alias_tokens):
                score = (matched, len(alias))
                if best is None or score > (best[0], best[1]):
                    best = (matched, len(alias), food)
    return best[2] if best else None


def scale_food(food: dict[str, Any], grams: float) -> dict[str, float]:
    """Macros for ``grams`` of a per-100g food entry."""
    factor = max(0.0, grams) / 100.0
    return {
        "calories": round(food["kcal"] * factor, 1),
        "protein": round(food["protein"] * factor, 1),
        "carbs": round(food["carbs"] * factor, 1),
        "fat": round(food["fat"] * factor, 1),
    }


def _food_name(food: dict[str, Any], lang: str) -> str:
    return food["name_ru"] if lang == "ru" else food["name_en"]


# ---------------------------------------------------------------------------
# Database-backed assembly
# ---------------------------------------------------------------------------


def _current_weight(db: Session, user: Any) -> float | None:
    latest = health_weight_crud.get_latest_weight_by_user_id(user.id, db)
    if latest is not None and latest.weight is not None:
        return float(latest.weight)
    if getattr(user, "weight", None):
        return float(user.weight)
    return None


def _activity_last_7d(db: Session, user_id: int, today: date_type) -> tuple[int, float]:
    """Return (active days, average daily TSS) over the last 7 days."""
    try:
        import activities.activity.models as activity_models
        from activities.activity.training_metrics import estimate_activity_tss

        start = today - timedelta(days=6)
        rows = list(
            db.scalars(
                select(activity_models.Activity).where(
                    activity_models.Activity.user_id == user_id,
                    sa_func.date(activity_models.Activity.start_time) >= start,
                    sa_func.date(activity_models.Activity.start_time) <= today,
                )
            ).all()
        )
        days: set[date_type] = set()
        tss_total = 0.0
        for row in rows:
            if row.start_time is not None:
                days.add(row.start_time.date())
            tss_total += estimate_activity_tss(row)
        return len(days), round(tss_total / 7.0, 1)
    except Exception:
        return 0, 0.0


def _water_total(db: Session, user_id: int, day: date_type) -> int:
    try:
        value = db.scalar(
            select(sa_func.coalesce(sa_func.sum(health_water_models.HealthWater.amount_ml), 0)).where(
                health_water_models.HealthWater.user_id == user_id,
                health_water_models.HealthWater.date == day,
            )
        )
        return int(float(value or 0))
    except Exception:
        return 0


def _targets(db: Session, user: Any, lang: str, today: date_type) -> coach_schemas.NutritionTargets:
    weight = _current_weight(db, user)
    height = float(user.height) if getattr(user, "height", None) else None
    age = age_from_birthdate(getattr(user, "birthdate", None), today)

    target_row = db.scalars(
        select(health_targets_models.HealthTargets).where(health_targets_models.HealthTargets.user_id == user.id)
    ).first()
    target_weight = float(target_row.weight) if target_row and target_row.weight is not None else None
    water_target = int(float(target_row.water_ml)) if target_row and target_row.water_ml else None

    goal = goal_from_target_weight(weight, target_weight)

    bmr = None
    tdee = None
    factor = None
    if weight and height and age is not None:
        bmr = bmr_mifflin(weight, height, age, getattr(user, "gender", None))
        active_days, avg_tss = _activity_last_7d(db, user.id, today)
        factor = activity_factor(active_days, avg_tss)
        tdee = bmr * factor
        calories, protein, fat, carbs = macro_targets(tdee, weight, goal)
    else:
        # No body metrics yet: conservative generic targets.
        calories, protein, fat, carbs = 2200, 120, 70, 260

    if water_target is None:
        water_target = int(min(4500, max(1500, round((weight or 70) * 35 / 50) * 50)))

    return coach_schemas.NutritionTargets(
        calories=float(calories),
        protein_g=float(protein),
        carbs_g=float(carbs),
        fat_g=float(fat),
        water_ml=water_target,
        bmr=round(bmr) if bmr else None,
        tdee=round(tdee) if tdee else None,
        goal=goal,
        activity_factor=factor,
    )


def _meals_for_date(db: Session, user_id: int, day: date_type) -> list[coach_schemas.MealGroup]:
    rows = nutrition_crud.list_meal_logs(user_id, day.isoformat(), day.isoformat(), db)
    grouped: dict[str, list[Any]] = {k: [] for k in _MEAL_ORDER}
    for row in rows:
        grouped.setdefault(row.meal_type, []).append(row)
    groups: list[coach_schemas.MealGroup] = []
    for meal_type in ("breakfast", "lunch", "dinner", "snack"):
        items = grouped.get(meal_type, [])
        if not items:
            continue
        meal_items = [
            coach_schemas.MealItem(
                id=r.id,
                meal_type=r.meal_type,
                product_name=r.product_name,
                calories=r.calories,
                protein=r.protein,
                carbs=r.carbs,
                fat=r.fat,
                portion_g=r.portion_g,
                time=getattr(r, "created_at", None),
            )
            for r in items
        ]
        groups.append(
            coach_schemas.MealGroup(
                meal_type=meal_type,
                items=meal_items,
                calories=round(sum(i.calories or 0 for i in meal_items), 1),
                protein_g=round(sum(i.protein or 0 for i in meal_items), 1),
                carbs_g=round(sum(i.carbs or 0 for i in meal_items), 1),
                fat_g=round(sum(i.fat or 0 for i in meal_items), 1),
            )
        )
    return groups


def _suggestions(
    db: Session,
    user_id: int,
    lang: str,
    targets: coach_schemas.NutritionTargets,
    totals: coach_schemas.NutritionTotals,
) -> list[coach_schemas.FoodSuggestion]:
    remaining_cal = targets.calories - totals.calories
    remaining_protein = targets.protein_g - totals.protein_g
    out: list[coach_schemas.FoodSuggestion] = []

    def from_common(
        food: dict[str, Any], target_protein: float | None = None, target_kcal: float | None = None
    ) -> coach_schemas.FoodSuggestion | None:
        per100_kcal = food["kcal"]
        if target_protein is not None and food["protein"] > 0:
            grams = target_protein / food["protein"] * 100
        elif target_kcal is not None and per100_kcal > 0:
            grams = target_kcal / per100_kcal * 100
        else:
            grams = food["portion_g"]
        # Never suggest a portion that blows the remaining calorie budget by >15%.
        macros = scale_food(food, grams)
        if remaining_cal > 0 and macros["calories"] > remaining_cal * 1.15 and target_kcal is None:
            grams = max(20.0, remaining_cal / per100_kcal * 100)
            macros = scale_food(food, grams)
        if grams < 15:
            return None
        name = _food_name(food, lang)
        speech = (
            f"{name} {round(grams)} "
            + ("грамм" if lang == "ru" else "g")
            + f" — {round(macros['calories'])} "
            + ("ккал" if lang == "ru" else "kcal")
        )
        return coach_schemas.FoodSuggestion(
            product_name=name,
            reason="protein" if (target_protein or 0) > 0 else "balanced",
            portion_g=round(grams),
            calories=macros["calories"],
            protein_g=macros["protein"],
            carbs_g=macros["carbs"],
            fat_g=macros["fat"],
            source="common",
            speech=speech,
        )

    # 1) Over target: light swaps first.
    if remaining_cal <= -100:
        for food_id in ("vegetables", "chicken_breast", "cottage_cheese_0"):
            food = next((f for f in COMMON_FOODS if f["id"] == food_id), None)
            if food:
                sug = from_common(food, target_kcal=120)
                if sug:
                    sug.reason = "lighter_swap"
                    out.append(sug)
        return out[:3]

    # 2) Protein gap: protein-dense common foods.
    if remaining_protein >= 15:
        protein_foods = sorted(COMMON_FOODS, key=lambda f: f["protein"], reverse=True)
        for food in protein_foods:
            if len(out) >= 3:
                break
            sug = from_common(food, target_protein=min(35.0, max(20.0, remaining_protein)))
            if sug:
                out.append(sug)

    # 3) Fill remaining calories with history favourites / balanced foods.
    if remaining_cal >= 250 and len(out) < 3:
        try:
            history = nutrition_crud.recent_foods(user_id, None, 8, db)
        except Exception:
            history = []
        for item in history:
            if len(out) >= 3:
                break
            portion = item.portion_g or 0
            if portion and item.calories:
                per100 = {
                    "kcal": float(item.calories) / portion * 100,
                    "protein": float(item.protein or 0) / portion * 100,
                    "carbs": float(item.carbs or 0) / portion * 100,
                    "fat": float(item.fat or 0) / portion * 100,
                }
                target_kcal = min(450.0, max(150.0, remaining_cal / 3))
                grams = max(50.0, target_kcal / max(per100["kcal"], 1) * 100)
                factor = grams / 100
                out.append(
                    coach_schemas.FoodSuggestion(
                        product_name=item.product_name,
                        reason="frequent_food",
                        portion_g=round(grams),
                        calories=round(per100["kcal"] * factor, 1),
                        protein_g=round(per100["protein"] * factor, 1),
                        carbs_g=round(per100["carbs"] * factor, 1),
                        fat_g=round(per100["fat"] * factor, 1),
                        source="history",
                    )
                )
        for food_id in ("oatmeal", "rice", "banana", "eggs", "greek_yogurt"):
            if len(out) >= 3:
                break
            food = next((f for f in COMMON_FOODS if f["id"] == food_id), None)
            if food:
                sug = from_common(food, target_kcal=min(400.0, remaining_cal / 2))
                if sug and not any(s.product_name == sug.product_name for s in out):
                    out.append(sug)

    # 4) Small gap: a protein snack.
    if not out and remaining_protein > 0:
        food = next((f for f in COMMON_FOODS if f["id"] == "cottage_cheese_5"), None)
        if food:
            sug = from_common(food, target_protein=min(20.0, remaining_protein + 5))
            if sug:
                out.append(sug)

    return out[:3]


def build_nutrition(
    db: Session,
    user: Any,
    lang: str,
    target_date: date_type | None = None,
) -> coach_schemas.CoachNutrition:
    """Assemble the full nutrition card for one user/day."""
    day = target_date or date_type.today()
    agg = nutrition_crud.summary_for_date(user.id, day.isoformat(), db)
    water = _water_total(db, user.id, day)
    targets = _targets(db, user, lang, day)

    totals = coach_schemas.NutritionTotals(
        calories=round(float(agg.get("calories") or 0), 1),
        protein_g=round(float(agg.get("protein") or 0), 1),
        carbs_g=round(float(agg.get("carbs") or 0), 1),
        fat_g=round(float(agg.get("fat") or 0), 1),
        water_ml=water,
    )
    remaining = coach_schemas.NutritionTotals(
        calories=round(max(0.0, targets.calories - totals.calories), 1),
        protein_g=round(max(0.0, targets.protein_g - totals.protein_g), 1),
        carbs_g=round(max(0.0, targets.carbs_g - totals.carbs_g), 1),
        fat_g=round(max(0.0, targets.fat_g - totals.fat_g), 1),
        water_ml=max(0, targets.water_ml - water),
    )
    progress = {
        "calories": round(totals.calories / targets.calories, 3) if targets.calories else 0,
        "protein": round(totals.protein_g / targets.protein_g, 3) if targets.protein_g else 0,
        "carbs": round(totals.carbs_g / targets.carbs_g, 3) if targets.carbs_g else 0,
        "fat": round(totals.fat_g / targets.fat_g, 3) if targets.fat_g else 0,
        "water": round(water / targets.water_ml, 3) if targets.water_ml else 0,
    }
    meals = _meals_for_date(db, user.id, day)
    suggestions = _suggestions(db, user.id, lang, targets, totals)

    if totals.calories <= 0 and not meals:
        speech = i18n.t(lang, "nutrition_no_logs")
    else:
        speech = i18n.t(
            lang,
            "nutrition_totals",
            calories=round(totals.calories),
            target=round(targets.calories),
            protein=round(totals.protein_g),
            protein_target=round(targets.protein_g),
            fat=round(totals.fat_g),
            fat_target=round(targets.fat_g),
            carbs=round(totals.carbs_g),
            carbs_target=round(targets.carbs_g),
        )
        if totals.calories > targets.calories:
            speech += " " + i18n.t(lang, "nutrition_over", calories=round(totals.calories - targets.calories))
        else:
            speech += " " + i18n.t(
                lang,
                "nutrition_remaining",
                calories=round(remaining.calories),
                protein=round(remaining.protein_g),
                fat=round(remaining.fat_g),
                carbs=round(remaining.carbs_g),
            )
        speech += " " + i18n.t(lang, "nutrition_water", water=water, target=targets.water_ml)

    return coach_schemas.CoachNutrition(
        date=day,
        lang=lang,
        targets=targets,
        totals=totals,
        remaining=remaining,
        progress=progress,
        meals=meals,
        suggestions=suggestions,
        speech=speech,
        logged=bool(meals),
    )


def quick_log_meal(
    db: Session,
    user_id: int,
    *,
    product_name: str,
    meal_type: str = "snack",
    portion_g: float | None = None,
    calories: float | None = None,
    protein: float | None = None,
    carbs: float | None = None,
    fat: float | None = None,
    barcode: str | None = None,
    day: date_type | None = None,
    lang: str = "ru",
) -> tuple[Any, bool, str, str]:
    """Create one meal log from a quick/voice entry.

    Macro resolution order: explicit values, built-in common-food match, then
    a macro-less row. Returns ``(meal_row, matched, source, speech)``.
    """
    day = day or date_type.today()
    source = "none"
    matched = False
    name = product_name.strip()[:250]

    has_macros = calories is not None or protein is not None or carbs is not None or fat is not None
    if has_macros:
        source = "provided"
        portion = portion_g
    else:
        food = match_common_food(name, lang)
        if food is not None:
            matched = True
            source = "common"
            portion = portion_g or food["portion_g"]
            macros = scale_food(food, portion)
            calories = macros["calories"]
            protein = macros["protein"]
            carbs = macros["carbs"]
            fat = macros["fat"]
            name = _food_name(food, lang)
        else:
            portion = portion_g

    payload = nutrition_schema.MealLogCreate(
        date=day,
        meal_type=meal_type,  # type: ignore[arg-type]
        product_name=name,
        calories=round(calories, 1) if calories is not None else None,
        protein=round(protein, 1) if protein is not None else None,
        carbs=round(carbs, 1) if carbs is not None else None,
        fat=round(fat, 1) if fat is not None else None,
        portion_g=round(portion, 1) if portion is not None else None,
        off_barcode=barcode,
    )
    row = nutrition_crud.create_meal_log(user_id, payload, db)

    if calories is not None and portion:
        speech = i18n.t(
            lang,
            "meal_logged_speech",
            name=name,
            portion=round(portion),
            calories=round(calories),
        )
    else:
        speech = i18n.t(
            lang,
            "meal_logged_unknown_speech",
            name=name,
            portion=round(portion) if portion else 0,
        )
    return row, matched, source, speech

"""Localisation helpers for the coach module.

The coach speaks the user's language (``users.preferred_language``), with
Russian and English fully covered. Unknown language codes fall back to English
rather than leaking raw message keys into voice responses.

All user-facing coach strings live here on purpose: the voice skill reads the
``speech`` fields verbatim, so wording, number pluralisation and units must be
centralised and testable without a database.

The product rule for coach output is **text and icon names only — never emoji**.
"""

from __future__ import annotations

from typing import Any

# Languages with a complete coach message catalogue.
SUPPORTED_LANGUAGES = ("ru", "en")
DEFAULT_LANGUAGE = "en"

# ---------------------------------------------------------------------------
# Static dictionary localisation (wger snapshot uses English names/ids)
# ---------------------------------------------------------------------------

CATEGORY_NAMES_RU: dict[int, str] = {
    8: "Руки",
    9: "Ноги",
    10: "Пресс",
    11: "Грудь",
    12: "Спина",
    13: "Плечи",
    14: "Икры",
    15: "Кардио",
}

EQUIPMENT_NAMES_RU: dict[int, str] = {
    1: "Штанга",
    2: "Изогнутый гриф",
    3: "Гантели",
    4: "Коврик",
    5: "Фитбол",
    6: "Турник",
    7: "Собственный вес",
    8: "Скамья",
    9: "Наклонная скамья",
    10: "Гиря",
    11: "Эспандер",
    12: "Тросовый тренажёр",
    13: "Тренажёр",
    14: "Медицинбол",
    15: "Ролик для МФР",
    16: "Другое оборудование",
}

MUSCLE_NAMES_RU: dict[int, str] = {
    1: "Бицепс",
    2: "Плечи",
    3: "Передняя зубчатая мышца",
    4: "Грудные мышцы",
    5: "Трицепс",
    6: "Мышцы пресса",
    7: "Икроножные мышцы",
    8: "Ягодичные мышцы",
    9: "Трапециевидные мышцы",
    10: "Квадрицепс",
    11: "Бицепс бедра",
    12: "Широчайшие мышцы",
    13: "Плечевая мышца",
    14: "Косые мышцы живота",
    15: "Камбаловидная мышца",
    16: "Поясница",
    17: "Приводящие мышцы бедра",
    18: "Отводящие мышцы бедра",
    19: "Предплечья",
}

# Category-level technique cues used when an exercise has no localised
# description. They are deliberately generic and safe; the catalog's own
# description/tips always take precedence when present.
CATEGORY_CUES_RU: dict[int, tuple[str, ...]] = {
    8: (
        "Контролируйте движение без рывков, не раскачивайте снаряд.",
        "Держите запястья нейтрально, локти движутся по естественной траектории.",
    ),
    9: (
        "Держите спину прямой, колени движутся по направлению носков.",
        "Опускайтесь под контролем и мощно отталкивайтесь пятками.",
    ),
    10: (
        "Напрягайте пресс на всём протяжении, не задерживайте дыхание.",
        "Поясница прижата или сохраняет естественный прогиб без боли.",
    ),
    11: (
        "Сведите лопатки и опустите их, спина и таз стабильны.",
        "Опускайте снаряд к середине груди контролируемо, без отскока.",
    ),
    12: (
        "Начинайте движение со сведения лопаток, затем тяните локтями.",
        "Не округляйте поясницу, тяните вес к корпусу, а не руками.",
    ),
    13: (
        "Не поднимайте плечи к ушам, держите корпус стабильным.",
        "Контролируйте снаряд и в концентрической, и в эксцентрической фазе.",
    ),
    14: (
        "Двигайтесь в полной амплитуде, пауза в верхней точке.",
        "Колени и голеностоп стабильны, без заваливания внутрь.",
    ),
    15: (
        "Держите ровный темп и дыхание, при необходимости снизьте интенсивность.",
        "Следите за пульсом и самочувствием, пейте воду.",
    ),
}

CATEGORY_CUES_EN: dict[int, tuple[str, ...]] = {
    8: (
        "Control the movement without swinging the weight.",
        "Keep wrists neutral and elbows on a natural path.",
    ),
    9: (
        "Keep your back straight and knees tracking over your toes.",
        "Lower under control and drive through your heels.",
    ),
    10: (
        "Brace your core throughout and keep breathing.",
        "Keep the lower back stable in a pain-free position.",
    ),
    11: (
        "Retract and depress the shoulder blades; keep the torso stable.",
        "Lower the weight to mid-chest under control, no bouncing.",
    ),
    12: (
        "Start by squeezing the shoulder blades, then pull with the elbows.",
        "Avoid rounding the lower back; pull with the back, not only the arms.",
    ),
    13: (
        "Keep shoulders away from the ears and the torso stable.",
        "Control both the lifting and lowering phases.",
    ),
    14: (
        "Use the full range of motion and pause at the top.",
        "Keep knees and ankles stable.",
    ),
    15: (
        "Keep a steady pace and breathing; reduce intensity if needed.",
        "Watch your heart rate and hydration.",
    ),
}


# ---------------------------------------------------------------------------
# Message catalogue
# ---------------------------------------------------------------------------

MESSAGES: dict[str, dict[str, str]] = {
    "ru": {
        "lang_name": "русский",
        # Readiness
        "readiness_high": "Высокая готовность",
        "readiness_good": "Хорошая готовность",
        "readiness_moderate": "Умеренная готовность",
        "readiness_low": "Низкая готовность",
        "readiness_high_hint": "Можно проводить тяжёлую или высокоинтенсивную тренировку.",
        "readiness_good_hint": "Подойдёт плановая тренировка в рабочем темпе.",
        "readiness_moderate_hint": "Снизьте интенсивность или сделайте техническую сессию.",
        "readiness_low_hint": "Организм не восстановился. Лучше отдых, лёгкая прогулка или растяжка.",
        "factor_tsb_fresh": "Форма высокая: баланс нагрузки положительный.",
        "factor_tsb_fatigued": "Накоплено утомление: баланс нагрузки отрицательный.",
        "factor_acwr_safe": "Острая нагрузка в безопасной зоне.",
        "factor_acwr_high": "Острая нагрузка выше хронической: риск перегрузки.",
        "factor_sleep_good": "Сон достаточный.",
        "factor_sleep_low": "Сна меньше рекомендуемых 7 часов.",
        "factor_hrv_low": "Вариабельность пульса ниже обычного для вас уровня.",
        "factor_rhr_high": "Пульс покоя повышен относительно вашей нормы.",
        "factor_load_today": "Сегодня уже была нагрузка.",
        # Training actions
        "action_planned_workout": "Запланированная силовая тренировка",
        "action_suggested_workout": "Рекомендуемая силовая тренировка",
        "action_guided_active": "Тренировка уже идёт",
        "action_rest": "День восстановления",
        "action_easy_cardio": "Лёгкое кардио",
        "action_no_plan": "План тренировок не найден",
        "rest_reason_fatigue": "Высокая острая нагрузка и отрицательный баланс формы.",
        "rest_reason_sleep": "Мало сна: восстановление важнее нагрузки.",
        "rest_reason_default": "По плану сегодня день отдыха.",
        "easy_cardio_reason": "Форма позволяет активное восстановление: 20–40 минут в лёгком темпе.",
        "no_plan_hint": "Создайте план в приложении или попросите собрать его искусственный интеллект.",
        "day_label": "День {label}",
        "exercise_of": "Упражнение {index} из {total}",
        "sets_target": "Подходов: {sets}",
        "reps_target": "Повторения: {reps}",
        "rest_seconds": "Отдых: {seconds} секунд",
        "rest_minutes": "Отдых: {minutes} минут {seconds}",
        "suggested_weight": "Рекомендуемый вес: {weight} кг",
        "last_performance": "Прошлый раз: {weight} кг на {reps} повторений",
        "instructions_title": "Техника выполнения",
        "tips_title": "Советы",
        "estimated_duration": "Примерная длительность: {minutes} минут",
        "total_sets": "Всего подходов: {sets}",
        # Guided session / voice
        "session_started": "Тренировка начата. {exercise}",
        "session_resumed": "Продолжаем тренировку. {exercise}",
        "session_paused": "Тренировка на паузе.",
        "session_finished": "Тренировка завершена. Выполнено подходов: {sets}, объём: {volume} кг, время: {minutes} минут.",
        "session_abandoned": "Тренировка отменена.",
        "no_active_session": "Сейчас нет активной тренировки.",
        "no_workout_today": "На сегодня тренировка не запланирована.",
        "current_exercise_speech": "{name}. {sets_reps}. {rest}. {cue}",
        "next_exercise_speech": "Следующее упражнение: {name}. {sets_reps}.",
        "exercise_done_speech": "Упражнение завершено. {next}",
        "last_exercise_speech": "Это было последнее упражнение. Завершите тренировку, когда закончите подходы.",
        "elapsed_speech": "Тренировка идёт {duration}. Текущее упражнение: {name}.",
        "how_to_speech": "{name}. {cue}",
        "set_logged_speech": "Записал подход {set_no}: {weight} кг, {reps} повторений.",
        "set_logged_no_weight_speech": "Записал подход {set_no}: {reps} повторений.",
        # Nutrition
        "nutrition_title": "Питание за сегодня",
        "nutrition_no_logs": "Сегодня записей о еде пока нет.",
        "nutrition_totals": "Калории: {calories} из {target}. Белки: {protein} из {protein_target} г. Жиры: {fat} из {fat_target} г. Углеводы: {carbs} из {carbs_target} г.",
        "nutrition_remaining": "Осталось: {calories} ккал, белков {protein} г, жиров {fat} г, углеводов {carbs} г.",
        "nutrition_over": "Дневная цель по калориям уже превышена на {calories} ккал.",
        "nutrition_water": "Вода: {water} мл из {target} мл.",
        "meal_logged_speech": "Записал: {name}, {portion} грамм, {calories} ккал.",
        "meal_logged_unknown_speech": "Записал {name}, {portion} грамм без данных о калориях. Можно уточнить в приложении.",
        "food_not_recognised": "Не смог определить продукт. Назовите его ещё раз или добавьте в приложении.",
        # Brief
        "brief_greeting": "Добрый день.",
        "brief_no_workout": "Сегодня день восстановления.",
        "brief_workout": "Сегодня {workout_name}. {exercises_count} упражнений, примерно {minutes} минут.",
        "brief_nutrition": "По питанию: {nutrition_summary}",
        "brief_readiness": "Готовность {score} из 100. {readiness_label}.",
        # Voice help / fallback
        "help_text": (
            "Я могу рассказать про тренировку на сегодня, текущее упражнение и технику, "
            "засечь время, записать подход, вести тренировку по шагам, "
            "сообщить, сколько калорий и белка вы сегодня съели, "
            "и записать еду. Скажите: что сегодня на тренировке, "
            "какое упражнение, как делать, сколько времени, "
            "следующее упражнение, я съел куриную грудку 200 грамм, "
            "сколько я съел сегодня, или закончить тренировку."
        ),
        "fallback_text": "Не совсем понял. Спросите, что сегодня на тренировке, сколько я съел, или скажите «помощь».",
        "not_implemented_text": "Это действие пока доступно в приложении, но скоро появится и здесь.",
        "error_text": "Не получилось выполнить запрос. Попробуйте ещё раз или откройте приложение.",
        "feedback_thanks": "Спасибо, отметка сохранена.",
        "insight_protein_gap": "Белка сегодня меньше цели: осталось {grams} г.",
        "insight_calorie_over": "Калорийность сегодня выше цели на {kcal} ккал.",
        "insight_water_low": "Воды сегодня меньше нормы: осталось {ml} мл.",
        "insight_protein_title": "Недостаток белка",
        "insight_calorie_title": "Перебор калорий",
        "insight_water_title": "Мало воды",
        "act_started": "Начинаем: {name}. {detail}",
        "act_target_minutes": "Планируемая длительность {minutes} минут.",
        "act_free": "Таймер свободной тренировки запущен.",
        "act_interval_now": "Текущий интервал: {name}.",
        "act_paused": "Активность на паузе.",
        "act_resumed": "Продолжаем.",
        "act_finished": "Активность сохранена. Длительность: {duration}.",
        "act_no_active": "Сейчас нет активной домашней тренировки.",
        "act_lap": "Круг отмечен.",
    },
    "en": {
        "lang_name": "English",
        "readiness_high": "High readiness",
        "readiness_good": "Good readiness",
        "readiness_moderate": "Moderate readiness",
        "readiness_low": "Low readiness",
        "readiness_high_hint": "A hard or high-intensity session is appropriate.",
        "readiness_good_hint": "A planned working session fits today.",
        "readiness_moderate_hint": "Lower the intensity or do a technique session.",
        "readiness_low_hint": "Recovery is incomplete. Prefer rest, an easy walk or stretching.",
        "factor_tsb_fresh": "Good form: the load balance is positive.",
        "factor_tsb_fatigued": "Accumulated fatigue: the load balance is negative.",
        "factor_acwr_safe": "Acute load is in the safe zone.",
        "factor_acwr_high": "Acute load is above chronic load: overload risk.",
        "factor_sleep_good": "Sleep duration is adequate.",
        "factor_sleep_low": "Sleep is below the recommended 7 hours.",
        "factor_hrv_low": "Heart-rate variability is below your usual level.",
        "factor_rhr_high": "Resting heart rate is elevated versus your baseline.",
        "factor_load_today": "There was already a session today.",
        "action_planned_workout": "Planned strength workout",
        "action_suggested_workout": "Suggested strength workout",
        "action_guided_active": "A guided workout is already active",
        "action_rest": "Recovery day",
        "action_easy_cardio": "Easy cardio",
        "action_no_plan": "No workout plan found",
        "rest_reason_fatigue": "Acute load is high and form balance is negative.",
        "rest_reason_sleep": "Sleep is low: recovery matters more than training.",
        "rest_reason_default": "Today is a scheduled rest day.",
        "easy_cardio_reason": "Form allows active recovery: 20 to 40 minutes at an easy pace.",
        "no_plan_hint": "Create a plan in the app or ask the AI planner to build one.",
        "day_label": "Day {label}",
        "exercise_of": "Exercise {index} of {total}",
        "sets_target": "Sets: {sets}",
        "reps_target": "Reps: {reps}",
        "rest_seconds": "Rest: {seconds} seconds",
        "rest_minutes": "Rest: {minutes} min {seconds} sec",
        "suggested_weight": "Suggested weight: {weight} kg",
        "last_performance": "Last time: {weight} kg for {reps} reps",
        "instructions_title": "How to perform",
        "tips_title": "Tips",
        "estimated_duration": "Estimated duration: {minutes} minutes",
        "total_sets": "Total sets: {sets}",
        "session_started": "Workout started. {exercise}",
        "session_resumed": "Resuming the workout. {exercise}",
        "session_paused": "Workout paused.",
        "session_finished": "Workout finished. Sets logged: {sets}, volume: {volume} kg, time: {minutes} minutes.",
        "session_abandoned": "Workout cancelled.",
        "no_active_session": "There is no active workout right now.",
        "no_workout_today": "No workout is scheduled for today.",
        "current_exercise_speech": "{name}. {sets_reps}. {rest}. {cue}",
        "next_exercise_speech": "Next exercise: {name}. {sets_reps}.",
        "exercise_done_speech": "Exercise complete. {next}",
        "last_exercise_speech": "That was the last exercise. Finish the workout once your sets are done.",
        "elapsed_speech": "Workout time {duration}. Current exercise: {name}.",
        "how_to_speech": "{name}. {cue}",
        "set_logged_speech": "Logged set {set_no}: {weight} kg, {reps} reps.",
        "set_logged_no_weight_speech": "Logged set {set_no}: {reps} reps.",
        "nutrition_title": "Nutrition today",
        "nutrition_no_logs": "No meals logged today yet.",
        "nutrition_totals": "Calories: {calories} of {target}. Protein: {protein} of {protein_target} g. Fat: {fat} of {fat_target} g. Carbs: {carbs} of {carbs_target} g.",
        "nutrition_remaining": "Remaining: {calories} kcal, protein {protein} g, fat {fat} g, carbs {carbs} g.",
        "nutrition_over": "The calorie target is already exceeded by {calories} kcal.",
        "nutrition_water": "Water: {water} of {target} ml.",
        "meal_logged_speech": "Logged {name}, {portion} grams, {calories} kcal.",
        "meal_logged_unknown_speech": "Logged {name}, {portion} grams without calorie data. You can refine it in the app.",
        "food_not_recognised": "I could not identify that food. Please name it again or add it in the app.",
        "brief_greeting": "Hello.",
        "brief_no_workout": "Today is a recovery day.",
        "brief_workout": "Today: {workout_name}. {exercises_count} exercises, about {minutes} minutes.",
        "brief_nutrition": "Nutrition: {nutrition_summary}",
        "brief_readiness": "Readiness {score} of 100. {readiness_label}.",
        "help_text": (
            "I can tell you today's workout, the current exercise and how to perform it, "
            "track elapsed time, log sets, guide you step by step, "
            "report calories and protein eaten today, and log food. "
            "Try: what is today's workout, what exercise is next, how do I do it, "
            "how much time has passed, next exercise, I ate 200 grams of chicken breast, "
            "how much have I eaten today, or finish workout."
        ),
        "fallback_text": "I did not quite understand. Ask about today's workout, what you ate, or say help.",
        "not_implemented_text": "This action is available in the app and will arrive here soon.",
        "error_text": "The request failed. Try again or open the app.",
        "feedback_thanks": "Thanks, your feedback was saved.",
        "insight_protein_gap": "Protein is below target today: {grams} g remaining.",
        "insight_calorie_over": "Calorie intake is {kcal} kcal over target today.",
        "insight_water_low": "Water intake is below target: {ml} ml remaining.",
        "insight_protein_title": "Protein gap",
        "insight_calorie_title": "Calorie surplus",
        "insight_water_title": "Low hydration",
        "act_started": "Starting {name}. {detail}",
        "act_target_minutes": "Target duration {minutes} minutes.",
        "act_free": "Free-run timer started.",
        "act_interval_now": "Current interval: {name}.",
        "act_paused": "Activity paused.",
        "act_resumed": "Resuming.",
        "act_finished": "Activity saved. Duration: {duration}.",
        "act_no_active": "There is no active indoor activity right now.",
        "act_lap": "Lap recorded.",
    },
}


def resolve_language(*candidates: str | None) -> str:
    """Return the first supported coach language among candidates.

    Accepts BCP 47 tags (``ru-RU``, ``en-US``) and bare codes. Falls back to
    :data:`DEFAULT_LANGUAGE` when nothing matches.
    """
    for candidate in candidates:
        if not candidate:
            continue
        code = str(candidate).strip().lower().replace("_", "-")
        if not code:
            continue
        if code in SUPPORTED_LANGUAGES:
            return code
        primary = code.split("-", 1)[0]
        if primary in SUPPORTED_LANGUAGES:
            return primary
    return DEFAULT_LANGUAGE


def t(lang: str, key: str, **kwargs: Any) -> str:
    """Translate ``key`` for ``lang`` with optional ``str.format`` kwargs.

    Missing keys fall back to English and then to the key itself, so a new
    message id can never crash a voice response.
    """
    catalogue = MESSAGES.get(lang) or MESSAGES[DEFAULT_LANGUAGE]
    template = catalogue.get(key)
    if template is None and lang != DEFAULT_LANGUAGE:
        template = MESSAGES[DEFAULT_LANGUAGE].get(key)
    if template is None:
        return key
    if kwargs:
        try:
            return template.format(**kwargs)
        except (KeyError, IndexError, ValueError):
            return template
    return template


def plural_ru(n: float, forms: tuple[str, str, str]) -> str:
    """Pick the Russian plural form: one / few / many."""
    value = abs(int(n))
    mod10 = value % 10
    mod100 = value % 100
    if mod10 == 1 and mod100 != 11:
        return forms[0]
    if 2 <= mod10 <= 4 and not 12 <= mod100 <= 14:
        return forms[1]
    return forms[2]


def format_duration(seconds: int | float | None, lang: str) -> str:
    """Speakable duration, e.g. ``1 час 5 минут`` / ``1 h 5 min``."""
    total = max(0, int(seconds or 0))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    parts: list[str] = []
    if lang == "ru":
        if hours:
            parts.append(f"{hours} {plural_ru(hours, ('час', 'часа', 'часов'))}")
        if minutes:
            parts.append(f"{minutes} {plural_ru(minutes, ('минута', 'минуты', 'минут'))}")
        if not hours and secs and not minutes:
            parts.append(f"{secs} {plural_ru(secs, ('секунда', 'секунды', 'секунд'))}")
        return " ".join(parts) or "0 минут"
    if hours:
        parts.append(f"{hours} h")
    if minutes or not hours:
        parts.append(f"{minutes} min")
    return " ".join(parts)


def format_rest(seconds: int | None, lang: str) -> str | None:
    """Localised rest prescription with correct pluralisation."""
    if not seconds or seconds <= 0:
        return None
    total = int(seconds)
    if total < 60:
        return t(lang, "rest_seconds", seconds=total)
    minutes, rem = divmod(total, 60)
    if lang == "ru":
        minute_word = plural_ru(minutes, ("минута", "минуты", "минут"))
        if rem:
            second_word = plural_ru(rem, ("секунда", "секунды", "секунд"))
            return f"Отдых: {minutes} {minute_word} {rem} {second_word}"
        return f"Отдых: {minutes} {minute_word}"
    if rem:
        return f"Rest: {minutes} min {rem} sec"
    return f"Rest: {minutes} min"


def format_weight(value: float | int | None) -> str | None:
    """Trim trailing ``.0`` for speech and compact JSON strings."""
    if value is None:
        return None
    number = round(float(value), 2)
    if abs(number - round(number)) < 1e-9:
        return str(round(number))
    return f"{number:g}"


def localize_category(category_id: int | None, lang: str) -> str | None:
    if category_id is None:
        return None
    if lang == "ru":
        return CATEGORY_NAMES_RU.get(category_id)
    return None  # English callers use the snapshot dictionary directly.


def localize_equipment(equipment_ids: list[int] | None, lang: str) -> list[str]:
    if not equipment_ids:
        return []
    if lang == "ru":
        return [EQUIPMENT_NAMES_RU[i] for i in equipment_ids if i in EQUIPMENT_NAMES_RU]
    return []


def localize_muscles(muscle_ids: list[int] | None, lang: str) -> list[str]:
    if not muscle_ids:
        return []
    if lang == "ru":
        return [MUSCLE_NAMES_RU[i] for i in muscle_ids if i in MUSCLE_NAMES_RU]
    return []


def category_cues(category_id: int | None, lang: str) -> tuple[str, ...]:
    """Generic safe technique cues for a wger body-part category."""
    table = CATEGORY_CUES_RU if lang == "ru" else CATEGORY_CUES_EN
    if category_id is None:
        return ()
    return table.get(category_id, ())

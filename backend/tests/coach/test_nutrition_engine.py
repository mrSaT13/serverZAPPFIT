"""Pure-logic tests for nutrition targets, food matching and scaling."""

from coach import nutrition_engine as ne


def test_age_from_birthdate():
    from datetime import date

    assert ne.age_from_birthdate(date(1990, 6, 1), date(2026, 12, 31)) == 36
    # Birthday not reached yet this year.
    assert ne.age_from_birthdate(date(1990, 12, 31), date(2026, 12, 30)) == 35
    assert ne.age_from_birthdate(None) is None


def test_bmr_mifflin():
    # Male, 80 kg, 180 cm, 30 y -> 10*80 + 6.25*180 - 5*30 + 5 = 1780
    assert ne.bmr_mifflin(80, 180, 30, "male") == 1780
    # Female offset -161.
    assert ne.bmr_mifflin(60, 165, 30, "female") == 10 * 60 + 6.25 * 165 - 150 - 161
    # Unspecified uses midpoint offset.
    assert ne.bmr_mifflin(70, 170, 40, "unspecified") > 0


def test_activity_factor_bands():
    assert ne.activity_factor(0, 0) == 1.3
    assert ne.activity_factor(2, 20) == 1.4
    assert ne.activity_factor(5, 10) == 1.5
    assert ne.activity_factor(1, 80) == 1.5


def test_goal_from_target_weight():
    assert ne.goal_from_target_weight(90, 80) == "lose"
    assert ne.goal_from_target_weight(70, 80) == "gain"
    assert ne.goal_from_target_weight(80, 79) == "maintain"
    assert ne.goal_from_target_weight(None, 80) == "maintain"


def test_macro_targets_lose_has_deficit_and_protein():
    calories, protein, fat, carbs = ne.macro_targets(2500, 80, "lose")
    assert calories < 2500
    assert protein == 160  # 2.0 g/kg
    assert fat == 64  # 0.8 g/kg
    assert carbs >= 0
    # Energy balance roughly closes.
    assert abs((protein * 4 + fat * 9 + carbs * 4) - calories) < 5


def test_macro_targets_gain_surplus():
    calories, _, _, _ = ne.macro_targets(2500, 70, "gain")
    assert calories > 2500


def test_match_common_food_russian():
    food = ne.match_common_food("я съел куриную грудку 200 грамм", "ru")
    assert food is not None
    assert food["id"] == "chicken_breast"
    food2 = ne.match_common_food("творог", "ru")
    assert food2 is not None and food2["id"].startswith("cottage_cheese")
    assert ne.match_common_food("совсем неизвестный продукт xyz", "ru") is None


def test_match_common_food_english():
    food = ne.match_common_food("i ate some chicken breast", "en")
    assert food is not None and food["id"] == "chicken_breast"


def test_scale_food():
    chicken = next(f for f in ne.COMMON_FOODS if f["id"] == "chicken_breast")
    macros = ne.scale_food(chicken, 200)
    assert macros["calories"] == 220.0  # 110 kcal/100g
    assert macros["protein"] == 46.0
    assert macros["fat"] == 2.4


def test_common_foods_have_required_fields():
    for food in ne.COMMON_FOODS:
        assert food["id"] and food["name_ru"] and food["name_en"]
        assert food["kcal"] >= 0
        assert set(("protein", "carbs", "fat", "portion_g")).issubset(food)

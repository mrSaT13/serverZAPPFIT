"""Tests for coach localisation and speech formatters."""

from coach import i18n


def test_resolve_language_exact_and_bcp47():
    assert i18n.resolve_language("ru") == "ru"
    assert i18n.resolve_language("ru-RU") == "ru"
    assert i18n.resolve_language("en-US") == "en"
    assert i18n.resolve_language("pt-PT") == "en"  # coach only ships ru/en
    assert i18n.resolve_language(None, "ru", "en") == "ru"
    assert i18n.resolve_language(None, None, "fr") == "en"


def test_translate_falls_back_to_key():
    assert i18n.t("ru", "does_not_exist") == "does_not_exist"
    assert i18n.t("ru", "readiness_high") == "Высокая готовность"
    # Unknown language uses English catalogue.
    assert i18n.t("de", "readiness_high") == "High readiness"


def test_russian_plural():
    forms = ("минута", "минуты", "минут")
    assert i18n.plural_ru(1, forms) == "минута"
    assert i18n.plural_ru(3, forms) == "минуты"
    assert i18n.plural_ru(5, forms) == "минут"
    assert i18n.plural_ru(11, forms) == "минут"
    assert i18n.plural_ru(21, forms) == "минута"


def test_format_duration():
    assert i18n.format_duration(0, "ru") == "0 минут"
    assert i18n.format_duration(65, "ru") == "1 минута"
    assert i18n.format_duration(3725, "ru") == "1 час 2 минуты"
    assert i18n.format_duration(3725, "en") == "1 h 2 min"


def test_format_rest():
    assert i18n.format_rest(None, "ru") is None
    assert i18n.format_rest(45, "ru") == "Отдых: 45 секунд"
    assert i18n.format_rest(90, "ru") == "Отдых: 1 минута 30 секунд"
    assert i18n.format_rest(120, "ru") == "Отдых: 2 минуты"
    assert i18n.format_rest(120, "en") == "Rest: 2 min"


def test_format_weight_trims():
    assert i18n.format_weight(60.0) == "60"
    assert i18n.format_weight(62.5) == "62.5"
    assert i18n.format_weight(None) is None


def test_localize_dictionaries():
    assert i18n.localize_category(11, "ru") == "Грудь"
    assert i18n.localize_equipment([1, 7], "ru") == ["Штанга", "Собственный вес"]
    assert i18n.localize_muscles([4, 5], "ru") == ["Грудные мышцы", "Трицепс"]
    # English static maps intentionally empty (snapshot dictionaries are used).
    assert i18n.localize_category(11, "en") is None


def test_category_cues_present():
    assert i18n.category_cues(11, "ru")
    assert i18n.category_cues(999, "ru") == ()

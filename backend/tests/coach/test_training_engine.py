"""Pure-logic tests for training progression and plan-day rotation."""

from types import SimpleNamespace

from coach import training_engine as te


def _ex(ex_id: int, position: int, day_label: str | None, **kw):
    base = dict(
        id=ex_id,
        position=position,
        day_label=day_label,
        name=f"Exercise {ex_id}",
        muscle_group=None,
        wger_exercise_id=None,
        notes=None,
        target_sets=3,
        target_reps="8-12",
        target_weight_kg=None,
        rest_s=90,
    )
    base.update(kw)
    return SimpleNamespace(**base)


def _plan(exercises):
    return SimpleNamespace(id=1, name="Test plan", exercises=exercises)


def test_parse_rep_range():
    assert te.parse_rep_range("8-12") == (8, 12)
    assert te.parse_rep_range("5") == (5, 5)
    assert te.parse_rep_range("12–15") == (12, 15)
    assert te.parse_rep_range(None) == (8, 12)
    assert te.parse_rep_range("") == (8, 12)


def test_epley_and_plate_rounding():
    assert te.epley_1rm(100, 10) == 133.3
    assert te.epley_1rm(None, 10) is None
    assert te.round_plate_weight(61.0) == 60.0
    assert te.round_plate_weight(62.0) == 62.5
    assert te.round_plate_weight(0) == 0


def test_plan_day_groups_preserves_order():
    plan = _plan(
        [
            _ex(1, 0, "A"),
            _ex(2, 1, "B"),
            _ex(3, 2, "A"),
        ]
    )
    groups = te.plan_day_groups(plan)
    labels = [label for label, _ in groups]
    assert labels == ["A", "B"]
    assert [e.id for e in groups[0][1]] == [1, 3]


def test_select_day_single_group():
    plan = _plan([_ex(1, 0, None), _ex(2, 1, None)])
    label, exercises, idx, total = te.select_day(plan, completed_sessions=99)
    assert label is None and idx == 0 and total == 1
    assert len(exercises) == 2


def test_select_day_explicit_label():
    plan = _plan([_ex(1, 0, "Upper"), _ex(2, 1, "Lower")])
    label, exercises, idx, total = te.select_day(plan, day_label="lower")
    assert label == "Lower" and idx == 1 and total == 2
    assert exercises[0].id == 2


def test_select_day_rotates_by_sessions():
    plan = _plan([_ex(1, 0, "A"), _ex(2, 1, "B"), _ex(3, 2, "C")])
    _, ex0, idx0, _ = te.select_day(plan, completed_sessions=0)
    _, ex1, idx1, _ = te.select_day(plan, completed_sessions=1)
    _, _ex3, idx3, _ = te.select_day(plan, completed_sessions=3)
    assert idx0 == 0 and ex0[0].id == 1
    assert idx1 == 1 and ex1[0].id == 2
    assert idx3 == 0  # wraps around


def test_estimate_minutes_reasonable():
    exercises = [_ex(i, i, "A", target_sets=3, rest_s=90) for i in range(6)]
    minutes = te.estimate_minutes(exercises)
    assert 20 <= minutes <= 120

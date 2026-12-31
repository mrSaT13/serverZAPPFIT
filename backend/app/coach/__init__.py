"""Coach domain: daily readiness, training and nutrition recommendations.

The package is the in-process recommendation layer for ZAPFIT. It follows the
same module layout as ``workouts`` and ``nutrition``:

- ``models`` / ``schemas`` — persistence and wire contracts,
- ``training_engine`` / ``nutrition_engine`` — deterministic, explainable rules,
- ``guided`` — stateful guided-workout runtime (speaker / mobile / PC),
- ``voice`` — intent parsing and speakable answers for the voice skill,
- ``crud`` — recommendation/feedback persistence,
- ``router`` — the ``/coach/*`` HTTP API.

The engines are deliberately deterministic in v1: every recommendation carries
human-readable reasons and a score breakdown so a later learned ranker can be
added as an overlay with the same fallback contract used elsewhere.
"""

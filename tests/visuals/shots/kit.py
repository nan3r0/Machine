"""Shared helper of the Phase 3h shot tests: the locked fixture tests/fixtures/shots/blood-falls.json
(blood-falls with a 12-beat ShotPlan using all 11 kinds). No owner: it holds no tests. Locked.
"""

from pathlib import Path

from pipeline.schema import Script

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "shots" / "blood-falls.json"


def script() -> Script:
    return Script.model_validate_json(FIXTURE.read_text(encoding="utf-8"))

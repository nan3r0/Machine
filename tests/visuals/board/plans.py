"""Board plan fixtures (p3i-scene-contracts) for the layout, checks, render and director tests."""

from pathlib import Path

from pipeline.schema import Script

ROOT = Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "tests" / "fixtures" / "board"
ANTIKYTHERA = FIXTURES / "antikythera-mechanism.json"
TINY = FIXTURES / "tiny.json"


def antikythera() -> Script:
    """queue/approved/antikythera-mechanism.json plus a hand-written board plan (library names and words
    only, no coordinates). A whole Script, so render.yml can pass its path to render_one."""
    return Script.model_validate_json(ANTIKYTHERA.read_text(encoding="utf-8"))


def tiny() -> Script:
    """A synthetic two-beat script with no cast: a date and a figure, then a lettered count and a place."""
    return Script.model_validate_json(TINY.read_text(encoding="utf-8"))

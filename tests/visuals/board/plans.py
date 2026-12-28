"""Board plan fixtures (p3i-scene-contracts) for the layout, checks, render and director tests."""

import json
from pathlib import Path

from pipeline.schema import Script

ROOT = Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "tests" / "fixtures" / "board"


def antikythera() -> Script:
    """queue/approved/antikythera-mechanism.json with the hand-written board plan of
    tests/fixtures/board/antikythera-mechanism.json (library names and words only, no coordinates)."""
    name = "antikythera-mechanism.json"
    data = json.loads((ROOT / "queue" / "approved" / name).read_text(encoding="utf-8"))
    data["board"] = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    return Script.model_validate_json(json.dumps(data))


def tiny() -> Script:
    """A synthetic two-beat script with no cast: a date and a figure, then a lettered count and a place."""
    return Script.model_validate_json((FIXTURES / "tiny.json").read_text(encoding="utf-8"))


def write(script: Script, folder: Path) -> Path:
    """`script` as folder/<id>.json, for a command line that takes a script path."""
    path = folder / f"{script.id}.json"
    path.write_text(script.model_dump_json(indent=2), encoding="utf-8")
    return path

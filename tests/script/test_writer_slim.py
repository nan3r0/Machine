"""Locked tests of the slim writer (task p3h-writer-slim): the writer keeps the cast but no longer writes
per-scene toon specs, since the director plans the shots; validate accepts a cast script whose scenes
carry no visual data.
"""

import json
from typing import Any

import pytest

from pipeline.schema import Script
from pipeline.script import gemini, generate, validate
from tests.script.scripts import make_source
from tests.visuals.shots.kit import script

SPEC_FIELDS = ("members", "beats", "ground", "particles", "counter_kind", "grid_rows", "locate")


def slim() -> Script:
    data = script().model_dump(mode="json")
    data["shots"] = None
    for scene in data["scenes"]:
        scene["visual"]["data"] = {}
    return Script.model_validate_json(json.dumps(data))


def test_validate_accepts_a_cast_script_with_empty_visual_data() -> None:
    assert not [p for p in validate.problems(slim()) if "scene" in p and "visual" in p.lower()]
    assert all("member" not in p and "beat" not in p for p in validate.problems(slim()))


def test_the_writer_asks_for_the_cast_and_no_toon_spec(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[dict[str, Any]] = []

    def fake(model: str, prompt: str, schema: dict[str, Any], temperature: float | None = None) -> Any:
        seen.append(schema)
        raise gemini.GeminiError("stop here")

    monkeypatch.setattr(gemini, "generate_json", fake)
    with pytest.raises(gemini.GeminiError):
        generate.write_script(make_source(300, "Blood Falls"), "a-script", script().publish_after)
    text = json.dumps(seen[0])
    assert '"cast"' in text
    assert not [f for f in SPEC_FIELDS if f'"{f}"' in text]

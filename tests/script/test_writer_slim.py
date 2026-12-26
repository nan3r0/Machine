"""Locked tests of the slim writer (task p3h-writer-slim): the writer keeps the cast but no longer writes
per-scene toon specs, since the director plans the shots; validate accepts a cast script whose scenes
carry no visual data, and the batch's PR body and the key check's dry build, which run on it before it has
shots, take it too. The rules that hold before and after the task are in test_generate_toon.py,
test_spec_writer.py and test_validate_toon.py.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from pipeline.schema import Script
from pipeline.script import gemini, generate, validate
from pipeline.visuals import toon
from pipeline.visuals.toon import preflight
from tests.script.scripts import make_source
from tests.script.test_batch_toon import CAST, run_one, slug
from tests.script.test_batch_toon import toon as toon_script
from tests.script.test_generate_toon import rules, sentences, spec_rules, toon_answer, write
from tests.visuals.shots.kit import script
from tests.visuals.toon.toon_kit import blob

SPEC_FIELDS = ("members", "beats", "ground", "particles", "counter_kind", "grid_rows", "locate")


def emptied(found: Script) -> Script:
    """`found` as the slim writer leaves it: a cast, no visual data, no shots."""
    data = found.model_dump(mode="json")
    data["shots"] = None
    for scene in data["scenes"]:
        scene["visual"]["data"] = {}
    return Script.model_validate_json(json.dumps(data))


def test_validate_accepts_a_cast_script_with_empty_visual_data() -> None:
    assert validate.problems(emptied(script())) == []


def test_a_slim_script_still_gets_the_cast_rules() -> None:
    found = emptied(script())
    bad = found.cast[0].model_copy(update={"kind": None})
    problems = validate.problems(found.model_copy(update={"cast": [bad, *found.cast[1:]]}))
    assert len(problems) == 1 and problems[0].startswith("cast 1"), problems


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


def test_the_writer_keeps_the_cast_and_leaves_visual_data_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    data = toon_answer()
    data["cast"][-1] = {"id": "lighthouse", "prompt": "a tall lighthouse, side view", "kind": "object"}
    found = write(monkeypatch, data)
    assert [m.model_dump() for m in found.cast] == data["cast"], "no scene names its cast any more"
    assert all(s.visual.data == {} for s in found.scenes)


def test_the_writer_prompt_has_no_spec_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    text = rules(monkeypatch).lower()
    assert not [w for w in ("pull_out", "counter", "particles", "locate", "accent", " cue") if w in text]


def test_both_prompts_ask_for_a_cast_the_image_model_can_draw(monkeypatch: pytest.MonkeyPatch) -> None:
    """2026-12-26: a pixel grid came out as a bird, a light beam has no outline, a figure was cut off at
    the image edge and "subtle posture shift" was refused."""
    for text in (rules(monkeypatch), spec_rules(monkeypatch)):
        lines = sentences(text)
        assert any("solid" in s and "outline" in s for s in lines)
        assert any("light" in s and "pattern" in s for s in lines)
        assert any("whole" in s and "feet" in s for s in lines) and any("pose" in s for s in lines)


def test_the_batch_writes_a_slim_script_and_its_body(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    dirs, _ = run_one(tmp_path, monkeypatch, emptied(toon_script({})))
    body = dirs.body()
    assert "Spec:" not in body and body.count("Text: ") == 7
    assert all(m["id"] in body and m["prompt"] in body for m in CAST)
    assert all(s.visual.data == {} for s in dirs.written()[slug(1)].scenes)


def test_the_dry_build_skips_a_script_with_no_spec(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(toon, "load_sprites", lambda sc, images: {m.id: blob(m.id) for m in sc.cast})
    assert preflight.dry_flags([emptied(script())], tmp_path) == []

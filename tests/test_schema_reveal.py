"""Locked tests for Scene.reveal and Script.pause_points (p3i-voice-contracts). They run at once: both are
built here, so the voice, the length model and the tune agree on where the pauses are."""

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from pipeline.schema import Script

ROOT = Path(__file__).resolve().parent.parent


def _script(hook: str, scenes: list[str], loop: str, reveal: int | None = None) -> Script:
    raw: dict[str, Any] = json.loads((ROOT / "queue/approved/sample-65s.json").read_text(encoding="utf-8"))
    base = raw["scenes"][0]
    raw["hook"], raw["loop_line"] = hook, loop
    raw["scenes"] = [{**base, "narration": text, "reveal": i == reveal} for i, text in enumerate(scenes)]
    return Script.model_validate_json(json.dumps(raw))


def test_old_files_parse_with_no_reveal() -> None:
    for path in sorted((ROOT / "queue/approved").glob("*.json")):
        script = Script.model_validate_json(path.read_text(encoding="utf-8"))
        assert all(isinstance(scene.reveal, bool) for scene in script.scenes), path.name


def test_at_most_one_reveal() -> None:
    raw = _script("A hook.", ["One.", "Two.", "Three."], "End.").model_dump(mode="json")
    raw["scenes"][1]["reveal"] = raw["scenes"][2]["reveal"] = True
    with pytest.raises(ValidationError, match="more than one reveal"):
        Script.model_validate_json(json.dumps(raw))


def test_the_first_scene_is_never_the_reveal() -> None:
    with pytest.raises(ValidationError, match="first scene"):
        _script("A hook.", ["One.", "Two."], "End.", reveal=0)


def test_pauses_after_the_hook_each_question_and_before_the_reveal() -> None:
    # words: 0 It 1 began. | 2 Who 3 built 4 it? 5 Nobody 6 knew. | 7 Then 8 divers 9 came. | 10 The
    # 11 answer. | 12 And 13 so.
    script = _script("It began.", ["Who built it? Nobody knew.", "Then divers came.", "The answer."],
                     "And so.", reveal=2)
    assert script.pause_points() == [1, 4, 9]


def test_a_question_hook_and_a_question_before_the_reveal_give_one_pause_each() -> None:
    script = _script("Why here?", ["Who built it?", "The answer."], "And so.", reveal=1)
    assert script.pause_points() == [1, 4]


def test_a_question_inside_quotes_counts() -> None:
    script = _script("It began.", ['He asked, "why now?" Then left.'], "And so.")
    assert script.pause_points() == [1, 5]


def test_never_a_pause_after_the_last_word() -> None:
    script = _script("It began.", ["Nothing."], "Why?")
    assert script.pause_points() == [1]


def test_no_reveal_means_hook_and_questions_only() -> None:
    script = _script("It began.", ["Who? No one.", "Then."], "And so.")
    assert script.pause_points() == [1, 2]

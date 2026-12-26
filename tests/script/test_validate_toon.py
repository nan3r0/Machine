"""Toon rules of validate.problems for a script with a cast (task p3g-validate; plan in
.harness/handoffs/p3g-toon-port-plan.md section 3, wave 2).

A script with a non-empty `cast` and any visual.data is a toon script: every scene's visual.data is a
ToonScene and the rules below apply, whatever its template, so one empty scene among them is still a
problem. A cast script whose scenes are all empty waits for its shots (task p3h-writer-slim,
tests/script/test_writer_slim.py) and gets the cast rules only. A script without a cast keeps today's
painted and diagram rules until p3g-retire. Each cap is proven by a case at the cap that passes and
one over it that fails, so the tests check behaviour, not message wording; a scene's problem names
"scene N".

Cue rule: a beat cue, a counter_cue and a locate cue are each one word of their scene's narration
(scene 1 also counts the hook, the last scene also the loop line). Both sides are lower-cased and
every character that is not a letter or digit is dropped, so "3,219" matches "3,219" and "95%"
matches "95". Locate places are names in assets/geo/world.json (countries, states, marine areas),
case-insensitive, as the spike's globe reads them.
"""

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from pipeline import constants as c
from pipeline.schema import Script
from pipeline.script import validate

ROOT = Path(__file__).resolve().parents[2]
TOON = ROOT / "tests" / "fixtures" / "toon"
SAMPLE = TOON / "sample-65s.json"
PAINT_DEMO = TOON / "paint-demo.json"


def raw(path: Path = SAMPLE) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


def problems(data: dict[str, Any]) -> list[str]:
    return validate.problems(Script.model_validate_json(json.dumps(data)))


def scene_data(data: dict[str, Any], index: int) -> dict[str, Any]:
    found: dict[str, Any] = data["scenes"][index]["visual"]["data"]
    return found


def names_scene(found: list[str], number: int) -> bool:
    return any(f"scene {number}" in message for message in found)


def test_acceptance() -> None:
    """Both toon fixtures pass; a script without a cast keeps today's rules."""
    assert problems(raw(SAMPLE)) == []
    assert problems(raw(PAINT_DEMO)) == []
    assert problems(raw(ROOT / "queue" / "approved" / "sample-65s.json")) == []
    assert problems(raw(ROOT / "tests" / "fixtures" / "scripts" / "paint-demo.json")) == []


def test_toon_data_without_a_cast_is_still_judged_by_the_old_rules() -> None:
    data = raw()
    del data["cast"]
    assert names_scene(problems(data), 1)


@pytest.mark.parametrize("template", [*c.PAINTED_TEMPLATES, *c.DIAGRAM_TEMPLATES])
def test_a_toon_script_passes_whatever_its_template(template: str) -> None:
    data = raw()
    data["template"] = template
    for item in data["scenes"]:
        item["visual"]["type"] = template
    assert problems(data) == []


@pytest.mark.parametrize("change", [
    lambda d: d.update(image="a ship at sea"),
    lambda d: d.update(camera="push_in"),
    lambda d: d.pop("beats"),
    lambda d: d.clear(),
    lambda d: d.update(ground="lab"),
], ids=["painted key", "camera key", "no beats", "empty beside specs", "bad ground"])
def test_scene_data_that_is_not_a_toon_scene_is_a_problem(change: Any) -> None:
    data = raw()
    change(scene_data(data, 1))
    assert names_scene(problems(data), 2)


def test_a_member_outside_the_cast_is_a_problem() -> None:
    data = raw()
    item = scene_data(data, 1)
    item["members"].append({"id": "lighthouse", "place": "horizon", "count": 1, "accent": False})
    assert names_scene(problems(data), 2)


def test_a_cast_member_no_scene_uses_is_allowed() -> None:
    data = raw(PAINT_DEMO)
    data["cast"].append({"id": "lighthouse", "prompt": "a lighthouse, side view", "kind": "object"})
    assert problems(data) == []


# Cues ---------------------------------------------------------------------------------------------

def set_first_cue(data: dict[str, Any], index: int, cue: str) -> None:
    scene_data(data, index)["beats"][0]["cue"] = cue


@pytest.mark.parametrize("cue", ["Pacific", "PACIFIC", "pacific.", "Pacific,"])
def test_a_cue_matches_a_narration_word_ignoring_case_and_punctuation(cue: str) -> None:
    data = raw()
    set_first_cue(data, 0, cue)
    assert problems(data) == []


@pytest.mark.parametrize("cue", ["Atlantic", "southern Pacific", "Pac"])
def test_a_beat_cue_that_is_not_one_narration_word_is_a_problem(cue: str) -> None:
    data = raw()
    set_first_cue(data, 0, cue)
    assert names_scene(problems(data), 1)


def test_a_hook_word_cues_scene_1_only() -> None:
    first, second = raw(), raw()
    set_first_cue(first, 0, "made")
    set_first_cue(second, 1, "made")
    assert problems(first) == []
    assert names_scene(problems(second), 2)


def test_a_loop_line_word_cues_the_last_scene_only() -> None:
    last, first = raw(), raw()
    scene_data(last, len(last["scenes"]) - 1)["beats"][-1]["cue"] = "closely"  # beats keep spoken order
    set_first_cue(first, 0, "closely")
    assert problems(last) == []
    assert names_scene(problems(first), 1)


def test_a_counter_cue_that_is_not_a_narration_word_is_a_problem() -> None:
    data = raw()
    scene_data(data, 1)["counter_cue"] = "3,220"
    assert names_scene(problems(data), 2)


def test_a_locate_cue_that_is_not_a_narration_word_is_a_problem() -> None:
    data = raw()
    scene_data(data, 0)["locate"]["cue"] = "Antarctica"
    assert names_scene(problems(data), 1)


@pytest.mark.parametrize(("kind", "index", "word"), [
    ("beat", 0, "Pacific"), ("counter_cue", 1, "3,219"), ("locate", 0, "southern"),
])
@pytest.mark.parametrize("suffix", ["<!--", "‮", "://"], ids=["markup", "bidi", "url"])
def test_a_cue_that_matches_a_word_still_gets_the_text_check(
    kind: str, index: int, word: str, suffix: str,
) -> None:
    """Matching drops punctuation, so "Pacific<!--" matches "Pacific"; the text check must still
    see the raw cue."""
    data = raw()
    item = scene_data(data, index)
    target = item["beats"][0] if kind == "beat" else item["locate"] if kind == "locate" else item
    target["counter_cue" if kind == "counter_cue" else "cue"] = word + suffix
    assert names_scene(problems(data), index + 1)


def test_cue_length_cap() -> None:
    def with_word(word: str) -> dict[str, Any]:
        data = raw()
        item = data["scenes"][0]
        item["narration"] = item["narration"].replace("something else.", f"something {word}.")
        item["visual"]["data"]["beats"][-1]["cue"] = word  # the last beat, so beats keep spoken order
        return data

    assert problems(with_word("a" * c.TOON_CUE_MAX_CHARS)) == []
    assert names_scene(problems(with_word("a" * (c.TOON_CUE_MAX_CHARS + 1))), 1)


# Locate -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("place", ["south pacific ocean", "SOUTH PACIFIC OCEAN", "California", "Chile"])
def test_a_world_json_place_in_any_case_is_accepted(place: str) -> None:
    data = raw()
    scene_data(data, 0)["locate"]["place"] = place
    assert problems(data) == []


@pytest.mark.parametrize("place", ["Atlantis", "Cydonia", "South Pacific",
                                   "x" * (c.TOON_PLACE_MAX_CHARS + 1)])
def test_a_place_not_in_world_json_is_a_problem(place: str) -> None:
    data = raw()
    scene_data(data, 0)["locate"]["place"] = place
    assert names_scene(problems(data), 1)


# Counter ------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("kind", "value"), [
    ("counter", "lots"),
    ("counter", "3,219 kilometres"),
    ("percent", "95"),
    ("percent", "101%"),
    ("counter", "1,000,000,000"),
])
def test_a_counter_value_outside_its_overlay_format_or_cap_is_a_problem(kind: str, value: str) -> None:
    data = raw()
    item = scene_data(data, 1)
    item["counter_kind"], item["counter_value"] = kind, value
    assert names_scene(problems(data), 2)


@pytest.mark.parametrize(("kind", "value"), [
    ("counter", "1,000,000 km"), ("percent", "100%"), ("counter", "$3,219"),
])
def test_a_counter_value_in_format_at_the_cap_passes(kind: str, value: str) -> None:
    data = raw()
    item = scene_data(data, 1)
    item["counter_kind"], item["counter_value"] = kind, value
    assert len(value) <= c.VISUAL_VALUE_MAX_CHARS
    assert problems(data) == []


def test_counter_label_cap_and_text_checks() -> None:
    def with_label(label: str, narrated: bool = False) -> list[str]:
        data = raw()
        scene_data(data, 1)["counter_label"] = label
        if narrated:  # a label uses narrated words only (p3g-spec-rules)
            data["scenes"][1]["narration"] = data["scenes"][1]["narration"].replace("apart", label)
        return problems(data)

    assert with_label("a" * c.VISUAL_LABEL_MAX_CHARS, narrated=True) == []
    assert names_scene(with_label("a" * (c.VISUAL_LABEL_MAX_CHARS + 1)), 2)
    assert names_scene(with_label("see <b>"), 2)
    assert names_scene(with_label("bloop.com"), 2)


# Scene caps ---------------------------------------------------------------------------------------

def with_members(count: int) -> dict[str, Any]:
    data = raw()
    item = scene_data(data, 0)
    ids = [member["id"] for member in data["cast"]][:count]
    item["members"] = [{"id": i, "place": "on_water", "count": 1, "accent": False} for i in ids]
    item["beats"] = [dict(item["beats"][0], subject=ids[0])]
    return data


def test_members_cap() -> None:
    assert len(raw()["cast"]) > c.TOON_MEMBERS_MAX
    assert problems(with_members(c.TOON_MEMBERS_MAX)) == []
    assert names_scene(problems(with_members(c.TOON_MEMBERS_MAX + 1)), 1)


def test_beats_cap() -> None:
    def with_beats(count: int) -> dict[str, Any]:
        data = raw()
        item = scene_data(data, 0)
        item["beats"] = [copy.deepcopy(item["beats"][0]) for _ in range(count)]  # one cue keeps spoken order
        return data

    assert problems(with_beats(c.TOON_BEATS_MAX)) == []
    assert names_scene(problems(with_beats(c.TOON_BEATS_MAX + 1)), 1)


@pytest.mark.parametrize(("count", "ok"), [
    (c.TOON_COUNT[0], True), (c.TOON_COUNT[1], True),
    (c.TOON_COUNT[0] - 1, False), (c.TOON_COUNT[1] + 1, False),
])
def test_member_count_range(count: int, ok: bool) -> None:
    data = raw()
    scene_data(data, 0)["members"][0]["count"] = count
    found = problems(data)
    assert (found == []) if ok else names_scene(found, 1)


def test_grid_cells_cap() -> None:
    def with_grid(rows: int, cols: int) -> dict[str, Any]:
        data = raw()
        item = scene_data(data, len(data["scenes"]) - 1)
        item["grid_rows"], item["grid_cols"], item["grid_fill"] = rows, cols, 1
        return data

    last = len(raw()["scenes"])
    assert c.TOON_GRID_CELLS_MAX == 10 * 10
    assert problems(with_grid(10, 10)) == []
    assert names_scene(problems(with_grid(11, 10)), last)
    assert names_scene(problems(with_grid(1, 101)), last)


# Cast -----------------------------------------------------------------------------------------------

def test_cast_size_cap() -> None:
    def with_extra(count: int) -> dict[str, Any]:
        data = raw()
        data["cast"] = data["cast"][:c.CAST_MAX]
        data["cast"] += [{"id": f"extra{n}", "prompt": "a rock", "kind": "object"} for n in range(count)]
        return data

    assert len(raw()["cast"]) == c.CAST_MAX
    assert problems(with_extra(0)) == []
    assert any("cast" in m for m in problems(with_extra(1)))


def test_cast_id_length_cap() -> None:
    def with_id(cast_id: str) -> list[str]:
        data = raw()
        data["cast"][-1]["id"] = cast_id
        for item in data["scenes"]:
            for member in item["visual"]["data"]["members"]:
                member["id"] = cast_id if member["id"] == "droplet" else member["id"]
            for beat in item["visual"]["data"]["beats"]:
                beat["subject"] = cast_id if beat["subject"] == "droplet" else beat["subject"]
        return problems(data)

    assert raw()["cast"][-1]["id"] == "droplet"
    assert with_id("d" * c.CAST_ID_MAX_CHARS) == []
    assert any("cast" in m for m in with_id("d" * (c.CAST_ID_MAX_CHARS + 1)))


@pytest.mark.parametrize(("prompt", "ok"), [
    ("a" * c.CAST_PROMPT_MAX_CHARS, True),
    ("a" * (c.CAST_PROMPT_MAX_CHARS + 1), False),
    ("a ship from www.example.com", False),
    ("a ship <b>", False),
    ("a ship​, side view", False),
    ("a ship\nside view", False),
    ("a ship with ３ masts", False),
])
def test_cast_prompt_cap_and_text_checks(prompt: str, ok: bool) -> None:
    data = raw()
    data["cast"][0]["prompt"] = prompt
    found = problems(data)
    assert (found == []) if ok else any("cast" in m for m in found)

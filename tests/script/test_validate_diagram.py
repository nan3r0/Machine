"""Diagram scene data rules (task p3c-validate-images; .harness/handoffs/p3c-replan-animation.md
"Diagram scenes", owner G6 2026-12-01: one look per video, no "title" kind).

Every key of `visual.data` is optional. In a script whose `template` is in DIAGRAM_TEMPLATES
("chart", "steps") a scene may carry `diagram` and `items`, always together:
- `diagram`: one of DIAGRAM_KINDS.
- `items`: a list of {label, value} string pairs (exactly those keys), as many as DIAGRAM_ITEMS
  gives for the kind. Label non-blank, at most VISUAL_LABEL_MAX_CHARS; value at most
  VISUAL_VALUE_MAX_CHARS; both through the published-field text rules.
- Values per kind, on the overlay formats p3c-contracts-script locked: counter takes the counter
  format; percent an integer 0 to 100 followed by `%`; compare two values, each in the counter
  format; steps values are optional, all empty or all set.
- Every label and value of the script sums to at most DIAGRAM_TEXT_MAX_CHARS. Since 2026-12-03 the
  statements (on_screen_text) count too, and a compare's two values share one unit: both pinned in
  tests/script/test_statement_check.py (p3c-statement-check). The cases here hold either way.
VISUAL_DATA_SCENES_MAX does not apply (every scene may carry a diagram), and there is no scene-1
rule (the batch may drop scene 1's diagram; the router then shows its statement large). `diagram`
and `items` are not allowed in a PAINTED_TEMPLATES script; `set`, `pose` and any other key are not
allowed in a diagram script. Messages name the scene (1-based) and the field.
"""

import json
from pathlib import Path
from typing import Any, get_args

import pytest

from pipeline import constants as c
from pipeline.schema import Script, Template
from pipeline.script import validate

ROOT = Path(__file__).resolve().parent.parent.parent
DEMO = json.loads((ROOT / "tests" / "fixtures" / "scripts" / "diagram-demo.json").read_text(encoding="utf-8"))


def build(data: dict[str, Any]) -> Script:
    return Script.model_validate_json(json.dumps(data))


def bare() -> dict[str, Any]:
    """diagram-demo with every scene's data emptied."""
    scenes = [{**s, "visual": {"type": s["visual"]["type"], "data": {}}} for s in DEMO["scenes"]]
    return {**DEMO, "scenes": scenes}


def with_data(datas: dict[int, dict[str, Any]], template: str = "chart") -> Script:
    """bare() diagram-demo under `template`, with `datas[index]` as that scene's data (0-based)."""
    base = bare()
    scenes = [dict(s) for s in base["scenes"]]
    for index, data in datas.items():
        scenes[index] = {**scenes[index], "visual": {"type": template, "data": data}}
    return build({**base, "template": template, "scenes": scenes})


def diagram(kind: str, *pairs: tuple[str, str]) -> dict[str, Any]:
    return {"diagram": kind, "items": [{"label": label, "value": value} for label, value in pairs]}


def problems_for(script: Script, scene: int, field: str) -> list[str]:
    return [p for p in validate.problems(script) if f"scene {scene}" in p and field in p]


def text_chars(data: dict[str, Any]) -> int:
    return sum(len(item["label"]) + len(item["value"]) for item in data.get("items", []))


COUNTER = diagram("counter", ("Heaviest stone, kg", "300"))


def test_constants_name_the_g6_answers() -> None:
    assert c.DIAGRAM_TEMPLATES == ("chart", "steps")
    assert set(c.DIAGRAM_TEMPLATES) | set(c.PAINTED_TEMPLATES) == set(get_args(Template))
    assert not set(c.DIAGRAM_TEMPLATES) & set(c.PAINTED_TEMPLATES)
    assert c.DIAGRAM_KINDS == ("counter", "percent", "compare", "steps")
    assert c.DIAGRAM_ITEMS == {"counter": (1, 1), "percent": (1, 1), "compare": (2, 2),
                               "steps": (2, c.VISUAL_ITEMS_MAX)}


def test_text_cap_leaves_room_over_the_demo() -> None:
    """160 was sized for at most 3 data scenes. diagram-demo's diagrams at their average size on
    every one of its scenes must fit, with room for longer labels."""
    datas = [s["visual"]["data"] for s in DEMO["scenes"]]
    demo = sum(text_chars(d) for d in datas)
    every_scene = demo / sum(1 for d in datas if d) * len(datas)
    assert c.VISUAL_TEXT_MAX_CHARS < every_scene * 1.25 <= c.DIAGRAM_TEXT_MAX_CHARS
    assert c.DIAGRAM_ITEMS["steps"][1] * (c.VISUAL_LABEL_MAX_CHARS + c.VISUAL_VALUE_MAX_CHARS) \
        <= c.DIAGRAM_TEXT_MAX_CHARS, "one full steps scene fits"


@pytest.mark.parametrize("template", c.DIAGRAM_TEMPLATES)
@pytest.mark.parametrize("data", [
    COUNTER,
    *[diagram("counter", ("rocks", v)) for v in ("60", "3,219", "3219", "1.5", "$1,200", "224 m", "300kg")],
    *[diagram("percent", ("of the ocean", v)) for v in ("0%", "40%", "100%")],
    diagram("compare", ("Slowest, m a minute", "2"), ("Fastest, m a minute", "5")),
    diagram("compare", ("before", "1,200 kg"), ("after", "3.5 kg")),
    diagram("steps", ("Wind?", ""), ("Magnets?", "")),
    diagram("steps", ("one", ""), ("two", ""), ("three", ""), ("four", "")),
    diagram("steps", ("found", "1997"), ("solved", "2005")),
    diagram("steps", ("first", "the ice"), ("then", "the wind")),
    diagram("counter", ("x" * c.VISUAL_LABEL_MAX_CHARS, "1" * c.VISUAL_VALUE_MAX_CHARS)),
])
def test_every_allowed_diagram_passes(template: str, data: dict[str, Any]) -> None:
    script = with_data({1: data}, template)
    assert validate.problems(script) == [], data


@pytest.mark.parametrize(("data", "field"), [
    ({"diagram": "title", "items": [{"label": "Racetrack Playa", "value": ""}]}, "diagram"),
    ({"diagram": "ring", "items": [{"label": "rocks", "value": "60"}]}, "diagram"),
    ({"diagram": 3, "items": [{"label": "rocks", "value": "60"}]}, "diagram"),
    ({"diagram": "counter"}, "items"),
    ({"items": [{"label": "Heard", "value": "1997"}]}, "items"),
    ({"diagram": "counter", "items": "300"}, "items"),
    ({"diagram": "counter", "items": []}, "items"),
    (diagram("counter", ("rocks", "60"), ("stones", "70")), "items"),
    (diagram("percent", ("a", "40%"), ("b", "60%")), "items"),
    (diagram("compare", ("rocks", "60")), "items"),
    (diagram("compare", ("a", "1"), ("b", "2"), ("c", "3")), "items"),
    (diagram("steps", ("only", "")), "items"),
    (diagram("steps", *[(f"step {k}", "") for k in range(c.VISUAL_ITEMS_MAX + 1)]), "items"),
    ({"diagram": "counter", "items": ["rocks 60"]}, "item 1"),
    ({"diagram": "counter", "items": [{"label": "rocks"}]}, "item 1"),
    ({"diagram": "counter", "items": [{"label": "rocks", "value": "60", "colour": "red"}]}, "item 1"),
    ({"diagram": "counter", "items": [{"label": "rocks", "value": 60}]}, "item 1"),
    (diagram("counter", (" ", "60")), "label"),
    (diagram("counter", ("x" * (c.VISUAL_LABEL_MAX_CHARS + 1), "60")), "label"),
    (diagram("counter", ("see www.evil.example", "60")), "URL"),
    (diagram("counter", ("rocks <i>", "60")), "<"),
    (diagram("counter", ("rocks​ moving", "60")), "invisible"),
    (diagram("steps", ("first", "١٢"), ("then", "3")), "number"),
    (diagram("counter", ("rocks", "1" * (c.VISUAL_VALUE_MAX_CHARS + 1))), "value"),
    (diagram("counter", ("rocks", "lots")), "value"),
    (diagram("counter", ("rocks", "")), "value"),
    (diagram("counter", ("rocks", "60 rocks")), "value"),
    (diagram("percent", ("of the ocean", "95")), "value"),
    (diagram("percent", ("of the ocean", "95 percent")), "value"),
    (diagram("percent", ("of the ocean", "101%")), "value"),
    (diagram("percent", ("of the ocean", "9.5%")), "value"),
    (diagram("percent", ("of the ocean", "")), "value"),
    (diagram("compare", ("slowest", "2"), ("fastest", "")), "value"),
    (diagram("compare", ("slowest", "two"), ("fastest", "5")), "value"),
    (diagram("steps", ("found", "1997"), ("solved", "")), "value"),
    ({**COUNTER, "set": "desert_rail"}, "set"),
    ({**COUNTER, "pose": "talk"}, "pose"),
    ({**COUNTER, "mood": "dark"}, "mood"),
])
def test_bad_diagram_named_by_scene_and_field(data: dict[str, Any], field: str) -> None:
    script = with_data({1: data})
    assert problems_for(script, 2, field), validate.problems(script)


@pytest.mark.parametrize("template", c.PAINTED_TEMPLATES)
@pytest.mark.parametrize("key", ["diagram", "items"])
def test_diagram_keys_are_not_allowed_in_a_painted_video(template: str, key: str) -> None:
    script = with_data({1: {key: COUNTER[key]}}, template)
    assert problems_for(script, 2, key), validate.problems(script)


def test_text_is_capped_per_script() -> None:
    """Steps scenes of 4 items whose labels and values sum just past, then exactly to, the cap."""
    cap = c.DIAGRAM_TEXT_MAX_CHARS
    scenes = len(DEMO["scenes"])
    per_scene = cap // scenes + 1  # so the script holds more than the cap

    def steps_of(total: int) -> dict[str, Any]:
        sizes = [total // 4 + (1 if k < total % 4 else 0) for k in range(4)]
        assert 1 <= min(sizes) and max(sizes) <= c.VISUAL_LABEL_MAX_CHARS
        return diagram("steps", *[("s" * n, "") for n in sizes])

    over = {i: steps_of(per_scene) for i in range(scenes)}
    assert sum(text_chars(d) for d in over.values()) > cap
    found = validate.problems(silent(with_data(over)))
    assert any(str(cap) in p for p in found), found
    exact = {**over, 0: steps_of(cap - per_scene * (scenes - 1))}
    assert sum(text_chars(d) for d in exact.values()) == cap
    assert validate.problems(silent(with_data(exact))) == []


def silent(script: Script) -> Script:
    """`script` with every on_screen_text blank, so only labels and values fill the summed cap."""
    return script.model_copy(update={"scenes": [s.model_copy(update={"on_screen_text": ""})
                                                for s in script.scenes]})


def test_every_scene_may_carry_a_diagram() -> None:
    """VISUAL_DATA_SCENES_MAX caps painted overlays, not diagrams."""
    scenes = len(DEMO["scenes"])
    assert scenes > c.VISUAL_DATA_SCENES_MAX
    assert validate.problems(with_data({i: COUNTER for i in range(scenes)})) == []


def test_scene_1_needs_no_diagram() -> None:
    assert validate.problems(with_data({2: COUNTER, 4: COUNTER})) == []


def test_diagram_demo_is_valid_and_shows_every_kind() -> None:
    script = build(DEMO)
    assert script.template in c.DIAGRAM_TEMPLATES
    assert validate.problems(script) == []
    datas = [s.visual.data for s in script.scenes]
    assert datas[0] == {} and datas[-1] == {}, "the spike's title scenes show no diagram"
    assert {d["diagram"] for d in datas if d} == set(c.DIAGRAM_KINDS)


def test_acceptance() -> None:
    test_constants_name_the_g6_answers()
    test_text_cap_leaves_room_over_the_demo()
    test_diagram_demo_is_valid_and_shows_every_kind()
    test_every_allowed_diagram_passes("chart", COUNTER)
    test_bad_diagram_named_by_scene_and_field(
        {"diagram": "title", "items": [{"label": "Racetrack Playa", "value": ""}]}, "diagram")
    test_bad_diagram_named_by_scene_and_field(diagram("percent", ("of the ocean", "95")), "value")
    test_diagram_keys_are_not_allowed_in_a_painted_video("story", "diagram")
    test_text_is_capped_per_script()
    test_every_scene_may_carry_a_diagram()
    test_scene_1_needs_no_diagram()

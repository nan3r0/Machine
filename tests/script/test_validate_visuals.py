"""Painted scene data rules (task p3c-validate-images; .harness/handoffs/p3c-plan.md "Scene format",
p3c-replan-animation.md "Routing", owner G2b 2026-12-01).

Every key of `visual.data` is optional. In a script whose `template` is in PAINTED_TEMPLATES
("story", "map") a scene may carry:
- `image`: a non-blank prompt of at most IMAGE_PROMPT_MAX_CHARS, through the published-field text
  rules. At most IMAGES_PER_VIDEO[1] per script (fewer than IMAGES_PER_VIDEO[0] is valid; batch
  flags it). Scene 1 needs one whenever any scene has one.
- `camera`: one of CAMERA_MOVES.
- `motion`: one of MOTION_LAYERS (absent means none).
- `overlay`: exactly {kind, label, value}, all strings. kind in OVERLAY_KINDS; label non-blank, at
  most VISUAL_LABEL_MAX_CHARS; value at most VISUAL_VALUE_MAX_CHARS; both through the text rules.
  counter: digits with optional thousands commas and decimals, an optional leading `$` and an
  optional unit of 1 to OVERLAY_UNIT_MAX_CHARS letters after one space or none ("3,219", "$1.5",
  "224 m", "300kg"). timer: whole seconds, 1 to OVERLAY_TIMER_MAX_S, digits only. percent: an
  integer 0 to 100 followed by `%`. At most VISUAL_DATA_SCENES_MAX overlays per script.
`image`, `camera`, `overlay` and `motion` are not allowed in a "chart" or "steps" script (those are
diagram videos; their own keys are p3c-contracts-diagram-script's). `set` and `pose` are gone
everywhere, and `items` is not allowed in a painted script. Messages name the scene (1-based) and
the field.
"""

import json
from pathlib import Path
from typing import Any, get_args

import pytest

from pipeline import constants as c
from pipeline.schema import Script, Template
from pipeline.script import validate

ROOT = Path(__file__).resolve().parent.parent.parent
PAINT = json.loads((ROOT / "tests" / "fixtures" / "scripts" / "paint-demo.json").read_text(encoding="utf-8"))
SAMPLE = ROOT / "queue" / "approved" / "sample-65s.json"
DIAGRAM_TEMPLATES = ("chart", "steps")
PROMPT = "Down on the same pale lakebed at dusk, a long groove behind a dark rock, empty open sky"


def build(data: dict[str, Any]) -> Script:
    # Script is strict, so dates must come in as JSON strings, the way the pipeline loads them.
    return Script.model_validate_json(json.dumps(data))


def bare() -> dict[str, Any]:
    """paint-demo with every scene's data emptied."""
    scenes = [{**s, "visual": {"type": s["visual"]["type"], "data": {}}} for s in PAINT["scenes"]]
    return {**PAINT, "scenes": scenes}


def with_data(datas: dict[int, dict[str, Any]], template: str = "story") -> Script:
    """bare() paint-demo under `template`, with `datas[index]` as that scene's data (0-based)."""
    base = bare()
    scenes = [dict(s) for s in base["scenes"]]
    for index, data in datas.items():
        scenes[index] = {**scenes[index], "visual": {"type": template, "data": data}}
    return build({**base, "template": template, "scenes": scenes})


def first_painted(data: dict[str, Any], template: str = "story") -> Script:
    """Scene 1 opens a painting, so scene 2's own data is all that is under test."""
    return with_data({0: {"image": PROMPT}, 1: data}, template)


def overlay(kind: str, value: str, label: str = "rocks moving at once") -> dict[str, Any]:
    return {"image": PROMPT, "overlay": {"kind": kind, "label": label, "value": value}}


def problems_for(script: Script, scene: int, field: str) -> list[str]:
    return [p for p in validate.problems(script) if f"scene {scene}" in p and field in p]


def test_constants_name_the_g2b_answers() -> None:
    assert c.OVERLAY_KINDS == ("counter", "timer", "percent")
    assert c.MOTION_LAYERS == ("fog", "ripples", "snow", "dust", "bubbles")
    assert set(c.PAINTED_TEMPLATES) | set(DIAGRAM_TEMPLATES) == set(get_args(Template))
    assert not set(c.PAINTED_TEMPLATES) & set(DIAGRAM_TEMPLATES)


@pytest.mark.parametrize("template", get_args(Template))
def test_empty_data_stays_valid_in_every_template(template: str) -> None:
    assert validate.problems(with_data({}, template)) == []


@pytest.mark.parametrize("template", c.PAINTED_TEMPLATES)
@pytest.mark.parametrize(
    "data",
    [{"image": PROMPT}, {"image": "x" * c.IMAGE_PROMPT_MAX_CHARS}]
    + [{"camera": m} for m in c.CAMERA_MOVES]
    + [{"motion": m} for m in c.MOTION_LAYERS]
    + [overlay("counter", v) for v in ("60", "3,219", "3219", "1.5", "$1,200", "224 m", "300kg", "12 km")]
    + [overlay("timer", v) for v in ("1", "72", str(c.OVERLAY_TIMER_MAX_S))]
    + [overlay("percent", v) for v in ("0%", "95%", "100%")]
    + [{"image": PROMPT, "camera": "pan_left", "motion": "fog",
        "overlay": {"kind": "percent", "label": "x" * c.VISUAL_LABEL_MAX_CHARS, "value": "95%"}}],
)
def test_every_allowed_painted_value_passes(template: str, data: dict[str, Any]) -> None:
    script = first_painted(data, template)
    assert validate.problems(script) == [], data


@pytest.mark.parametrize(
    ("data", "field"),
    [
        ({"set": "desert_rail"}, "set"),
        ({"pose": "talk"}, "pose"),
        ({"items": [{"label": "Heard", "value": "1997"}]}, "items"),
        ({"mood": "dark"}, "mood"),
        ({"camera": "zoom"}, "camera"),
        ({"camera": 3}, "camera"),
        ({"motion": "rain"}, "motion"),
        ({"motion": "none"}, "motion"),
        ({"image": ""}, "image"),
        ({"image": "   "}, "image"),
        ({"image": 7}, "image"),
        ({"image": "x" * (c.IMAGE_PROMPT_MAX_CHARS + 1)}, "image"),
        ({"image": "a lakebed, see www.evil.example"}, "URL"),
        ({"image": "a lakebed <b>at dusk</b>"}, "<"),
        ({"image": "a lakebed​ at dusk"}, "invisible"),
        ({"image": "a lakebed with ١٢ rocks"}, "number"),
        ({"overlay": "60"}, "overlay"),
        ({"overlay": {"kind": "counter", "label": "rocks"}}, "overlay"),
        ({"overlay": {"kind": "counter", "label": "rocks", "value": "60", "colour": "red"}}, "overlay"),
        ({"overlay": {"kind": "counter", "label": "rocks", "value": 60}}, "overlay"),
        ({"overlay": {"kind": "ring", "label": "rocks", "value": "60"}}, "overlay"),
        (overlay("counter", "60", label=" "), "label"),
        (overlay("counter", "60", label="x" * (c.VISUAL_LABEL_MAX_CHARS + 1)), "label"),
        (overlay("counter", "60", label="see www.evil.example"), "URL"),
        (overlay("counter", "60", label="rocks <i>"), "<"),
        (overlay("counter", "1" * (c.VISUAL_VALUE_MAX_CHARS + 1)), "value"),
        (overlay("counter", "lots"), "value"),
        (overlay("counter", ""), "value"),
        (overlay("counter", "60 rocks"), "value"),
        (overlay("counter", "٦٠"), "value"),
        (overlay("timer", "1:12"), "value"),
        (overlay("timer", "0"), "value"),
        (overlay("timer", "7.5"), "value"),
        (overlay("timer", str(c.OVERLAY_TIMER_MAX_S + 1)), "value"),
        (overlay("percent", "95"), "value"),
        (overlay("percent", "95 percent"), "value"),
        (overlay("percent", "101%"), "value"),
        (overlay("percent", "9.5%"), "value"),
        (overlay("percent", "-5%"), "value"),
    ],
)
def test_bad_painted_data_named_by_scene_and_field(data: dict[str, Any], field: str) -> None:
    script = first_painted(data)
    assert problems_for(script, 2, field), validate.problems(script)


@pytest.mark.parametrize("template", DIAGRAM_TEMPLATES)
@pytest.mark.parametrize("key", ["image", "camera", "motion", "overlay"])
def test_painted_keys_are_not_allowed_in_a_diagram_video(template: str, key: str) -> None:
    good = {"image": PROMPT, "camera": "push_in", "motion": "fog",
            "overlay": {"kind": "counter", "label": "rocks moving at once", "value": "60"}}
    script = with_data({0: {key: good[key]}}, template)
    assert problems_for(script, 1, key), validate.problems(script)


def test_scene_1_needs_an_image_once_any_scene_has_one() -> None:
    script = with_data({2: {"image": PROMPT}})
    assert problems_for(script, 1, "image"), validate.problems(script)
    assert validate.problems(with_data({0: {"image": PROMPT}, 2: {"image": PROMPT}})) == []
    assert validate.problems(with_data({0: {"camera": "still"}})) == [], "no image anywhere is valid"


def test_images_are_capped_per_script_and_fewer_than_the_minimum_is_valid() -> None:
    low, high = c.IMAGES_PER_VIDEO
    scenes = len(PAINT["scenes"])
    assert scenes < high + 1, "the cap case needs more scenes than paint-demo has"
    base = bare()
    extra = base["scenes"][-1]
    many = {**base, "scenes": base["scenes"] + [extra] * (high + 1 - scenes)}
    for scene in range(high + 1):
        visual = {"type": "story", "data": {"image": PROMPT}}
        many["scenes"][scene] = {**many["scenes"][scene], "visual": visual}
    assert len(many["scenes"]) <= c.SCENES_MAX
    found = validate.problems(build(many))
    assert any("image" in p and str(high) in p for p in found), found
    few = with_data({i: {"image": PROMPT} for i in range(low - 1)})
    assert validate.problems(few) == []


def test_overlays_are_capped_per_script() -> None:
    datas = {i: overlay("counter", "60") for i in range(c.VISUAL_DATA_SCENES_MAX + 1)}
    found = validate.problems(with_data(datas))
    assert any("overlay" in p and str(c.VISUAL_DATA_SCENES_MAX) in p for p in found), found
    ok = {i: overlay("counter", "60") for i in range(c.VISUAL_DATA_SCENES_MAX)}
    assert validate.problems(with_data(ok)) == []


def test_paint_demo_is_valid_and_chained_with_a_painting_on_scene_1() -> None:
    script = build(PAINT)
    assert script.template in c.PAINTED_TEMPLATES
    assert validate.problems(script) == []
    images = [s.visual.data.get("image") for s in script.scenes]
    assert images[0] and c.IMAGES_PER_VIDEO[0] <= sum(1 for i in images if i) <= c.IMAGES_PER_VIDEO[1]
    assert sum(1 for s in script.scenes if "overlay" in s.visual.data) == 2


def test_migrated_sample_is_a_painted_story() -> None:
    """p3c-validate-images moves sample-65s to template "story" with chained prompts and a
    "percent" overlay for its 95%, and drops set, pose and items."""
    script = Script.model_validate_json(SAMPLE.read_text(encoding="utf-8"))
    assert script.template == "story"
    assert validate.problems(script) == []
    datas = [s.visual.data for s in script.scenes]
    assert all(not {"set", "pose", "items"} & set(d) for d in datas)
    assert datas[0].get("image")
    kinds = {d["overlay"]["kind"]: d["overlay"]["value"] for d in datas if "overlay" in d}
    assert kinds.get("percent") == "95%"


def test_acceptance() -> None:
    test_constants_name_the_g2b_answers()
    test_empty_data_stays_valid_in_every_template("story")
    test_paint_demo_is_valid_and_chained_with_a_painting_on_scene_1()
    test_migrated_sample_is_a_painted_story()
    test_bad_painted_data_named_by_scene_and_field({"set": "desert_rail"}, "set")
    test_bad_painted_data_named_by_scene_and_field(overlay("percent", "95"), "value")
    test_painted_keys_are_not_allowed_in_a_diagram_video("chart", "image")
    test_scene_1_needs_an_image_once_any_scene_has_one()
    test_images_are_capped_per_script_and_fewer_than_the_minimum_is_valid()
    test_overlays_are_capped_per_script()

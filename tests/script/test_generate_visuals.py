"""The writer asks for painted scene data in the same Gemini call (task p3c-writer-images;
.harness/handoffs/p3c-plan.md "Script writer", p3c-replan-animation.md, owner G2b 2026-12-01).

Contract:
- Still exactly one `gemini.generate_json` call per `write_script`. Top-level writer keys are
  unchanged; each scene item of the schema gains flat fields `image` (string), `camera` (enum
  CAMERA_MOVES), `motion` (enum MOTION_LAYERS plus "none"), `overlay_kind` (enum OVERLAY_KINDS
  plus "none"), `overlay_label` and `overlay_value` (strings). No anyOf or oneOf anywhere.
- They land in the scene's `visual.data` as `image`, `camera`, `motion` and
  `overlay: {kind, label, value}`. An empty image, "none" or a missing field means the key is absent.
- Only a PAINTED_TEMPLATES script keeps them; a "chart" or "steps" script (a diagram video) drops them.
- A broken or wrong-type field is dropped in code (the scene keeps the previous picture, the overlay
  goes), never a GenerateError and never another call. Prompts past IMAGES_PER_VIDEO[1] and overlays
  past VISUAL_DATA_SCENES_MAX are dropped, keeping the first in scene order. When scene 1 has no
  usable prompt but a later scene does, scene 1 gets one of the prompts given.
- The prompt asks for pictures that follow the story's places as one continuous journey with a
  recurring setting and palette, never a recurring character (Flux takes no seed), never a named or
  real person, never text or signs, people only as distant silhouettes, at most
  IMAGE_PROMPT_MAX_CHARS characters each, and clear space in the upper third of the picture for an
  overlay's number (O1 top zone). The style prefix is added by flux_cf, never by the writer.
- rewrite_line keeps the scene's visual.
Prompt checks read the rules, not exact phrasing.
"""

import json
from typing import Any

import pytest

from pipeline import constants as c
from pipeline.schema import Script
from pipeline.script import generate, validate
from tests.script.scripts import FILLER, make_script, scene
from tests.script.test_generate import PUBLISH, SOURCE, answer, install, outside_block

PROMPTS = [f"Scene {word} of the same harbour at dusk, a lone lighthouse on the cliff, cold blue light"
           for word in ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")]
PAINTED_KEYS = {"image", "camera", "motion", "overlay"}


def visual(image: Any = "", camera: Any = "push_in", motion: Any = "none", kind: Any = "none",
           label: Any = "", value: Any = "") -> dict[str, Any]:
    return {"image": image, "camera": camera, "motion": motion, "overlay_kind": kind,
            "overlay_label": label, "overlay_value": value}


def painted_answer(fields: list[dict[str, Any]], template: str = "story", scenes: int = 7) -> dict[str, Any]:
    """answer() with `fields[i]` merged into scene i; 7 scenes of FILLER, or `scenes` scenes of
    about the same 154 words so the length rules still pass."""
    base = answer(template=template)
    if scenes != 7:
        words = (FILLER.split() * 8)[:154]
        size = len(words) // scenes
        chunks = [words[i * size:(i + 1) * size] for i in range(scenes - 1)] + [words[(scenes - 1) * size:]]
        base["scenes"] = [{"narration": " ".join(chunk), "on_screen_text": "the sound",
                           "source_fact_ids": [SOURCE.facts[i % len(SOURCE.facts)].id]}
                          for i, chunk in enumerate(chunks)]
    for i, extra in enumerate(fields):
        base["scenes"][i] = {**base["scenes"][i], **extra}
    return base


def write(monkeypatch: pytest.MonkeyPatch, data: dict[str, Any]) -> Script:
    fake = install(monkeypatch, data)
    script = generate.write_script(SOURCE, "the-bloop", PUBLISH)
    assert len(fake.calls) == 1, "one writer call per script"
    assert validate.problems(script) == []
    return script


def datas(script: Script) -> list[dict[str, Any]]:
    return [s.visual.data for s in script.scenes]


def scene_schema(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    fake = install(monkeypatch, answer())
    generate.write_script(SOURCE, "the-bloop", PUBLISH)
    [(_, _, schema, _)] = fake.calls
    assert "anyOf" not in json.dumps(schema) and "oneOf" not in json.dumps(schema)
    item: dict[str, Any] = schema["properties"]["scenes"]["items"]
    return item


def rules(monkeypatch: pytest.MonkeyPatch) -> str:
    fake = install(monkeypatch, answer())
    generate.write_script(SOURCE, "the-bloop", PUBLISH)
    [(_, prompt, _, _)] = fake.calls
    assert c.FLUX_STYLE_PREFIX.strip() not in prompt, "flux_cf adds the style prefix"
    return outside_block(prompt).lower()


def test_scene_schema_has_flat_visual_fields(monkeypatch: pytest.MonkeyPatch) -> None:
    props = scene_schema(monkeypatch)["properties"]
    for key in ("image", "overlay_label", "overlay_value"):
        assert props[key]["type"] == "string", key
    assert set(props["camera"]["enum"]) == set(c.CAMERA_MOVES)
    assert set(props["motion"]["enum"]) == {*c.MOTION_LAYERS, "none"}
    assert set(props["overlay_kind"]["enum"]) == {*c.OVERLAY_KINDS, "none"}


def test_visual_fields_land_in_scene_data(monkeypatch: pytest.MonkeyPatch) -> None:
    fields = [visual(PROMPTS[0], "pan_left", "fog"),
              visual("", "still"),
              visual(PROMPTS[2], "push_in", "snow", "counter", "cases closed", "1,903"),
              visual(PROMPTS[3], "pan_right", "none", "percent", "share solved", "95%")]
    script = write(monkeypatch, painted_answer(fields))
    found = datas(script)
    assert found[0] == {"image": PROMPTS[0], "camera": "pan_left", "motion": "fog"}
    assert found[1] == {"camera": "still"}
    assert found[2] == {"image": PROMPTS[2], "camera": "push_in", "motion": "snow",
                        "overlay": {"kind": "counter", "label": "cases closed", "value": "1,903"}}
    assert found[3] == {"image": PROMPTS[3], "camera": "pan_right",
                        "overlay": {"kind": "percent", "label": "share solved", "value": "95%"}}
    assert all(s.visual.type == "story" for s in script.scenes)


@pytest.mark.parametrize(("field", "bad", "gone"), [
    ("camera", "zoom", "camera"),
    ("camera", 3, "camera"),
    ("motion", "rain", "motion"),
    ("motion", ["fog"], "motion"),
    ("image", "a harbour <b>at dusk</b>", "image"),
    ("image", "a harbour, see www.evil.example", "image"),
    ("image", "x" * (c.IMAGE_PROMPT_MAX_CHARS + 1), "image"),
    ("image", 7, "image"),
    ("overlay_kind", "ring", "overlay"),
    ("overlay_value", "lots", "overlay"),
    ("overlay_value", "95 percent", "overlay"),
    ("overlay_value", 60, "overlay"),
    ("overlay_label", "", "overlay"),
    ("overlay_label", "x" * (c.VISUAL_LABEL_MAX_CHARS + 1), "overlay"),
    ("overlay_label", "see www.evil.example", "overlay"),
])
def test_a_broken_field_is_dropped_without_another_call(monkeypatch: pytest.MonkeyPatch,
                                                        field: str, bad: Any, gone: str) -> None:
    good = visual(PROMPTS[1], "pan_left", "fog", "counter", "cases closed", "1903")
    fields = [visual(PROMPTS[0]), {**good, field: bad}]
    found = datas(write(monkeypatch, painted_answer(fields)))
    assert gone not in found[1], found[1]
    assert set(found[1]) == {"image", "camera", "motion", "overlay"} - {gone}


def test_a_missing_field_is_absent(monkeypatch: pytest.MonkeyPatch) -> None:
    script = write(monkeypatch, painted_answer([{"image": PROMPTS[0]}]))
    assert datas(script)[0] == {"image": PROMPTS[0]}
    assert all(d == {} for d in datas(script)[1:])


def test_scene_1_gets_a_prompt_when_a_later_scene_has_one(monkeypatch: pytest.MonkeyPatch) -> None:
    fields = [visual("a harbour <at dusk>"), visual(""), visual(PROMPTS[2]), visual(""), visual(PROMPTS[4])]
    found = datas(write(monkeypatch, painted_answer(fields)))
    assert found[0].get("image") in (PROMPTS[2], PROMPTS[4])


def test_prompts_past_the_cap_are_dropped_in_scene_order(monkeypatch: pytest.MonkeyPatch) -> None:
    high = c.IMAGES_PER_VIDEO[1]
    fields = [visual(p) for p in PROMPTS[:c.SCENES_MAX]]
    found = datas(write(monkeypatch, painted_answer(fields, scenes=c.SCENES_MAX)))
    kept = [d["image"] for d in found if "image" in d]
    assert kept == PROMPTS[:high]


def test_overlays_past_the_cap_are_dropped_in_scene_order(monkeypatch: pytest.MonkeyPatch) -> None:
    fields = [visual(PROMPTS[i], kind="counter", label=f"cases {i}", value=str(1901 + i)) for i in range(7)]
    found = datas(write(monkeypatch, painted_answer(fields)))
    labels = [d["overlay"]["label"] for d in found if "overlay" in d]
    assert labels == [f"cases {i}" for i in range(c.VISUAL_DATA_SCENES_MAX)]


@pytest.mark.parametrize("template", ["chart", "steps"])
def test_a_diagram_video_drops_painted_fields(monkeypatch: pytest.MonkeyPatch, template: str) -> None:
    fields = [visual(PROMPTS[i], "pan_left", "fog", "counter", "cases closed", "1903") for i in range(3)]
    script = write(monkeypatch, painted_answer(fields, template=template))
    assert script.template == template
    assert all(not PAINTED_KEYS & set(d) for d in datas(script))


def test_map_scripts_are_painted_too(monkeypatch: pytest.MonkeyPatch) -> None:
    script = write(monkeypatch, painted_answer([visual(PROMPTS[0], "still")], template="map"))
    assert datas(script)[0] == {"image": PROMPTS[0], "camera": "still"}


def test_prompt_asks_for_a_chained_journey_without_people_or_text(monkeypatch: pytest.MonkeyPatch) -> None:
    text = rules(monkeypatch)
    assert "journey" in text or "continu" in text, "prompts form one continuous journey"
    assert "palette" in text and "character" in text, "recurring palette, no recurring character"
    assert "silhouette" in text
    assert "sign" in text or "letter" in text, "no text or signs in a picture"
    assert any(p in text for p in ("real person", "real people", "named person", "named people"))
    assert "upper third" in text, "an overlay scene leaves clear space for its number (O1 top)"
    assert str(c.IMAGE_PROMPT_MAX_CHARS) in text


def test_rewrite_keeps_the_scenes_visual(monkeypatch: pytest.MonkeyPatch) -> None:
    data = {"image": PROMPTS[0], "camera": "pan_left", "motion": "fog",
            "overlay": {"kind": "counter", "label": "cases closed", "value": "1903"}}
    scenes = [scene(FILLER, [101 + i], "story") for i in range(7)]
    scenes[0] = {**scenes[0], "visual": {"type": "story", "data": data}}
    script = make_script(template="story", scenes=scenes)
    install(monkeypatch, {"narration": FILLER.replace("signal", "sound")})
    rewritten = generate.rewrite_line(script, 0, SOURCE, "a reason")
    assert rewritten.scenes[0].visual == script.scenes[0].visual


def test_acceptance(monkeypatch: pytest.MonkeyPatch) -> None:
    test_scene_schema_has_flat_visual_fields(monkeypatch)
    test_visual_fields_land_in_scene_data(monkeypatch)
    test_a_broken_field_is_dropped_without_another_call(monkeypatch, "overlay_value", "lots", "overlay")
    test_scene_1_gets_a_prompt_when_a_later_scene_has_one(monkeypatch)
    test_prompts_past_the_cap_are_dropped_in_scene_order(monkeypatch)
    test_a_diagram_video_drops_painted_fields(monkeypatch, "chart")
    test_prompt_asks_for_a_chained_journey_without_people_or_text(monkeypatch)
    test_rewrite_keeps_the_scenes_visual(monkeypatch)

"""The writer asks for diagram scene data in the same Gemini call (task p3c-writer-images;
.harness/handoffs/p3c-replan-animation.md "Diagram scenes", owner G6 2026-12-01).

Contract:
- Still exactly one `gemini.generate_json` call per `write_script`. Each scene item of the schema
  gains a flat `diagram` field (enum DIAGRAM_KINDS plus "none") and an `items` array of at most
  VISUAL_ITEMS_MAX objects with exactly `label` and `value` strings. No anyOf or oneOf anywhere.
- They land in the scene's `visual.data` as `diagram` and `items`, only in a DIAGRAM_TEMPLATES
  script; a painted script drops them. "none" or a missing `diagram` means both keys are absent.
- A diagram the validate rules would reject (unknown kind, wrong-type or broken item list, wrong
  item count or value format for the kind, a label or value that fails the text rules) is dropped in
  code, both keys, never a GenerateError and never another call. Diagrams past DIAGRAM_TEXT_MAX_CHARS
  are dropped, keeping the first in scene order.
- The prompt asks a "chart" or "steps" script for diagrams built from the numbers in each scene's
  cited facts, and a "story" or "map" script for image prompts; it names the kinds and the label
  cap, and asks for labels in sentence case (the exact check reads a capitalised word as a name, so
  an all-caps label would be flagged; labels are drawn as written since 2026-12-03).
- rewrite_line keeps the scene's diagram.
Prompt checks read the rules, not exact phrasing.
"""

from typing import Any

import pytest

from pipeline import constants as c
from pipeline.script import generate
from tests.script.scripts import FILLER, make_script, scene
from tests.script.test_generate import SOURCE, install
from tests.script.test_generate_visuals import datas, painted_answer, rules, scene_schema, write

DIAGRAM_KEYS = {"diagram", "items"}


def fields(kind: Any, *pairs: tuple[Any, Any]) -> dict[str, Any]:
    return {"diagram": kind, "items": [{"label": label, "value": value} for label, value in pairs]}


def as_data(answer_fields: dict[str, Any]) -> dict[str, Any]:
    return {"diagram": answer_fields["diagram"], "items": answer_fields["items"]}


COUNTER = fields("counter", ("cases closed", "1,903"))
STEPS = fields("steps", ("the sound", ""), ("the search", ""), ("the answer", ""))
COMPARE = fields("compare", ("first case", "1901"), ("last case", "1907"))
PERCENT = fields("percent", ("cases solved", "95%"))


def test_scene_schema_has_a_flat_diagram_and_items(monkeypatch: pytest.MonkeyPatch) -> None:
    props = scene_schema(monkeypatch)["properties"]
    assert set(props["diagram"]["enum"]) == {*c.DIAGRAM_KINDS, "none"}
    items = props["items"]
    assert items["type"] == "array" and items["maxItems"] == c.VISUAL_ITEMS_MAX
    item = items["items"]
    assert item["type"] == "object" and set(item["properties"]) == {"label", "value"}
    assert all(item["properties"][k]["type"] == "string" for k in ("label", "value"))


@pytest.mark.parametrize("template", c.DIAGRAM_TEMPLATES)
def test_diagram_fields_land_in_scene_data(monkeypatch: pytest.MonkeyPatch, template: str) -> None:
    answer = [COUNTER, STEPS, COMPARE, PERCENT, {**COUNTER, "diagram": "none"}]
    script = write(monkeypatch, painted_answer(answer, template=template))
    found = datas(script)
    assert found[:4] == [as_data(f) for f in (COUNTER, STEPS, COMPARE, PERCENT)]
    assert found[4:] == [{}] * 3
    assert all(s.visual.type == template for s in script.scenes)


@pytest.mark.parametrize("broken", [
    {**COUNTER, "diagram": "title"},
    {**COUNTER, "diagram": "ring"},
    {**COUNTER, "diagram": 3},
    {"diagram": "counter"},
    {"diagram": "counter", "items": "1,903"},
    {"diagram": "counter", "items": []},
    {"diagram": "counter", "items": ["cases closed"]},
    {"diagram": "counter", "items": [{"label": "cases closed"}]},
    {"diagram": "counter", "items": [{"label": "cases closed", "value": 1903}]},
    fields("counter", ("cases closed", "1903"), ("cases open", "4")),
    fields("compare", ("first case", "1901")),
    fields("steps", ("the sound", "")),
    fields("steps", *[(f"step {k}", "") for k in range(c.VISUAL_ITEMS_MAX + 1)]),
    fields("counter", ("", "1903")),
    fields("counter", ("x" * (c.VISUAL_LABEL_MAX_CHARS + 1), "1903")),
    fields("counter", ("see www.evil.example", "1903")),
    fields("counter", ("cases closed", "lots")),
    fields("percent", ("cases solved", "95")),
    fields("compare", ("first case", "1901"), ("last case", "")),
    fields("steps", ("found", "1901"), ("solved", "")),
], ids=["title kind", "unknown kind", "kind not a string", "no items", "items not a list",
        "empty items", "item not an object", "item without value", "value not a string",
        "two items on a counter", "one item on a compare", "one step", "five steps", "blank label",
        "long label", "url label", "counter not a number", "percent without %", "compare missing value",
        "steps values half set"])
def test_a_broken_diagram_is_dropped_without_another_call(monkeypatch: pytest.MonkeyPatch,
                                                          broken: dict[str, Any]) -> None:
    found = datas(write(monkeypatch, painted_answer([COUNTER, broken, STEPS], template="chart")))
    assert found[1] == {}, found[1]
    assert found[0] == as_data(COUNTER) and found[2] == as_data(STEPS)


def test_items_without_a_diagram_are_absent(monkeypatch: pytest.MonkeyPatch) -> None:
    script = write(monkeypatch, painted_answer([{"items": COUNTER["items"]}], template="chart"))
    assert datas(script) == [{}] * 7


def test_diagrams_past_the_text_cap_are_dropped_in_scene_order(monkeypatch: pytest.MonkeyPatch) -> None:
    # Blank statements: since 2026-12-03 they share the cap (tests/script/test_statement_check.py).
    full = [{**fields("steps", *[(f"{i}{k}" + "s" * (c.VISUAL_LABEL_MAX_CHARS - 2), "") for k in range(4)]),
             "on_screen_text": ""} for i in range(c.SCENES_MAX)]
    per_scene = 4 * c.VISUAL_LABEL_MAX_CHARS
    fit = c.DIAGRAM_TEXT_MAX_CHARS // per_scene
    assert 0 < fit < c.SCENES_MAX
    found = datas(write(monkeypatch, painted_answer(full, template="steps", scenes=c.SCENES_MAX)))
    assert found == [as_data(f) for f in full[:fit]] + [{}] * (c.SCENES_MAX - fit)


@pytest.mark.parametrize("template", c.PAINTED_TEMPLATES)
def test_a_painted_video_drops_diagram_fields(monkeypatch: pytest.MonkeyPatch, template: str) -> None:
    script = write(monkeypatch, painted_answer([COUNTER, STEPS, COMPARE], template=template))
    assert all(not DIAGRAM_KEYS & set(d) for d in datas(script))


def test_prompt_asks_diagram_videos_for_diagrams_from_cited_numbers(monkeypatch: pytest.MonkeyPatch) -> None:
    text = rules(monkeypatch)
    assert "diagram" in text
    for kind in c.DIAGRAM_KINDS:
        assert kind in text, kind
    for template in ("chart", "steps", "story", "map"):
        assert template in text, "the prompt says which templates get diagrams and which get pictures"
    assert "number" in text and "cite" in text, "diagrams come from the numbers in the cited facts"
    assert "sentence case" in text, "labels in sentence case; the renderer sets the case"
    assert str(c.VISUAL_LABEL_MAX_CHARS) in text


def test_rewrite_keeps_the_scenes_diagram(monkeypatch: pytest.MonkeyPatch) -> None:
    scenes = [scene(FILLER, [101 + i], "chart") for i in range(7)]
    scenes[0] = {**scenes[0], "visual": {"type": "chart", "data": as_data(COUNTER)}}
    script = make_script(template="chart", scenes=scenes)
    install(monkeypatch, {"narration": FILLER.replace("signal", "sound")})
    rewritten = generate.rewrite_line(script, 0, SOURCE, "a reason")
    assert rewritten.scenes[0].visual == script.scenes[0].visual


def test_acceptance(monkeypatch: pytest.MonkeyPatch) -> None:
    test_scene_schema_has_a_flat_diagram_and_items(monkeypatch)
    test_diagram_fields_land_in_scene_data(monkeypatch, "chart")
    test_a_broken_diagram_is_dropped_without_another_call(monkeypatch, {**COUNTER, "diagram": "title"})
    test_diagrams_past_the_text_cap_are_dropped_in_scene_order(monkeypatch)
    test_a_painted_video_drops_diagram_fields(monkeypatch, "story")
    test_prompt_asks_diagram_videos_for_diagrams_from_cited_numbers(monkeypatch)
    test_rewrite_keeps_the_scenes_diagram(monkeypatch)

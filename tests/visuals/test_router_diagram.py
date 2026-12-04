"""Router renders chart and steps scripts as diagram videos (task p3c-router-diagram).

Written against the router after p3c-router-paint: `build_scenes_ass(script, timings, *, painted)` and
one `scene_spans` span per scene (read by `.index`, `.start`, `.end`). A diagram script reaches the
router with painted=False, since plan_shots returns [] for chart and steps.

Rules pinned here (router.py is not locked):
- A DIAGRAM_TEMPLATES script with at least one `diagram` key: diagram.background_events(0, last) once,
  and diagram.diagram_events(kind, items, start, end) per diagram scene in scene order, start being
  its span's start; last is timings[-1].end + SCENE_TAIL_S. No set, no overlays, no images.
- Every keyed scene shows its own statement line: diagram.statement_events(on_screen_text, start,
  end) with its span's start and end (the last scene's end is last).
- A chart or steps script with no diagram key takes the flat set fallback, as today.
- The diagram functions are called through the `diagram` module, so tests can replace them.

Owner decision 2026-12-03 (M1b visual QA, replaces the hold rule of 2026-12-02): a scene with no
diagram key no longer holds the diagram before it. It clears it and shows its statement large in
DIAGRAM_AREA (diagram.big_statement_events) instead of the top line, and each diagram ends at its own
span's end. Those rules, and the diagram end times, are pinned in test_router_diagram_clear.py (task
p3c-diagram-scenes); this file pins only what holds before and after that change.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from pipeline import constants as c
from pipeline.schema import Script, WordTiming
from pipeline.visuals import art, ass_kit, diagram, overlays, router
from tests.visuals.ass_parse import drawing, events, shown_text, visible

ROOT = Path(__file__).resolve().parent.parent.parent
DEMO = json.loads((ROOT / "tests" / "fixtures" / "scripts" / "diagram-demo.json").read_text(encoding="utf-8"))
BACKGROUND_LAYER, DIAGRAM_LAYER, STATEMENT_LAYER, BIG_LAYER = 3, 9, 11, 12


def from_json(data: dict[str, Any]) -> Script:
    return Script.model_validate_json(json.dumps(data))


def with_data(data: list[dict[str, Any]], template: str = "chart") -> Script:
    """diagram-demo with each scene's visual.data replaced, in order."""
    scenes = [{**s, "visual": {"type": s["visual"]["type"], "data": d}}
              for s, d in zip(DEMO["scenes"], data, strict=True)]
    return from_json({**DEMO, "template": template, "scenes": scenes})


def timings_for(s: Script, step: float = 0.4) -> list[WordTiming]:
    words = s.narration_words()
    return [WordTiming(word=w, start=i * step, end=i * step + step) for i, w in enumerate(words)]


def keyed(kind: str = "counter") -> dict[str, Any]:
    its = {"counter": [{"label": "Heaviest stone, kg", "value": "300"}],
           "steps": [{"label": "Wind?", "value": ""}, {"label": "Pranks?", "value": ""}]}[kind]
    return {"diagram": kind, "items": its}


class Calls:
    def __init__(self) -> None:
        self.background: list[tuple[float, float]] = []
        self.diagrams: list[tuple[str, list[dict[str, str]], float, float]] = []
        self.statements: list[tuple[str, float, float]] = []
        self.big: list[tuple[str, float, float]] = []


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> Calls:
    return fake_modules(monkeypatch)


def fake_modules(monkeypatch: pytest.MonkeyPatch) -> Calls:
    """Fakes the diagram functions with one marker event each, and makes sets and overlays fail."""
    rec = Calls()

    def background(start: float, end: float) -> list[str]:
        rec.background.append((start, end))
        return [ass_kit.dialogue(start, end, BACKGROUND_LAYER, "background")]

    def scene(kind: str, items: list[dict[str, str]], start: float, end: float) -> list[str]:
        rec.diagrams.append((kind, items, start, end))
        return [ass_kit.dialogue(start, end, DIAGRAM_LAYER, f"diagram {kind}")]

    def statement(text: str, start: float, end: float) -> list[str]:
        rec.statements.append((text, start, end))
        return [ass_kit.dialogue(start, end, STATEMENT_LAYER, "statement")]

    def big(text: str, start: float, end: float) -> list[str]:
        rec.big.append((text, start, end))
        return [ass_kit.dialogue(start, end, BIG_LAYER, "big statement")]

    def refuse(*_: Any, **__: Any) -> Any:
        raise AssertionError("a diagram video draws no set and no overlay")

    monkeypatch.setattr(diagram, "background_events", background)
    monkeypatch.setattr(diagram, "diagram_events", scene)
    monkeypatch.setattr(diagram, "statement_events", statement)
    monkeypatch.setattr(diagram, "big_statement_events", big, raising=False)
    monkeypatch.setattr(art, "load_set", refuse)
    monkeypatch.setattr(overlays, "overlay_events", refuse)
    return rec


def spans_by_index(s: Script, timings: list[WordTiming]) -> dict[int, Any]:
    return {sp.index: sp for sp in router.scene_spans(s, timings)}


def expected(s: Script, timings: list[WordTiming]) -> list[tuple[str, list[dict[str, str]], float]]:
    spans = spans_by_index(s, timings)
    return [(sc.visual.data["diagram"], sc.visual.data["items"], spans[k].start)
            for k, sc in enumerate(s.scenes) if "diagram" in sc.visual.data]


def check(rec: Calls, s: Script, timings: list[WordTiming], text: str) -> None:
    assert text.startswith("[Script Info]")
    assert rec.background == [pytest.approx((0.0, timings[-1].end + c.SCENE_TAIL_S))]
    want = expected(s, timings)
    assert [(k, i) for k, i, _, _ in rec.diagrams] == [(k, i) for k, i, _ in want]
    for (_, _, a, _), (_, _, wa) in zip(rec.diagrams, want, strict=True):
        assert a == pytest.approx(wa)
    spans = spans_by_index(s, timings)
    last = timings[-1].end + c.SCENE_TAIL_S
    for k, sc in enumerate(s.scenes):
        if "diagram" in sc.visual.data:
            said = (sc.on_screen_text, spans[k].start, spans[k].end if k < len(s.scenes) - 1 else last)
            assert said in [(t, pytest.approx(a), pytest.approx(b)) for t, a, b in rec.statements], k
    allowed = {BACKGROUND_LAYER, STATEMENT_LAYER, BIG_LAYER} | ({DIAGRAM_LAYER} if want else set())
    assert {e.layer for e in events(text)} <= allowed, "nothing but background, diagrams and statements"
    first = min(e.layer for e in events(text))
    assert events(text)[0].layer == first == BACKGROUND_LAYER, "the background is drawn first"


def test_diagram_demo_gets_background_and_one_diagram_per_keyed_scene(calls: Calls) -> None:
    s = from_json(DEMO)
    timings = timings_for(s)
    text = router.build_scenes_ass(s, timings, painted=False)
    check(calls, s, timings, text)
    assert [k for k, *_ in calls.diagrams] == ["counter", "steps", "percent", "steps", "compare"]
    assert calls.diagrams[0][2] > 0.0, "scene 1 has no diagram, so the bare background shows first"


def test_single_diagram_in_the_last_scene(calls: Calls) -> None:
    data: list[dict[str, Any]] = [{}] * (len(DEMO["scenes"]) - 1) + [keyed("steps")]
    s = with_data(data)
    timings = timings_for(s)
    check(calls, s, timings, router.build_scenes_ass(s, timings, painted=False))
    assert len(calls.diagrams) == 1


@pytest.mark.parametrize("template", c.DIAGRAM_TEMPLATES)
def test_no_diagram_key_takes_the_set_fallback(monkeypatch: pytest.MonkeyPatch, template: str) -> None:
    loaded: list[str] = []
    rec = fake_modules(monkeypatch)
    monkeypatch.setattr(art, "load_set", lambda set_id, *_, **__: loaded.append(set_id) or fake_set())
    s = with_data([{}] * len(DEMO["scenes"]), template=template)
    text = router.build_scenes_ass(s, timings_for(s), painted=False)
    assert rec.background == rec.diagrams == rec.statements == rec.big == [], "no diagram without a key"
    assert set(loaded) == {c.DEFAULT_SET[template]}
    assert events(text)


def fake_set() -> art.SetArt:
    return art.SetArt.model_validate({
        "name": "x", "outline_colour": "ink", "palette": {"ink": "000000"},
        "layers": [
            {"depth": "far", "shapes": [{"layer": 0, "fill": "ink", "outline": 0,
                                         "path": "m 0 0 l 1080 0 l 1080 1920"}]},
            {"depth": "near", "shapes": [{"layer": 1, "fill": "ink", "outline": 0,
                                          "path": "m 0 1000 l 900 1000 l 900 1900"}]},
        ],
    })


def test_real_modules_build_a_clean_scenes_file() -> None:
    s = from_json(DEMO)
    timings = timings_for(s)
    text = router.build_scenes_ass(s, timings, painted=False)
    assert not any(ord(ch) < 0x20 and ch not in "\r\n" for ch in text), "control byte in scenes.ass"
    evs = events(text)
    assert min(e.layer for e in evs) == diagram.BACKGROUND_LAYER == evs[0].layer
    assert max(e.end for e in evs) == pytest.approx(timings[-1].end + c.SCENE_TAIL_S, abs=0.02)
    spans = spans_by_index(s, timings)
    for k, scene in enumerate(s.scenes):
        mid = (spans[k].start + spans[k].end) / 2
        if "diagram" in scene.visual.data:
            assert any(e.layer > diagram.BACKGROUND_LAYER and e.start <= mid < e.end for e in evs), k
        words = " ".join(shown_text(e.text) for e in visible(evs, mid) if drawing(e.text) is None)
        assert scene.on_screen_text in words, f"scene {k + 1} shows its statement"


def test_acceptance(monkeypatch: pytest.MonkeyPatch) -> None:
    """diagram-demo is a diagram video: background plus one diagram per keyed scene, no set and no
    overlays; a chart script with no keys keeps the set fallback."""
    test_real_modules_build_a_clean_scenes_file()
    with monkeypatch.context() as m:
        test_diagram_demo_gets_background_and_one_diagram_per_keyed_scene(fake_modules(m))
    with monkeypatch.context() as m:
        test_no_diagram_key_takes_the_set_fallback(m, "chart")

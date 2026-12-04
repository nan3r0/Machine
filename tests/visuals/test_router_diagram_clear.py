"""A scene with no diagram clears it and shows its statement large (task p3c-diagram-scenes; owner
decisions 2026-12-03 after the M1b visual QA, 5a and 5b, plan in .harness/handoffs/
p3c-diagram-fixes-plan.md). Replaces the hold rule of 2026-12-02 (p3c-router-diagram).

Rules for a DIAGRAM_TEMPLATES script with at least one `diagram` key (last is timings[-1].end +
SCENE_TAIL_S, and a scene's end is its span's end, the last scene's being last):
- diagram.background_events(0, last) once, first.
- A scene with a diagram key: diagram.diagram_events(kind, items, start, end) over its own span only,
  and diagram.statement_events(on_screen_text, start, end), the top line.
- A scene with no diagram key: diagram.big_statement_events(on_screen_text, start, end) and nothing
  else: no statement_events call and no diagram on screen during it.
- No set, no overlays, no images; called through the `diagram` module. A chart or steps script with
  no key at all keeps the flat set fallback (test_router_diagram.py).
"""

from typing import Any

import pytest

from pipeline import constants as c
from pipeline.schema import Script, WordTiming
from pipeline.visuals import diagram, router
from tests.visuals.ass_parse import drawing, events, pos, shown_text, visible
from tests.visuals.test_router_diagram import (
    DEMO,
    Calls,
    fake_modules,
    from_json,
    keyed,
    spans_by_index,
    timings_for,
    with_data,
)


def ends(s: Script, timings: list[WordTiming]) -> list[tuple[float, float]]:
    spans = spans_by_index(s, timings)
    last = timings[-1].end + c.SCENE_TAIL_S
    return [(spans[k].start, spans[k].end if k < len(s.scenes) - 1 else last) for k in range(len(s.scenes))]


def check(rec: Calls, s: Script, timings: list[WordTiming]) -> None:
    windows = ends(s, timings)
    assert rec.background == [pytest.approx((0.0, timings[-1].end + c.SCENE_TAIL_S))]
    want_diagrams = [(sc.visual.data["diagram"], sc.visual.data["items"], *windows[k])
                     for k, sc in enumerate(s.scenes) if "diagram" in sc.visual.data]
    said = [(sc.on_screen_text, *windows[k], "diagram" in sc.visual.data) for k, sc in enumerate(s.scenes)]
    want_lines = [(t, a, b) for t, a, b, keyed_ in said if keyed_]
    want_big = [(t, a, b) for t, a, b, keyed_ in said if not keyed_]
    assert [(k, i) for k, i, _, _ in rec.diagrams] == [(k, i) for k, i, _, _ in want_diagrams]
    for (_, _, a, b), (_, _, wa, wb) in zip(rec.diagrams, want_diagrams, strict=True):
        assert (a, b) == pytest.approx((wa, wb)), "a diagram runs over its own scene only"
    for got, want, what in ((rec.statements, want_lines, "top line"), (rec.big, want_big, "big statement")):
        assert [t for t, _, _ in got] == [t for t, _, _ in want], what
        for (_, a, b), (_, wa, wb) in zip(got, want, strict=True):
            assert (a, b) == pytest.approx((wa, wb)), what


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> Calls:
    return fake_modules(monkeypatch)


def test_diagram_demo_clears_between_diagrams(calls: Calls) -> None:
    s = from_json(DEMO)
    timings = timings_for(s)
    router.build_scenes_ass(s, timings, painted=False)
    check(calls, s, timings)
    keyless = [DEMO["scenes"][k]["on_screen_text"] for k in (0, 6)]
    assert [t for t, _, _ in calls.big] == keyless


def test_scene_without_a_key_clears_the_diagram_before_it(calls: Calls) -> None:
    data: list[dict[str, Any]] = [keyed("counter"), {}, {}, keyed("steps")] + [{}] * (len(DEMO["scenes"]) - 4)
    s = with_data(data, template="steps")
    timings = timings_for(s)
    router.build_scenes_ass(s, timings, painted=False)
    check(calls, s, timings)
    spans = spans_by_index(s, timings)
    assert calls.diagrams[0][2:] == pytest.approx((0.0, spans[0].end)), "not held over scenes 2 and 3"


def test_last_scene_without_a_key_runs_its_big_statement_to_the_tail(calls: Calls) -> None:
    data: list[dict[str, Any]] = [keyed("steps")] + [{}] * (len(DEMO["scenes"]) - 1)
    s = with_data(data)
    timings = timings_for(s)
    router.build_scenes_ass(s, timings, painted=False)
    check(calls, s, timings)
    assert calls.big[-1][2] == pytest.approx(timings[-1].end + c.SCENE_TAIL_S)


def test_real_modules_show_no_stale_diagram() -> None:
    """diagram-demo with the real modules: at the middle of each keyless scene (1 and 7) only the
    background is drawn and its statement shows inside DIAGRAM_AREA; keyed scenes keep the top line."""
    s = from_json(DEMO)
    timings = timings_for(s)
    evs = events(router.build_scenes_ass(s, timings, painted=False))
    spans = spans_by_index(s, timings)
    for k, scene in enumerate(s.scenes):
        mid = (spans[k].start + spans[k].end) / 2
        now = visible(evs, mid)
        words = [e for e in now if drawing(e.text) is None]
        said = " ".join(shown_text(e.text) for e in words)
        if "diagram" in scene.visual.data:
            assert scene.on_screen_text in said, f"scene {k + 1} shows its statement"
            assert any(e.layer > diagram.BACKGROUND_LAYER for e in now if drawing(e.text) is not None), k
            continue
        assert said == scene.on_screen_text, f"scene {k + 1} shows its statement and nothing else"
        assert all(e.layer == diagram.BACKGROUND_LAYER for e in now if drawing(e.text) is not None), (
            f"scene {k + 1} has no diagram, so none is drawn")
        top, bottom = c.DIAGRAM_AREA[1], c.DIAGRAM_AREA[3]
        assert all(top <= y <= bottom for y in (pos_y(e.text) for e in words)), f"scene {k + 1} in the area"


def pos_y(text: str) -> float:
    found = pos(text)
    assert found, text[:60]
    return found[1]


def test_acceptance(monkeypatch: pytest.MonkeyPatch) -> None:
    """diagram-demo: scene 1 and scene 7 show their statements large with no diagram; every diagram
    holds only over its own scene."""
    test_real_modules_show_no_stale_diagram()
    with monkeypatch.context() as m:
        test_diagram_demo_clears_between_diagrams(fake_modules(m))
    with monkeypatch.context() as m:
        test_scene_without_a_key_clears_the_diagram_before_it(fake_modules(m))

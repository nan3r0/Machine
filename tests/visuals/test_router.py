"""Visual router for painted videos (task p3c-router-paint, contracts in pipeline/visuals/router.py).

Rules pinned here beyond the docstrings (p3c-contracts-render-rest):
- scene_spans has no intro and no outro: one span per scene, the hook in scene 0, the loop line in
  the last scene.
- plan_shots skips a picture change when it comes less than SHOT_MIN_S after the start of the shot
  kept before it, or less than SHOT_MIN_S before timings[-1].end; the painting before it holds.
- build_scenes_ass(script, timings, *, painted) draws only overlays.overlay_events for each overlay
  scene when `painted`, and the flat set DEFAULT_SET[template] for every scene plus those overlays
  when not. Both are called through their modules (`overlays.overlay_events`, `art.load_set`), so
  tests can replace them.
"""

import importlib.util
import json
import tempfile
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from pipeline import constants as c
from pipeline.schema import Script, WordTiming
from pipeline.visuals import art, ass_kit, overlays, router
from tests.visuals.ass_parse import drawing, events, visible

ROOT = Path(__file__).resolve().parent.parent.parent
BASE = json.loads((ROOT / "queue" / "approved" / "sample-65s.json").read_text(encoding="utf-8"))
OVERLAY_LAYER = 77
CHAIN = (c.CHAIN_OPEN_ZOOM, c.CHAIN_END_ZOOM)


def from_json(data: dict[str, Any]) -> Script:
    """Script is strict, so dates must come through JSON, as script files are parsed."""
    return Script.model_validate_json(json.dumps(data))


def script(hook: int, scenes: list[int], loop: int, data: list[dict[str, Any]] | None = None,
           template: str = "story") -> Script:
    return from_json({
        **BASE,
        "template": template,
        "hook": " ".join(["word"] * hook),
        "loop_line": " ".join(["word"] * loop),
        "scenes": [
            {
                "narration": " ".join(["word"] * n),
                "on_screen_text": "",
                "visual": {"type": "story", "data": (data or [{}] * len(scenes))[i]},
                "source_fact_ids": [1],
            }
            for i, n in enumerate(scenes)
        ],
    })


def timings_for(s: Script, step: float = 0.4, gap: float = 0.0) -> list[WordTiming]:
    return [WordTiming(word=w, start=i * (step + gap), end=i * (step + gap) + step)
            for i, w in enumerate(s.narration_words())]


def paint(images: Path, *numbers: int) -> None:
    images.mkdir(parents=True, exist_ok=True)
    for n in numbers:
        (images / f"{n}.jpg").write_bytes(b"\xff\xd8\xff\xd9")


def prompt(**extra: Any) -> dict[str, Any]:
    return {"image": "A dark harbour at night, open sky in the upper third", **extra}


# --- scene_spans -----------------------------------------------------------------------------------

@given(st.integers(1, 20), st.lists(st.integers(1, 30), min_size=1, max_size=10), st.integers(1, 30),
       st.floats(0.1, 0.8), st.floats(0.0, 0.5))
def test_spans_cover_the_voice_with_no_intro_or_outro(hook: int, scenes: list[int], loop: int,
                                                      step: float, gap: float) -> None:
    s = script(hook, scenes, loop)
    timings = timings_for(s, step, gap)
    spans = router.scene_spans(s, timings)
    assert [sp.index for sp in spans] == list(range(len(scenes))), "one span per scene, in order"
    assert spans[0].start == 0, "the hook belongs to scene 0"
    assert spans[-1].end == timings[-1].end, "the loop line belongs to the last scene"
    assert all(sp.start <= sp.end for sp in spans)
    assert all(a.end == b.start for a, b in zip(spans, spans[1:], strict=False)), "no gap, no overlap"
    first = hook
    for k in range(1, len(scenes)):
        first += scenes[k - 1]
        assert spans[k].start == pytest.approx(timings[first].start)


def test_word_count_mismatch_raises() -> None:
    s = script(3, [5, 5], 4)
    with pytest.raises(ValueError):
        router.scene_spans(s, timings_for(s)[:-1])


# --- plan_shots ------------------------------------------------------------------------------------

def test_one_shot_per_painted_scene(tmp_path: Path) -> None:
    data = [prompt(camera="push_in", motion="fog"), prompt(camera="pan_left"),
            prompt(camera="still", motion="snow"), prompt(motion="dust")]
    s = script(2, [10, 10, 10, 10], 2, data)
    timings = timings_for(s)
    paint(tmp_path, 1, 2, 3, 4)
    shots = router.plan_shots(s, timings, tmp_path)
    spans = router.scene_spans(s, timings)
    assert [sh.image for sh in shots] == [tmp_path / f"{n}.jpg" for n in (1, 2, 3, 4)]
    assert [sh.start for sh in shots] == pytest.approx([0.0, spans[1].start, spans[2].start, spans[3].start])
    assert [sh.camera for sh in shots] == ["push_in", "pan_left", "still", c.DEFAULT_CAMERA]
    assert [sh.motion for sh in shots] == ["fog", None, "snow", "dust"]
    assert all(sh.zoom == CHAIN for sh in shots), "every cut ends zoomed in and the next opens pulled out"
    assert all(sh.reveals == () for sh in shots)


def test_scene_without_image_or_file_extends_the_shot_before(tmp_path: Path) -> None:
    data = [prompt(), {"camera": "pan_left"}, prompt(camera="pan_right"), prompt()]
    s = script(2, [10, 10, 10, 10], 2, data)
    timings = timings_for(s)
    paint(tmp_path, 1, 4)  # scene 3 has a prompt but no file
    (tmp_path / "2.jpg").write_bytes(b"\xff\xd8\xff\xd9")  # a file without a prompt is not a painting
    shots = router.plan_shots(s, timings, tmp_path)
    spans = router.scene_spans(s, timings)
    assert [sh.image for sh in shots] == [tmp_path / "1.jpg", tmp_path / "4.jpg"]
    assert [sh.start for sh in shots] == pytest.approx([0.0, spans[3].start])


def test_first_painting_found_shows_from_zero(tmp_path: Path) -> None:
    percent = {"kind": "percent", "label": "still unexplored", "value": "40%"}
    data = [prompt(camera="push_in", overlay=percent), prompt(camera="pan_right", motion="fog"), {}]
    s = script(2, [10, 10, 10], 2, data)
    paint(tmp_path, 2)
    [shot] = router.plan_shots(s, timings_for(s), tmp_path)
    assert (shot.image, shot.start, shot.camera, shot.motion) == (tmp_path / "2.jpg", 0.0, "pan_right", "fog")
    assert [r.share for r in shot.reveals] == [0.4], "scene 1 is held by the first shot, so is its reveal"


def test_a_short_shot_keeps_the_painting_before(tmp_path: Path) -> None:
    # 0.4 s a word: scene 1 from 0, scene 2 at 4.0 s, scene 3 at 4.8 s (0.8 s later), scene 4 at
    # 8.8 s and the last word ends at 9.6 s (0.8 s after scene 4 starts).
    s = script(2, [8, 2, 10, 1], 1, [prompt(), prompt(), prompt(), prompt()])
    timings = timings_for(s)
    paint(tmp_path, 1, 2, 3, 4)
    shots = router.plan_shots(s, timings, tmp_path)
    assert [sh.image.name for sh in shots] == ["1.jpg", "2.jpg"]
    assert [sh.start for sh in shots] == pytest.approx([0.0, 4.0])


def test_percent_overlay_reveals_on_the_shot_holding_its_scene(tmp_path: Path) -> None:
    data = [prompt(), {"overlay": {"kind": "percent", "label": "still unexplored", "value": "95%"}},
            prompt(overlay={"kind": "counter", "label": "kilometres apart", "value": "3,219"}),
            {"overlay": {"kind": "timer", "label": "the whole call", "value": "72"}}]
    s = script(2, [10, 10, 10, 10], 2, data)
    timings = timings_for(s)
    paint(tmp_path, 1, 3)
    first, second = router.plan_shots(s, timings, tmp_path)
    spans = router.scene_spans(s, timings)
    [reveal] = first.reveals
    assert (reveal.share, reveal.start, reveal.end) == pytest.approx(
        (0.95, spans[1].start + c.OVERLAY_DELAY_S, spans[1].end))
    assert second.reveals == (), "a counter or timer has no reveal"


def test_a_reveal_on_the_last_scene_lasts_as_long_as_its_overlay(tmp_path: Path) -> None:
    """p3c-render-fixes: build_scenes_ass runs the last scene's overlay SCENE_TAIL_S past the last word,
    so its fog must too, or the trailing silence shows the number with no fog (M1 visual QA)."""
    percent = {"kind": "percent", "label": "still unexplored", "value": "95%"}
    s = script(2, [10, 10], 2, [prompt(), {"overlay": percent}])
    timings = timings_for(s)
    paint(tmp_path, 1)
    [shot] = router.plan_shots(s, timings, tmp_path)
    [reveal] = shot.reveals
    assert reveal.end == pytest.approx(timings[-1].end + c.SCENE_TAIL_S), "the last scene's overlay end"


@pytest.mark.parametrize("case", ["no prompts", "no files", "no folder", "chart template", "steps template"])
def test_no_painting_means_no_shots(tmp_path: Path, case: str) -> None:
    template = case.split()[0] if case.endswith("template") else "story"
    data = [{} if case == "no prompts" else prompt() for _ in range(3)]
    s = script(2, [10, 10, 10], 2, data, template)
    images = tmp_path / "images"
    if case != "no folder":
        images.mkdir()
    if case not in ("no files", "no folder"):
        paint(images, 1, 2, 3)
    assert router.plan_shots(s, timings_for(s), images) == []


@settings(max_examples=60, deadline=None)
@given(st.lists(st.tuples(st.integers(1, 25), st.booleans(), st.booleans()), min_size=1, max_size=10),
       st.floats(0.1, 0.8))
def test_shots_are_ordered_long_enough_and_skip_only_when_needed(
        scenes: list[tuple[int, bool, bool]], step: float) -> None:
    data = [prompt() if wants else {} for _, wants, _ in scenes]
    s = script(1, [n for n, _, _ in scenes], 1, data)
    timings = timings_for(s, step)
    with tempfile.TemporaryDirectory() as folder:
        images = Path(folder)
        found = [k + 1 for k, (_, wants, file) in enumerate(scenes) if wants and file]
        paint(images, *found)
        shots = router.plan_shots(s, timings, images)
    if not found:
        assert shots == []
        return
    end = timings[-1].end
    starts = [sh.start for sh in shots]
    assert starts[0] == 0 and shots[0].image.name == f"{found[0]}.jpg"
    assert all(b - a >= c.SHOT_MIN_S - 1e-9 for a, b in zip(starts, starts[1:], strict=False))
    assert all(end - x >= c.SHOT_MIN_S - 1e-9 for x in starts[1:])
    spans = router.scene_spans(s, timings)
    shown = {sh.image.name: sh.start for sh in shots}
    for n in found[1:]:
        at = spans[n - 1].start
        if f"{n}.jpg" in shown:
            assert shown[f"{n}.jpg"] == pytest.approx(at), "a shot starts where its scene starts"
            continue
        before = max(x for x in starts if x <= at)
        assert at - before < c.SHOT_MIN_S or end - at < c.SHOT_MIN_S, f"scene {n} skipped without need"
    assert all(sh.zoom == CHAIN for sh in shots)


# --- build_scenes_ass ------------------------------------------------------------------------------

def fake_set(name: str) -> art.SetArt:
    """A two-layer set whose far path has a height unique to `name`, so tests can tell sets apart."""
    height = 100 + sum(map(ord, name)) % 1500
    return art.SetArt.model_validate({
        "name": name, "outline_colour": "ink", "palette": {"ink": "000000"},
        "layers": [
            {"depth": "far", "shapes": [{"layer": 0, "fill": "ink", "outline": 0,
                                         "path": f"m 0 0 l 1080 0 l 1080 {height}"}]},
            {"depth": "near", "shapes": [{"layer": 1, "fill": "ink", "outline": 0,
                                          "path": "m 0 1000 l 900 1000 l 900 1900"}]},
        ],
    })


OVERLAID = [prompt(), {"overlay": {"kind": "counter", "label": "kilometres apart", "value": "3,219"}},
            prompt(), prompt(overlay={"kind": "percent", "label": "still unexplored", "value": "95%"})]


def fake_overlays(monkeypatch: pytest.MonkeyPatch) -> list[tuple[Any, ...]]:
    """Replaces overlays.overlay_events with one marker event per call and returns the calls."""
    calls: list[tuple[Any, ...]] = []

    def fake(kind: str, label: str, value: str, start: float, end: float, **_: Any) -> list[str]:
        calls.append((kind, label, value, start, end))
        return [ass_kit.dialogue(start, end, OVERLAY_LAYER, f"overlay {kind} {value}")]

    monkeypatch.setattr(overlays, "overlay_events", fake)
    return calls


@pytest.fixture
def overlay_calls(monkeypatch: pytest.MonkeyPatch) -> list[tuple[Any, ...]]:
    return fake_overlays(monkeypatch)


def check_overlays(calls: list[tuple[Any, ...]], spans: list[router.Span]) -> None:
    assert [call[:3] for call in calls] == [("counter", "kilometres apart", "3,219"),
                                           ("percent", "still unexplored", "95%")]
    (_, _, _, start1, end1), (_, _, _, start3, end3) = calls
    assert (start1, end1) == pytest.approx((spans[1].start, spans[1].end))
    assert start3 == pytest.approx(spans[3].start)
    assert spans[3].end - 1e-6 <= end3 <= spans[3].end + c.SCENE_TAIL_S + 1e-6


def test_painted_script_gets_overlays_only(monkeypatch: pytest.MonkeyPatch,
                                           overlay_calls: list[tuple[Any, ...]]) -> None:
    def no_set(*_: Any, **__: Any) -> art.SetArt:
        raise AssertionError("a painted video draws no set")

    monkeypatch.setattr(art, "load_set", no_set)
    s = script(2, [10, 10, 10, 10], 2, OVERLAID)
    timings = timings_for(s)
    text = router.build_scenes_ass(s, timings, painted=True)
    assert text.startswith("[Script Info]")
    assert {e.layer for e in events(text)} == {OVERLAY_LAYER}, "nothing but the overlays"
    check_overlays(overlay_calls, router.scene_spans(s, timings))


def test_painted_script_without_overlays_has_no_events(monkeypatch: pytest.MonkeyPatch,
                                                       overlay_calls: list[tuple[Any, ...]]) -> None:
    monkeypatch.setattr(art, "load_set", lambda *_, **__: fake_set("x"))
    s = script(2, [10, 10], 2, [prompt(), prompt()])
    text = router.build_scenes_ass(s, timings_for(s), painted=True)
    assert text.startswith("[Script Info]") and events(text) == [] and overlay_calls == []


def test_fallback_draws_the_default_set_and_the_overlays(monkeypatch: pytest.MonkeyPatch,
                                                         overlay_calls: list[tuple[Any, ...]]) -> None:
    loaded: list[str] = []
    monkeypatch.setattr(art, "load_set", lambda set_id, *_, **__: loaded.append(set_id) or fake_set(set_id))
    s = script(2, [10, 10, 10, 10], 2, OVERLAID)
    timings = timings_for(s)
    text = router.build_scenes_ass(s, timings, painted=False)
    assert text.startswith("[Script Info]")
    assert not any(ord(ch) < 0x20 and ch not in "\r\n" for ch in text), "control byte in scenes.ass"
    assert set(loaded) == {c.DEFAULT_SET[s.template]}, "one set for the whole video, never a mix"
    evs = events(text)
    far = fake_set(c.DEFAULT_SET[s.template]).layers[0].shapes[0].path
    spans = router.scene_spans(s, timings)
    for sp in spans:
        assert far in {drawing(e.text) for e in visible(evs, (sp.start + sp.end) / 2)}, sp
    assert max(e.end for e in evs) >= timings[-1].end + c.SCENE_TAIL_S - 0.01
    check_overlays(overlay_calls, spans)


@pytest.mark.parametrize("module", ["pipeline.visuals.character", "pipeline.visuals.cards",
                                    "pipeline.visuals.charts", "pipeline.voice.levels"])
def test_host_modules_are_gone(module: str) -> None:
    assert importlib.util.find_spec(module) is None, f"{module} is retired with the host"


def test_acceptance(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Spans with no host; one chained shot per painting, short shots skipped, percent reveals;
    overlays only on a painted video and the flat set plus overlays on the fallback; host code gone."""
    test_spans_cover_the_voice_with_no_intro_or_outro()
    test_word_count_mismatch_raises()
    cases = [test_one_shot_per_painted_scene, test_scene_without_image_or_file_extends_the_shot_before,
             test_first_painting_found_shows_from_zero, test_a_short_shot_keeps_the_painting_before,
             test_percent_overlay_reveals_on_the_shot_holding_its_scene]
    for number, case in enumerate(cases):
        case(tmp_path / str(number))
    test_shots_are_ordered_long_enough_and_skip_only_when_needed()
    test_painted_script_gets_overlays_only(monkeypatch, fake_overlays(monkeypatch))
    test_fallback_draws_the_default_set_and_the_overlays(monkeypatch, fake_overlays(monkeypatch))
    for module in ("pipeline.visuals.character", "pipeline.voice.levels"):
        test_host_modules_are_gone(module)

"""Toon scene contract (p3g-scene): cue times, text boxes, headline, counter, THEORY, regions, grid,
cut boxes, globe window and the whole build of the parity fixtures.

Builds the locked toon fixtures (tests/fixtures/toon) with dry timings (TOON_DRY_WORD_S a word, the
spike's FAKE_WORD_S) and blob sprites (the spike's test blob(): an outlined ellipse of the keyed
sprites' width per unit of height), so no FFmpeg and no painted sprite. The spike's whole-build cases
that test a check (a subject behind text, a line through a caption) belong to p3g-checks. Locked.
"""

import copy
import json
import math
from functools import cache
from pathlib import Path

import numpy as np
import pytest

from pipeline import constants as c
from pipeline.schema import Script, ToonScene, WordTiming
from pipeline.visuals.toon import layout as L
from pipeline.visuals.toon import scene as S
from pipeline.visuals.toon import sprites
from pipeline.visuals.toon.types import ToonError

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "toon"
WORD_S = c.TOON_DRY_WORD_S
ASPECT = {"iceberg": 1.6, "hydrophone": 1.26, "ship": 2.5}  # the keyed sprites' (spike REAL_ASPECT)


def blob(cast_id: str) -> sprites.Sprite:
    h = 300
    w = round(h * ASPECT.get(cast_id, 1.0))
    yy, xx = np.mgrid[0:h, 0:w]
    inside = ((xx + 0.5 - w / 2) / (w / 2)) ** 2 + ((yy + 0.5 - h / 2) / (h / 2)) ** 2 <= 1
    return sprites.Sprite(inside.astype(np.float32), inside & ~sprites.erode(inside, 4), cast_id)


def script(name: str) -> Script:
    return Script.model_validate_json((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def spec_of(sc: Script, i: int) -> ToonScene:
    return ToonScene.model_validate(sc.scenes[i].visual.data)


def dry(sc: Script) -> tuple[list[WordTiming], list[tuple[float, float]]]:
    words = sc.narration_words()
    timings = [WordTiming(word=w, start=i * WORD_S, end=(i + 1) * WORD_S) for i, w in enumerate(words)]
    starts = [0.0] + [timings[lo].start for lo, _ in S.word_ranges(sc)[1:]]
    voice_s = len(words) * WORD_S + c.TOON_DRY_TAIL_S
    return timings, list(zip(starts, [*starts[1:], voice_s], strict=True))


def build_of(sc: Script) -> S.Build:
    timings, windows = dry(sc)
    return S.build(sc, timings, windows, {m.id: blob(m.id) for m in sc.cast})


@cache
def built(name: str) -> S.Build:
    return build_of(script(name))


def scene_no(name: str, n: int) -> S.Scene:
    return built(name).scenes[n - 1]


# Words and cues -----------------------------------------------------------------------------------

def test_word_ranges_put_the_hook_first_and_the_loop_last() -> None:
    sc = script("sample-65s")
    ranges = S.word_ranges(sc)
    assert len(ranges) == len(sc.scenes)
    assert ranges[0] == (0, len(sc.hook.split()) + len(sc.scenes[0].narration.split()))
    assert all(r[1] == n[0] for r, n in zip(ranges, ranges[1:], strict=False))
    assert ranges[-1][1] == len(sc.narration_words())


@pytest.mark.parametrize(("word", "want"), [("3,219", "3219"), ("Bloop.", "bloop"), ("NOAA's", "noaas")])
def test_norm_keeps_only_letters_and_digits(word: str, want: str) -> None:
    assert S.norm(word) == want


def test_cue_times_follow_the_spoken_order() -> None:
    sc = script("sample-65s")
    timings, _ = dry(sc)
    words = [S.norm(w) for w in sc.narration_words()]
    span = S.word_ranges(sc)[1]
    spec = spec_of(sc, 1)
    times = S.cue_times(spec, words, span, timings, "scene 2")
    idx, after = [], span[0]
    for b in spec.beats:
        after = words.index(S.norm(b.cue), after) + 1
        idx.append(after - 1)
    assert times.beats == [timings[i].start for i in idx]
    assert times.counter == timings[words.index("3219", span[0])].start
    assert times.locate is None
    assert times.dates == []  # "3,219" is not a year


def test_cue_times_refuse_a_cue_spoken_out_of_order() -> None:
    sc = script("sample-65s")
    timings, _ = dry(sc)
    words = [S.norm(w) for w in sc.narration_words()]
    spec = spec_of(sc, 1)
    spec = spec.model_copy(update={"beats": list(reversed(spec.beats))})
    with pytest.raises(ToonError, match="scene 2"):
        S.cue_times(spec, words, S.word_ranges(sc)[1], timings, "scene 2")


def test_spoken_years_are_dates_with_their_month() -> None:
    sc = script("sample-65s")
    timings, _ = dry(sc)
    words = [S.norm(w) for w in sc.narration_words()]
    first = S.cue_times(spec_of(sc, 0), words, S.word_ranges(sc)[0], timings, "s1")
    i = words.index("1997")
    assert first.dates == [("1997", "", timings[i].start)]
    assert first.locate is not None
    months = [WordTiming(word=w, start=k * WORD_S, end=(k + 1) * WORD_S)
              for k, w in enumerate("in late March of 1997, then".split())]
    got = S.cue_times(spec_of(sc, 3).model_copy(update={"beats": []}),
                      [S.norm(t.word) for t in months], (0, len(months)), months, "m")
    assert got.dates == [("1997", "march", months[4].start)]


# Text --------------------------------------------------------------------------------------------

def dialogue(tags: str, text: str) -> str:
    return f"Dialogue: 20,0:00:00.00,0:00:01.00,Card,,0,0,0,,{{{tags}}}{text}"


def test_text_rects_measure_pos_move_spacing_and_border() -> None:
    plain = S.text_rects(dialogue("\\an5\\pos(540,600)\\fs60", "ABC"))
    spaced = S.text_rects(dialogue("\\an5\\pos(540,600)\\fs60\\fsp8\\bord5", "ABC"))
    moved = S.text_rects(dialogue("\\an5\\move(100,200,300,400)\\fs60", "ABC"))
    (x0, y0, x1, y1), = plain
    assert (x0 + x1) / 2 == pytest.approx(540) and (y0 + y1) / 2 == pytest.approx(600)
    assert y1 - y0 == pytest.approx(60 * c.TOON_CAP_LINE)
    (sx0, sy0, sx1, sy1), = spaced
    assert sx1 - sx0 == pytest.approx(x1 - x0 + 3 * 8 + 10)
    assert sy1 - sy0 == pytest.approx(y1 - y0 + 10)
    assert [((r[0] + r[2]) / 2, (r[1] + r[3]) / 2) for r in moved] == [(100, 200), (300, 400)]
    assert S.text_of(dialogue("\\pos(1,2)", "A{\\i1}B")) == "AB"


def test_headline_is_capitals_over_its_bottom_line() -> None:
    evs = S.statement("Heard 3,219+ km apart", 0.0, 4.0)
    assert evs and " ".join(S.text_of(e) for e in evs).replace("\\N", " ").split() == \
        "HEARD 3,219+ KM APART".split()
    assert all(r[3] <= c.TOON_HEADLINE_BOTTOM for e in evs for r in S.text_rects(e))
    assert all(f"\\bord{c.TOON_HEAD_BORD}" in e for e in evs)
    assert S.statement("", 0.0, 4.0) == []


def test_headline_refuses_a_text_it_would_cut() -> None:
    with pytest.raises(ToonError):
        S.statement(" ".join(["Extraordinarily"] * 12), 0.0, 4.0)


def test_theory_tag_shows_the_word_at_its_place() -> None:
    e = S.theory_tag(1.0, 2.0)
    assert S.text_of(e) == "THEORY"
    (r,) = S.text_rects(e)
    assert ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2) == pytest.approx(c.TOON_THEORY_POS)
    assert f"\\fsp{c.TOON_THEORY_SPACING}" in e and f"\\fs{c.TOON_THEORY_SIZE}" in e


def test_counter_label_is_dropped_when_the_headline_shows_it() -> None:
    sc = script("sample-65s")
    assert S.counter_label(spec_of(sc, 1), S.statement(sc.scenes[1].on_screen_text, 0, 1)) == ""
    assert S.counter_label(spec_of(sc, 6), S.statement("Just ice", 0, 1)) == "STILL UNEXPLORED"


# Whole build -------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", ["sample-65s", "paint-demo"])
def test_acceptance(name: str) -> None:
    b = built(name)
    sc = script(name)
    _, windows = dry(sc)
    assert len(b.scenes) == len(sc.scenes)
    assert b.under.startswith("[Script Info]") and b.over.startswith("[Script Info]")
    for scene, (a, end) in zip(b.scenes, windows, strict=True):
        assert (scene.a, scene.b) == (a, end)
        frames = range(math.ceil(a * c.FPS - 1e-9), math.ceil(end * c.FPS - 1e-9))
        assert sorted(scene.cams) == list(frames)


def test_build_repeats_for_the_same_script() -> None:
    again = build_of(script("paint-demo"))
    assert (again.under, again.over) == (built("paint-demo").under, built("paint-demo").over)


@pytest.mark.parametrize("name", ["sample-65s", "paint-demo"])
def test_top_line_and_region_follow_the_text_above(name: str) -> None:
    for scene in built(name).scenes:
        if scene.grid:
            want = c.TOON_GRID_COUNTER_CLEAR_Y
        elif scene.counter:
            want = c.TOON_COUNTER_CLEAR_Y
        else:
            want = max(r[3] for r in scene.head_rects) + c.TOON_HEAD_GAP
        assert scene.top_line == pytest.approx(want)
        pad = c.TOON_FIT_PAD if scene.counter else 0
        assert scene.region == pytest.approx((want + pad, c.TOON_FIT_BOTTOM))


def test_grid_counter_line_is_two_px_over_the_spike() -> None:
    assert c.TOON_GRID_COUNTER_CLEAR_Y == 680  # spike 682: no glow, so the halo is OVERLAY_HALO_BLUR


def test_grid_is_centred_whole_and_under_the_counter() -> None:
    scene = scene_no("sample-65s", 7)
    data = spec_of(script("sample-65s"), 6)
    assert data.grid_rows and data.grid_cols and data.grid_fill is not None
    assert len(scene.cells) == data.grid_rows * data.grid_cols
    x0 = min(x for x, _, _ in scene.cells)
    x1 = max(x + s for x, _, s in scene.cells)
    assert x0 >= c.TOON_X_RANGE[0] - 1e-6 and x1 <= c.TOON_X_RANGE[1] + 1e-6
    assert (x0 + x1) / 2 == pytest.approx(c.TOON_FOCUS[0], abs=1)
    assert min(y for _, y, _ in scene.cells) >= scene.top_line - 1e-6
    assert max(y + s for _, y, s in scene.cells) <= c.TOON_SUBJECT_BOTTOM + 1e-6
    (m,) = scene.members
    assert len(m.insts) == len(scene.cells) and not m.accent
    assert sum(math.isfinite(t) for t in m.fill_at) == data.grid_fill
    assert all(scene.counter_t <= t < scene.b for t in m.fill_at if math.isfinite(t))


def test_grid_counter_label_sits_beside_the_number() -> None:
    scene = scene_no("sample-65s", 7)
    label = [e for e in scene.counter_events if S.text_of(e) == "STILL UNEXPLORED"]
    assert label
    (lr,) = S.text_rects(label[0])
    assert (lr[1] + lr[3]) / 2 == pytest.approx(c.TOON_COUNTER_POS[1])
    counts = [e for e in scene.counter_events if e not in label]
    numbers = [r for e in counts for r in S.text_rects(e)]
    # the pair is spaced on the final value; a wider value mid count-up may take some of the gap
    assert S.text_rects(counts[-1])[0][2] + c.TOON_ROW_GAP == pytest.approx(lr[0], abs=1)
    assert numbers and all(r[2] < lr[0] for r in numbers)
    assert c.SAFE_LEFT_PX <= min(r[0] for r in numbers) and lr[2] <= c.SAFE_RIGHT_PX
    assert max(r[3] for r in [*numbers, lr]) <= min(y for _, y, _ in scene.cells)


def test_counter_label_never_repeats_the_headline() -> None:
    scene = scene_no("sample-65s", 2)
    shown = {S.text_of(e) for e in scene.counter_events}
    assert "APART" not in shown


@pytest.mark.parametrize("name", ["sample-65s", "paint-demo"])
def test_cuts_hold_the_headline_band_and_the_counter_only_while_it_shows(name: str) -> None:
    for scene in built(name).scenes:
        before, after = scene.cuts_at(scene.a), scene.cuts_at(scene.b - 1 / c.FPS)
        low = max(r[3] for r in scene.head_rects)
        assert any(r[1] == -math.inf and r[3] >= low + c.TOON_LINE_CLEAR - 1e-6 for r in before)
        if scene.counter and scene.counter_t - 1 / c.FPS > scene.a:
            assert len(after) > len(before)
            assert scene.cuts_at(scene.counter_t - 2 / c.FPS) == before


def test_water_subjects_sit_in_and_on_the_water() -> None:
    seen = set()
    for scene in (s for s in built("sample-65s").scenes if s.water):
        for m in scene.members:
            for inst in m.insts:
                if m.place == "in_water":
                    assert inst.y - inst.height > c.TOON_WATER_Y, f"{m.id} pokes above the surface"
                if m.place == "on_water":
                    assert c.TOON_WATER_Y < inst.y < c.TOON_WATER_Y + 0.3 * inst.height, f"{m.id} floats"
                seen.add((m.id, m.place))
    assert {("whale", "in_water"), ("squid", "in_water"), ("ship", "on_water")} <= seen


def test_globe_window_sits_between_the_text_and_the_captions() -> None:
    for n in (1, 5):
        scene = scene_no("sample-65s", n)
        assert scene.locate is not None and scene.globe_view is not None
        cx, cy, r0 = scene.globe_view
        assert cx == c.TOON_FOCUS[0] and 0 < r0 <= c.GLOBE_R0
        assert cy - r0 >= max(r[3] for r in scene.head_rects) + c.TOON_LINE_CLEAR - 1e-6
        assert cy + r0 <= c.TOON_CAPTION_TOP - c.TOON_LINE_CLEAR
        g0, g1 = scene.locate[1]
        assert scene.a <= g0 < g1 <= scene.b and g1 - g0 <= c.GLOBE_S + 1e-9


def test_theory_tag_shows_only_while_a_ghost_does() -> None:
    for scene in built("sample-65s").scenes:
        theory = any(b.frame == "theory" for b in scene.spec.beats)
        assert (scene.tag_rect is not None) == theory
        for k in scene.cams:
            t = k / c.FPS
            assert scene.tag_on(t) == (theory and scene.ghost_on(t) and not scene.globe_on(t))
    over = built("sample-65s").over.splitlines()
    assert any(e.startswith("Dialogue") and S.text_of(e) == "THEORY" for e in over)


def test_cast_kinds_reach_the_members() -> None:
    scene = scene_no("sample-65s", 3)
    kinds = {m.id: m.kind for m in scene.members}
    assert kinds == {
        "submarine": "object", "whale": "character", "squid": "character", "creature": "character",
    }
    sc = script("paint-demo")
    blank = sc.model_copy(update={"cast": [m.model_copy(update={"kind": None}) for m in sc.cast]})
    assert all(m.kind == "object" for s in build_of(blank).scenes for m in s.members)


def test_tap_knocks_follow_the_counter_value() -> None:
    raw = json.loads((FIXTURES / "paint-demo.json").read_text(encoding="utf-8"))
    tapped = copy.deepcopy(raw)
    tapped["scenes"][4]["visual"]["data"]["beats"][0]["motion"] = "tap"  # "60 rocks at once", counter 60
    sc = Script.model_validate_json(json.dumps(tapped))  # strict: a date only parses from JSON
    scene = build_of(sc).scenes[4]
    (rock,) = scene.members
    t0, t1 = scene.beat_times[0], scene.beat_times[1]
    assert rock.taps == L.tap_knocks(t0, t1, 60)
    assert rock.taps and all(t0 <= t < t1 for t in rock.taps)

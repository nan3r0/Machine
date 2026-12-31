"""Locked tests for stations, cues and the camera path (p3i-layout; layout.layout's docstring).

Scenes are built from the board fixtures with toon.dry_timings and synthetic traced drawings, so no
painting is needed. These tests read the scene layout returns and never call checks: the clean scene of
test_checks.py covers the rules, this file covers where layout puts things and how the camera moves.
Only outcomes are pinned (in view, on the ground, within the step limits), never coordinates or zooms."""

import json
import math
from collections.abc import Callable
from functools import cache
from typing import Any

import numpy as np
import pytest

from pipeline import constants as c
from pipeline.schema import Script, WordTiming
from pipeline.visuals import toon
from pipeline.visuals.board import layout
from pipeline.visuals.board.camera import view_at
from pipeline.visuals.board.scenery import kit
from pipeline.visuals.board.types import Box, Scene, Thing, Traced, View, judged_at, screen, seen
from pipeline.visuals.toon.types import ToonError
from tests.visuals.board import plans

W, H = float(c.WIDTH), float(c.HEIGHT)


def _ring(n: int, r: float) -> np.ndarray:
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return np.column_stack([r * np.cos(a), r * np.sin(a) - r]).astype(np.float64)


def _traced(w: float, h: float, points: int) -> Traced:
    """An ellipse-like synthetic drawing w x h with about `points` points, bottom centre at the origin."""
    sil = _ring(points // 2, 1.0) * (w / 2, h / 2)
    return Traced(w, h, (sil,), (sil * 0.6 + (0.0, -0.2 * h),), 1.0)


def _gear() -> Traced:
    """A square with a dense ring and 40 small ones inside, a cell of about 1,000 points: 35 copies hold
    about 35,000, over BOARD_POINTS_MAX, so layout must thin the rings (trace.thin, which keeps the
    square's corners) and drop the small rings that thin to under 3 points, as the real gear's teeth."""
    square = np.array([(-150, 0), (150, 0), (150, -300), (-150, -300)], np.float64)
    teeth = tuple(_ring(5, 6.0) + (x, -280.0) for x in np.linspace(-130, 130, 40))
    return Traced(300.0, 300.0, (square,), (_ring(800, 120.0) + (0.0, -20.0), *teeth), 1.0)


def _area(ring: np.ndarray) -> float:
    x, y = ring.T
    return abs(float((x * np.roll(y, -1) - y * np.roll(x, -1)).sum())) / 2


DRAWINGS = {"bronze-gear": _gear(), "rock-lump": _traced(420.0, 260.0, 60),
            "shipwreck": _traced(600.0, 300.0, 80), "coin": _traced(200.0, 200.0, 40)}


def _tiny(change: Callable[[dict[str, Any]], None]) -> Script:
    data = json.loads(plans.TINY.read_text(encoding="utf-8"))
    change(data)
    return Script.model_validate_json(json.dumps(data))


def _sky(d: dict[str, Any]) -> None:
    d["board"]["beats"][0]["scenery"] = "sky"


def _lone_place(d: dict[str, Any]) -> None:
    d["board"]["beats"][1]["things"] = [{"kind": "place", "place": "Greece"}]


def _fifty(d: dict[str, Any]) -> None:
    d["scenes"][0]["narration"] = "Fifty old coins lay off Greece."
    d["cast"] = [{"id": "coin", "prompt": "a gold coin", "kind": "object"}]
    d["board"]["beats"][1]["things"][0] = {"kind": "count", "number": "Fifty", "subject": "coin"}
    d["board"]["tints"] = {"coin": "bronze"}


SCRIPTS: dict[str, Callable[[], Script]] = {
    "antikythera": plans.antikythera, "tiny": plans.tiny, "sky": lambda: _tiny(_sky),
    "lone_place": lambda: _tiny(_lone_place), "fifty": lambda: _tiny(_fifty)}


def _build(script: Script, timings: list[WordTiming] | None = None) -> Scene:
    dry, duration = toon.dry_timings(script)
    return layout.layout(script, dry if timings is None else timings, DRAWINGS, duration)


@cache
def scene(name: str) -> Scene:
    return _build(SCRIPTS[name]())


@cache
def frames(name: str) -> tuple[tuple[float, View], ...]:
    s = scene(name)
    times = [k / c.FPS for k in range(int(s.duration * c.FPS) + 1)] + [s.duration]
    return tuple((t, view_at(s.keys, t)) for t in times)


def _inside(box: Box, outer: Box, tol: float = 1e-6) -> bool:
    return (outer[0] - tol <= box[0] and box[2] <= outer[2] + tol and outer[1] - tol <= box[1]
            and box[3] <= outer[3] + tol)


def _done_frame(thing: Thing) -> float:
    """The first frame more than 1 ms after the thing's reveal is over (checks.RULES)."""
    end = thing.cue + thing.draw(thing.cue + c.BOARD_REVEAL_S).done
    return (math.floor((end + 0.001) * c.FPS) + 1) / c.FPS


def _target(thing: Thing, t: float) -> Box:
    d = thing.draw(t)
    return d.focus if d.focus is not None else d.box


def _own(s: Scene, beat: int, kind: str) -> list[Thing]:
    return [t for t in s.things if t.beat == beat and t.kind == kind]


def _sets(s: Scene) -> list[Thing]:
    return [t for t in s.things if t.kind == "scenery"]


def _set_of(s: Scene, station: Box) -> tuple[Thing, kit.Plan, int]:
    """The scenery thing whose box holds `station`, its kit plan and the station's column in it."""
    for st in _sets(s):
        if _inside(station, st.station):
            n = round((st.station[2] - st.station[0]) / W)
            return st, kit.plan(st.station, n), round((station[0] - st.station[0]) / W)
    raise AssertionError(f"no set holds station {station}")


def _relative(s: Scene) -> list[tuple[float, float]]:
    x0, y0 = s.stations[0][:2]
    return [(round((b[0] - x0) / W), round((b[1] - y0) / H)) for b in s.stations]


# beats and stations

def test_beats_run_from_word_to_word_and_the_loop_ends_the_video() -> None:
    s = scene("tiny")
    step = c.TOON_DRY_WORD_S
    want = ((0.0, 6 * step), (6 * step, 12 * step), (12 * step, 14 * step + c.TOON_DRY_TAIL_S))
    assert len(s.beats) == 3
    for got, exp in zip(s.beats, want, strict=True):
        assert got == pytest.approx(exp)
    assert s.duration == pytest.approx(want[-1][1])


def test_stations_are_whole_frames_in_two_rows_ending_under_station_0() -> None:
    assert _relative(scene("tiny")) == [(0, 0), (0, 1)]
    want = [(i, 0) for i in range(8)] + [(14 - i, 1) for i in range(8, 15)]
    s = scene("antikythera")
    assert _relative(s) == want
    for b in s.stations:
        assert (b[2] - b[0], b[3] - b[1]) == pytest.approx((W, H))


def test_an_odd_count_covers_the_empty_corner_with_the_first_lower_set() -> None:
    s = scene("antikythera")
    corner = s.stations[7][0], s.stations[7][1] + H, s.stations[7][2], s.stations[7][3] + H
    owner, _, _ = _set_of(s, corner)
    assert _inside(s.stations[8], owner.station)


def test_sets_are_shared_by_neighbours_up_to_three_stations_in_one_row() -> None:
    s = scene("antikythera")
    script = plans.antikythera()
    assert script.board is not None
    for st in _sets(s):
        x0, y0, x1, y1 = st.station
        assert y1 - y0 == pytest.approx(H)
        assert 1 <= round((x1 - x0) / W) <= c.BOARD_SET_STATIONS_MAX
    for i, station in enumerate(s.stations):
        holders = [st for st in _sets(s) if _inside(station, st.station)]
        assert len(holders) == 1, i
    # beats 0 and 1 are both seabed, next to each other in the top row
    assert _set_of(s, s.stations[0])[0] is _set_of(s, s.stations[1])[0]
    # beats 7 and 8 are both room but on different rows
    assert _set_of(s, s.stations[7])[0] is not _set_of(s, s.stations[8])[0]


def test_every_set_is_cued_at_zero_with_its_first_beat_as_length() -> None:
    s = scene("antikythera")
    for st in _sets(s):
        assert st.cue == 0.0
        assert st.length == pytest.approx(s.beats[st.beat][1])


# things

def test_spoken_things_are_cued_on_their_word() -> None:
    step = c.TOON_DRY_WORD_S
    s = scene("tiny")
    assert [t.cue for t in _own(s, 0, "date")] == [pytest.approx(1 * step)]
    assert [t.cue for t in _own(s, 1, "count")] == [pytest.approx(6 * step)]
    assert [t.cue for t in _own(s, 1, "place")] == [pytest.approx(11 * step)]
    # antikythera's place is cued on its `said`, "Greek island of Antikythera" (word 16)
    assert [t.cue for t in _own(scene("antikythera"), 2, "place")] == [pytest.approx(16 * step)]


def test_unspoken_things_start_inside_their_beat() -> None:
    s = scene("antikythera")
    for t in s.things:
        if t.kind in ("object", "figure"):
            start, end = s.beats[t.beat]
            assert start <= t.cue < end
            assert t.length == pytest.approx(end - t.cue)


def test_things_lie_in_their_station_free_box() -> None:
    for name in ("antikythera", "tiny"):
        s = scene(name)
        for t in s.things:
            if t.kind in ("scenery", "figure"):
                continue
            _, plan, col = _set_of(s, t.station)
            assert _inside(t.draw(s.duration).box, plan.free[col]), (name, t.beat, t.kind)


def _feet(t: Thing, at: float) -> tuple[float, float, float]:
    assert t.pose is not None
    back, front = t.pose(at)["back_foot"], t.pose(at)["front_foot"]
    return back[0], front[0], max(back[1], front[1])


def test_a_figure_stands_on_its_set_ground_inside_the_free_box() -> None:
    s = scene("tiny")
    (fig,) = _own(s, 0, "figure")
    _, plan, col = _set_of(s, fig.station)
    back, front, y = _feet(fig, _done_frame(fig))
    assert y == pytest.approx(plan.ground, abs=1.0)
    free = plan.free[col]
    assert free[0] <= (back + front) / 2 <= free[2]


def test_a_figure_in_the_sky_stands_on_the_free_box_bottom() -> None:
    s = scene("sky")
    (fig,) = _own(s, 0, "figure")
    _, plan, col = _set_of(s, fig.station)
    assert _feet(fig, _done_frame(fig))[2] == pytest.approx(plan.free[col][3], abs=1.0)


def test_a_date_range_is_one_calendar_start_first() -> None:
    (date,) = _own(scene("antikythera"), 5, "date")
    texts = [lt.text for lt in date.draw(scene("antikythera").duration).letterings]
    assert len(texts) == 2
    assert "205" in texts[0] and "87" in texts[1]


def test_counted_copies_are_all_drawn_within_the_point_budget() -> None:
    s = scene("antikythera")
    for beat, want in ((0, 35), (9, 30)):
        (count,) = _own(s, beat, "count")
        assert (count.count, count.cell > 0) == (want, True)
        marks = count.draw(_done_frame(count)).marks
        assert len(marks) == want * count.cell
        assert sum(len(p) for m in marks for p in m.paths) <= c.BOARD_POINTS_MAX
        # the first copy's first mark is its silhouette fill, still a square (simplify makes a diamond)
        (ring,) = marks[0].paths
        x0, y0, x1, y1 = ring[:, 0].min(), ring[:, 1].min(), ring[:, 0].max(), ring[:, 1].max()
        assert _area(ring) == pytest.approx((x1 - x0) * (y1 - y0), rel=1e-6)


def test_a_count_with_no_subject_is_lettered() -> None:
    (count,) = _own(scene("tiny"), 1, "count")
    assert (count.count, count.cell) == (12, 0)
    assert [lt.text for lt in count.draw(_done_frame(count)).letterings] == ["12"]


def test_a_count_over_the_copies_limit_is_lettered() -> None:
    (count,) = _own(scene("fifty"), 1, "count")
    assert (count.count, count.cell) == (50, 0)
    assert [lt.text for lt in count.draw(_done_frame(count)).letterings] == ["50"]


def _place_px(name: str, place: Thing) -> float:
    """The largest on-screen size of the place's focus while in view, from its done frame up to the first
    frame at or after the next later cue of another thing (checks.RULES place)."""
    s = scene(name)
    later = [t.cue for t in s.things if t.kind != "scenery" and t is not place and t.cue > place.cue]
    stop = math.ceil(min(later) * c.FPS - 1e-9) / c.FPS if later else math.inf
    best = 0.0
    for at, v in frames(name):
        if _done_frame(place) <= at < stop:
            focus = place.draw(at).focus
            assert focus is not None
            if _inside(focus, seen(v)):
                best = max(best, max(focus[2] - focus[0], focus[3] - focus[1]) * v.zoom)
    return best


def test_every_place_is_zoomed_to_size_before_the_next_cue() -> None:
    """Greece at 40 px with the whole globe in view read as a black smudge in the first render; every
    place's globe now zooms its own map in on the place in the last part of its reveal (globe.globe),
    so a large enough globe kept in view until the next cue meets the size at camera zoom 1."""
    for name in ("antikythera", "tiny", "lone_place"):
        places = [t for t in scene(name).things if t.kind == "place"]
        assert places, name
        for p in places:
            assert _place_px(name, p) >= c.BOARD_PLACE_MIN_PX, (name, p.beat)


def test_a_place_is_grown_in_its_critic_frame() -> None:
    """p3i-look-land: antikythera's critic frame of beat 2 came at Greece's done, before the map's zoom,
    and showed Greece 19 px across. The zoom now ends by done (globe.globe), so at types.judged_at of the
    place's beat its focus is in view and at least BOARD_PLACE_MIN_PX across on screen."""
    for name in ("antikythera", "tiny", "lone_place"):
        s = scene(name)
        for p in (t for t in s.things if t.kind == "place"):
            at = judged_at(s, p.beat)
            v, focus = view_at(s.keys, at), p.draw(at).focus
            assert focus is not None and _inside(focus, seen(v)), (name, p.beat)
            px = max(focus[2] - focus[0], focus[3] - focus[1]) * v.zoom
            assert px >= c.BOARD_PLACE_MIN_PX, (name, p.beat, px)


def test_no_object_stands_above_a_date_count_or_place() -> None:
    """p3i-look-land: antikythera's beat 3 stacked the shipwreck, drawn standing on its slot's bottom,
    17 px over the 60 BC calendar, so it stood on it. At every critic frame no object's box centre is
    higher than that of a date, count or place of its beat whose box it overlaps in x (checks.RULES
    stack)."""
    for name in ("antikythera", "tiny", "lone_place", "fifty"):
        s = scene(name)
        for beat in range(len(s.stations)):
            at = judged_at(s, beat)
            own = [(t.kind, t.draw(at).box) for t in s.things if t.beat == beat]
            objects = [a for kind, a in own if kind == "object"]
            under = [b for kind, b in own if kind in ("date", "count", "place")]
            for a in objects:
                for b in under:
                    if a[0] < b[2] and b[0] < a[2]:
                        assert a[1] + a[3] > b[1] + b[3], (name, beat, b)


# revisits and shows

def test_shows_lists_each_beats_own_things() -> None:
    for name in ("antikythera", "tiny"):
        s = scene(name)
        script = SCRIPTS[name]()
        assert script.board is not None
        assert len(s.shows) == len(script.board.beats) == len(s.stations)
        for i, plan_beat in enumerate(script.board.beats):
            own = [k for k, t in enumerate(s.things) if t.beat == i and t.kind != "scenery"]
            if own:
                assert list(s.shows[i]) == own, (name, i)
            assert len(s.shows[i]) == len(plan_beat.things), (name, i)


def test_a_repeated_object_is_revisited_not_drawn_again() -> None:
    """antikythera's rock lump of beat 1 comes back in beats 4 and 7; both trips fit the step limits
    (beat 4 is two stations on in the same row after beat 3 ends at about 12.35 s; beat 7 has about 2.8 s
    of beat 6 to travel five stations)."""
    s = scene("antikythera")
    for beat in (4, 7):
        assert s.shows[beat] == s.shows[1]
        assert not [t for t in s.things if t.beat == beat]


def test_a_figure_is_never_revisited() -> None:
    """Beat 12's figure equals beat 6's and beat 13's beat 8's; beat 8 adds a figure to beat 1's rock lump,
    so it is drawn whole."""
    s = scene("antikythera")
    for beat in (12, 13):
        assert len(_own(s, beat, "figure")) == 1
    assert len(_own(s, 8, "object")) == 1 and len(_own(s, 8, "figure")) == 1


# camera

def test_the_camera_never_jumps() -> None:
    for name in ("antikythera", "tiny"):
        views = [v for _, v in frames(name)]
        for a, b in zip(views, views[1:], strict=False):
            width = seen(a)[2] - seen(a)[0]
            assert math.hypot(b.x - a.x, b.y - a.y) <= c.BOARD_STEP_MAX * width + 1e-6, name
            assert max(a.zoom / b.zoom, b.zoom / a.zoom) <= c.BOARD_ZOOM_STEP_MAX + 1e-9, name
            assert b.zoom >= 1.0 - 1e-9


def _on_a_set(s: Scene, x: float, y: float) -> bool:
    return any(_inside((x, y, x, y), st.station) for st in _sets(s))


def test_the_frame_never_shows_bare_paper() -> None:
    for name in ("antikythera", "tiny"):
        s = scene(name)
        for t, v in frames(name):
            x0, y0, x1, y1 = screen(v)
            for x in (x0, (x0 + x1) / 2, x1):
                for y in (y0, (y0 + y1) / 2, y1):
                    assert _on_a_set(s, x, y), (name, t)


def test_the_loop_ends_on_the_first_view() -> None:
    for name in ("antikythera", "tiny"):
        s = scene(name)
        assert view_at(s.keys, s.duration) == view_at(s.keys, 0.0)


def test_no_two_keys_in_a_row_are_the_same_view() -> None:
    for name in ("antikythera", "tiny"):
        keys = scene(name).keys
        assert all(a.view != b.view for a, b in zip(keys, keys[1:], strict=False))


def test_every_thing_is_in_view_when_drawn() -> None:
    """From the first frame after its cue to its done frame, so no drawing starts off screen."""
    for name in ("antikythera", "tiny"):
        s = scene(name)
        for t in s.things:
            if t.kind != "scenery":
                first = (math.floor(t.cue * c.FPS) + 1) / c.FPS
                for at in (first, _done_frame(t)):
                    assert _inside(_target(t, at), seen(view_at(s.keys, at))), (name, t.beat, t.kind, at)


def test_every_beat_shows_what_it_names_in_the_critic_frame() -> None:
    for name in ("antikythera", "tiny"):
        s = scene(name)
        for i, shown in enumerate(s.shows):
            at = judged_at(s, i)
            start, end = s.beats[i]
            assert start <= at < end
            box = seen(view_at(s.keys, at))
            for k in shown:
                assert _inside(_target(s.things[k], at), box), (name, i, s.things[k].kind)


@pytest.mark.parametrize("step", [0.1, 0.15, 0.2, 0.25, 0.3, 0.4])
def test_a_spoken_thing_is_in_view_from_its_first_frame_when_the_camera_is_late(step: float) -> None:
    """p3i-layout round 1: a glide longer than the gap let a spoken thing be cued before the camera came."""
    script = plans.tiny()
    words = script.narration_words()
    timings = [WordTiming(word=w, start=i * step, end=(i + 1) * step) for i, w in enumerate(words)]
    s = layout.layout(script, timings, DRAWINGS, len(words) * step + 1.0)
    for t in s.things:
        if t.kind != "scenery":
            first = (math.floor(t.cue * c.FPS) + 1) / c.FPS
            for at in (first, _done_frame(t)):
                assert _inside(_target(t, at), seen(view_at(s.keys, at))), (step, t.beat, t.kind, at)


def _meets(a: Box, b: Box) -> bool:
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def _longest_empty_run(name: str) -> float:
    """The longest time in which no started thing but scenery meets seen(view) (checks.RULES empty)."""
    s = scene(name)
    drawn = [t for t in s.things if t.kind != "scenery"]
    best = run = 0.0
    for (t0, v), (t1, _) in zip(frames(name), frames(name)[1:], strict=False):
        empty = not any(t0 >= t.cue and _meets(t.draw(t0).box, seen(v)) for t in drawn)
        run = run + (t1 - t0) if empty else 0.0
        best = max(best, run)
    return best


def test_the_camera_never_waits_long_on_an_empty_set() -> None:
    """The first render rested on bare sets at 20, 40 and 50 s, waiting for a thing cued on a late word."""
    for name in ("antikythera", "tiny"):
        assert _longest_empty_run(name) <= c.BOARD_EMPTY_MAX_S + 1e-6, name


def test_a_resting_view_shows_one_set() -> None:
    """At every critic frame the screen lies inside one set, so no neighbour, row below or set edge shows."""
    for name in ("antikythera", "tiny"):
        s = scene(name)
        for i in range(len(s.beats)):
            box = screen(view_at(s.keys, judged_at(s, i)))
            assert any(_inside(box, st.station) for st in _sets(s)), (name, i)


def _name_runs(s: Scene, name: str) -> list[float]:
    """The longest time each set carrying the name is whole on screen, readable."""
    held = []
    for st in _sets(s):
        lets = [lt for lt in st.draw(s.duration).letterings if lt.text in c.CHANNEL_PRINT]
        if not lets:
            continue
        best = run = 0.0
        for (t0, v), (t1, _) in zip(frames(name), frames(name)[1:], strict=False):
            ok = all(_inside(lt.box, seen(v)) and lt.size * v.zoom >= c.BOARD_NAME_MIN_PX for lt in lets)
            run = run + (t1 - t0) if ok else 0.0
            best = max(best, run)
        held.append(best)
    return held


def test_the_name_is_printed_and_held_on_antikythera() -> None:
    held = _name_runs(scene("antikythera"), "antikythera")
    assert 1 <= len(held) <= c.BOARD_NAME_MAX_SURFACES
    assert all(h >= c.BOARD_NAME_HOLD_S - 1e-6 for h in held)


# refusals

def test_a_script_with_no_board_is_refused() -> None:
    script = plans.tiny().model_copy(update={"board": None})
    with pytest.raises(ToonError):
        _build(script)


def test_a_missing_drawing_is_refused() -> None:
    script = plans.antikythera()
    dry, duration = toon.dry_timings(script)
    with pytest.raises(ToonError):
        layout.layout(script, dry, {k: v for k, v in DRAWINGS.items() if k != "shipwreck"}, duration)


def test_timings_of_other_words_are_refused() -> None:
    script = plans.tiny()
    dry, _ = toon.dry_timings(script)
    with pytest.raises(ToonError):
        _build(script, dry[:-1])


def test_acceptance() -> None:
    """antikythera's plan becomes a scene whose camera keeps the limits, ends where it began, revisits
    the rock lump and draws all 35 gears."""
    test_stations_are_whole_frames_in_two_rows_ending_under_station_0()
    test_the_camera_never_jumps()
    test_the_loop_ends_on_the_first_view()
    test_a_repeated_object_is_revisited_not_drawn_again()
    test_counted_copies_are_all_drawn_within_the_point_budget()
    test_every_beat_shows_what_it_names_in_the_critic_frame()

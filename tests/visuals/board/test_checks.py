"""Locked tests for the owner's rules as checks on the built scene (p3i-checks; checks.RULES).

The clean scene is built by hand from the real library functions (two sets, a calendar, copies of a
traced object, a figure, a globe, a lettered number, objects), never through layout, so a rule that
wrongly fires on real drawings fails here and not at render time. Each broken scene changes one thing
of the clean one and names the rules it must break."""

import dataclasses
import re
from collections.abc import Callable

import numpy as np

from pipeline import constants as c
from pipeline.visuals.board import checks, figure, globe, ink, props, scenery
from pipeline.visuals.board.types import (
    Box,
    Drawn,
    Key,
    Lettering,
    Mark,
    Scene,
    Thing,
    Traced,
    View,
    done_at,
    reveal,
    seen,
)

W, H = float(c.WIDTH), float(c.HEIGHT)
S0: Box = (0.0, 0.0, W, H)
S1: Box = (W, 0.0, 2 * W, H)
V0 = View(c.BOARD_FOCUS[0], c.BOARD_FOCUS[1], 1.0)
V0_DRIFT = View(V0.x, V0.y, 1.03)  # drifts by zooming in, so the resting frame stays inside the set
V1 = View(W + c.BOARD_FOCUS[0], c.BOARD_FOCUS[1], 1.0)
V1_DRIFT = View(V1.x, V1.y, 1.03)
ARRIVE = 7.1  # the camera reaches station 1
BEATS = ((0.0, 6.0), (6.0, 12.0), (12.0, 14.0))
DURATION = 14.0
NAME_ZOOM = 1.5
TINT = c.BOARD_PALETTE["bronze"]

GEAR = Traced(100.0, 100.0,
              (np.array([(-50, 0), (50, 0), (50, -100), (-50, -100)], np.float64),),
              (np.array([(-30, -20), (30, -20), (30, -80), (-30, -80)], np.float64),), 1.0)
GEAR_BOX: Box = (-50.0, -100.0, 50.0, 0.0)
CELL = tuple(ink.draw_object(GEAR, 1.0, TINT))

# Indices into Scene.things of the clean scene.
SEABED, LAND, DATE, COPIES, FIGURE, SHELL, PLACE, NUMBER, OBJECT = range(9)


def _bounds(marks: tuple[Mark, ...]) -> Box:
    pts = np.concatenate([p for m in marks for p in m.paths])
    return float(pts[:, 0].min()), float(pts[:, 1].min()), float(pts[:, 0].max()), float(pts[:, 1].max())


def _set(name: scenery.SetName, box: Box, print_name: bool = False) -> Callable[[float], Drawn]:
    def draw(t: float) -> Drawn:
        s = scenery.scenery(name, box, 1, t, BEATS[0][1], print_name=print_name)
        return Drawn(tuple(m for depth in s.depths for m in depth), s.box, s.done, s.letterings)
    return draw


def _object(x: float, y: float, cue: float, length: float, gone: tuple[float, float] = (0.0, 0.0)
            ) -> Callable[[float], Drawn]:
    """GEAR drawn at 1.2x with its bottom centre on (x, y); no marks inside the `gone` window."""
    box = _bounds(tuple(ink.place(CELL, x, y, 1.2)))

    def draw(t: float) -> Drawn:
        if gone[0] <= t < gone[1]:
            return Drawn((), box, done_at(length))
        share = min(max(reveal(t - cue, length) / c.BOARD_REVEAL_S, 0.0), 1.0)
        marks = ink.draw_object(GEAR, share, TINT) if t > cue else []
        return Drawn(tuple(ink.place(marks, x, y, 1.2)), box, done_at(length))
    return draw


PLACE_CUE = 7.2  # just after ARRIVE, so station 1 is never empty for long


def _real_greece(t: float) -> Drawn:
    return globe.globe("Greece", 1500, 700, 300, t - PLACE_CUE, BEATS[1][1] - PLACE_CUE)


def _greece(t: float) -> Drawn:
    """Greece held as it is just after its map's zoom starts (the last BOARD_PLACE_ZOOM_S of the reveal,
    p3i-look-land), turned and coloured but not grown, so the place rule here is met only by the camera
    (test_a_globe_that_zooms_in_on_its_place_needs_no_camera_zoom)."""
    zoom_start = done_at(BEATS[1][1] - PLACE_CUE) * (1 - c.BOARD_PLACE_ZOOM_S / c.BOARD_REVEAL_S)
    return _real_greece(min(t, PLACE_CUE + zoom_start + 1e-3))


def _name_view() -> View:
    """A view that shows the seabed's printed name whole, at NAME_ZOOM, with the frame on the sets."""
    lets = _set("seabed", S0, print_name=True)(5.0).letterings
    x = (min(lt.box[0] for lt in lets) + max(lt.box[2] for lt in lets)) / 2
    return View(x, H - (H - c.BOARD_FOCUS[1]) / NAME_ZOOM, NAME_ZOOM)


def _place_view() -> View:
    """A view that frames Greece's focus at 1.1 x BOARD_PLACE_MIN_PX on screen, centred on it."""
    x0, y0, x1, y1 = _greece(PLACE_CUE + 2.0).focus  # type: ignore[misc]
    return View((x0 + x1) / 2, (y0 + y1) / 2, 1.1 * c.BOARD_PLACE_MIN_PX / max(x1 - x0, y1 - y0))


def _keys(hold: float, glide: float, zoom: bool = True) -> tuple[Key, ...]:
    """Beat 0 at station 0, a `glide` s glide to the printed name held `hold` s, on to station 1 by
    ARRIVE for beat 1, in on Greece after its reveal and out before the number's cue (unless not
    `zoom`), the loop back to the first view."""
    name, t = _name_view(), ARRIVE - 2 * glide - hold
    greece = (Key(8.4, V1), Key(9.5, _place_view()), Key(10.6, V1_DRIFT)) if zoom else (Key(10.6, V1_DRIFT),)
    return (Key(0.0, V0), Key(t, V0_DRIFT), Key(t + glide, name), Key(t + glide + hold, name),
            Key(ARRIVE, V1), *greece, Key(12.2, V1_DRIFT), Key(13.5, V0), Key(DURATION, V0))


def _thing(beat: int, kind: str, cue: float, draw: Callable[[float], Drawn], station: Box,
           **more: object) -> Thing:
    return Thing(beat, kind, cue, BEATS[beat][1] - cue, draw, station, **more)  # type: ignore[arg-type]


def clean(hold: float = 1.1, glide: float = 0.8, zoom: bool = True) -> Scene:
    actor = figure.Actor("detective", "point", 560.0, 1250.0, 380.0)
    things = (
        _thing(0, "scenery", 0.0, _set("seabed", S0, print_name=True), S0),
        Thing(1, "scenery", 0.0, BEATS[1][1], _set("land", S1), S1),
        _thing(0, "date", 0.5, lambda t: props.calendar(["205 BC"], 300, 600, 300, t - 0.5, 5.5), S0,
               said="205 BC"),
        _thing(0, "count", 1.5, lambda t: props.copies(CELL, GEAR_BOX, 6, (550, 400, 900, 700), t - 1.5, 4.5),
               S0, count=6, cell=len(CELL), said="six"),
        _thing(0, "figure", 2.5, lambda t: figure.figure(actor, t - 2.5, 3.5), S0,
               pose=lambda t: figure.joints(actor, t - 2.5, 3.5).joints, height=actor.height),
        _thing(0, "object", 2.0, _object(200, 1150, 2.0, 4.0, gone=(8.5, 11.5)), S0),
        _thing(1, "place", PLACE_CUE, _greece, S1, said="Greece"),
        _thing(1, "count", 9.6, lambda t: props.numeral("1,200", 1750, 1100, 90, t - 9.6, 2.4), S1,
               count=1200, said="1,200"),
        _thing(1, "object", 9.9, _object(1450, 1250, 9.9, 2.1), S1),
    )
    return Scene(things, _keys(hold, glide, zoom), BEATS, (S0, S1), DURATION, ((DATE, COPIES, FIGURE, SHELL),
                                                                 (PLACE, NUMBER, OBJECT)))


def swap(scene: Scene, i: int, **changes: object) -> Scene:
    things = list(scene.things)
    things[i] = dataclasses.replace(things[i], **changes)  # type: ignore[arg-type]
    return dataclasses.replace(scene, things=tuple(things))


def redraw(scene: Scene, i: int, change: Callable[[float, Drawn], Drawn]) -> Scene:
    """`scene` with thing i's drawing passed through `change(t, drawn)`."""
    old = scene.things[i].draw
    return swap(scene, i, draw=lambda t: change(t, old(t)))


def rules(scene: Scene) -> set[str]:
    found = checks.problems(scene)
    for p in found:
        assert re.match(r"^(beat \d+|video): [a-z]+: \S", p), p
    return {p.split(": ")[1] for p in found}


def test_a_clean_scene_of_real_drawings_has_no_problems() -> None:
    assert checks.problems(clean()) == []


def test_every_rule_is_named() -> None:
    assert set(checks.RULES) == {"camera", "paper", "stays", "stray", "date", "count", "figure", "name",
                                 "reveal", "empty", "set", "place", "stack"}


# camera

def _jump(scene: Scene, view: View) -> Scene:
    keys = sorted([*scene.keys, Key(2.0, V0), Key(2.0 + 1 / c.FPS, view), Key(2.0 + 2 / c.FPS, V0)],
                  key=lambda k: k.t)
    return dataclasses.replace(scene, keys=tuple(keys))


def test_a_camera_that_jumps_is_a_cut() -> None:
    assert rules(_jump(clean(), View(V0.x + 200, V0.y, 1.0))) == {"camera"}


def test_a_zoom_that_jumps_is_a_cut() -> None:
    assert rules(_jump(clean(), View(V0.x, V0.y, 1.2))) == {"camera"}


def test_the_last_view_must_be_the_first() -> None:
    scene = clean()
    keys = (*scene.keys[:-1], Key(DURATION, V0_DRIFT))
    assert rules(dataclasses.replace(scene, keys=keys)) == {"camera"}


def test_the_loop_is_judged_at_the_duration_not_the_last_frame() -> None:
    """A voice rarely ends on a frame: the view at scene.duration is the first, the last frame's not."""
    scene, end = clean(), DURATION + 0.01
    keys = (*scene.keys[:-2], Key(end, V0))  # still gliding at the last whole frame
    longer = dataclasses.replace(scene, keys=keys, beats=(*BEATS[:-1], (BEATS[-1][0], end)), duration=end)
    assert "camera" not in rules(longer)


# paper

def test_the_frame_never_shows_bare_paper() -> None:
    """The resting view of beat 1 now shows the paper under the short set too, which breaks set."""
    short: Box = (W, 0.0, 2 * W, H - 120)
    assert rules(swap(clean(), LAND, draw=_set("land", short), station=short)) == {"paper", "set"}


# stays

def test_a_finished_drawing_does_not_shrink_in_view() -> None:
    def drop(t: float, d: Drawn) -> Drawn:
        return dataclasses.replace(d, marks=d.marks[:-1]) if t >= 3.0 else d
    assert rules(redraw(clean(), DATE, drop)) == {"stays"}


def test_a_drawing_may_go_while_the_camera_looks_away() -> None:
    """The clean scene's shell vanishes from 8.5 s to 11.5 s, while the camera is at station 1."""
    assert clean().things[SHELL].draw(10.0).marks == ()
    assert "stays" not in rules(clean())


# stray

def test_a_mark_outside_its_station_is_stray() -> None:
    line = Mark("line", (np.array([(W + 100, 900.0), (W + 200, 900.0)]),), c.BOARD_INK, 3.0)

    def add(t: float, d: Drawn) -> Drawn:
        return dataclasses.replace(d, marks=(*d.marks, line))
    assert rules(redraw(clean(), SEABED, add)) == {"stray"}


# date

def test_a_year_that_leaves_its_page_is_caught() -> None:
    def slide(t: float, d: Drawn) -> Drawn:
        lt = d.letterings[0]
        x0, y0, x1, y1 = lt.box
        return dataclasses.replace(d, letterings=(dataclasses.replace(lt, box=(x0, y0 + 400, x1, y1 + 400)),))
    assert rules(redraw(clean(), DATE, slide)) == {"date"}


# count

def test_a_stated_number_that_is_not_the_number_drawn() -> None:
    assert rules(swap(clean(), COPIES, count=7)) == {"count"}


def test_a_count_cut_off_at_the_frame_edge_is_caught() -> None:
    """The owner's antikythera preview (2026-12-27) cut a column of its 35 gears off at the right edge.
    These copies stay inside their station but run past the picture area's right edge at their cue."""
    def wide(t: float) -> Drawn:
        return props.copies(CELL, GEAR_BOX, 6, (550, 400, 1070, 700), t - 1.5, 4.5)
    found = checks.problems(swap(clean(), COPIES, draw=wide))
    assert any(p.startswith("beat 0: count: ") for p in found)
    assert {p.split(": ")[1] for p in found} == {"count", "reveal"}


def test_a_lettered_number_must_be_the_stated_one() -> None:
    assert rules(swap(clean(), NUMBER, count=1300)) == {"count"}


# figure

def test_a_figure_that_stands_still_is_caught() -> None:
    actor = figure.Actor("detective", "point", 560.0, 1250.0, 380.0)
    frozen = figure.joints(actor, 1.0, 3.5).joints
    assert rules(swap(clean(), FIGURE, pose=lambda t: frozen)) == {"figure"}


# name

def _letterings(change: Callable[[tuple[Lettering, ...]], tuple[Lettering, ...]]) -> Scene:
    def relabel(t: float, d: Drawn) -> Drawn:
        return dataclasses.replace(d, letterings=change(d.letterings))
    return redraw(clean(), SEABED, relabel)


def test_the_name_is_never_on_a_traced_object() -> None:
    def label(t: float, d: Drawn) -> Drawn:
        x0, y0, x1, _ = d.box
        size = (x1 - x0) / 8
        return dataclasses.replace(d, letterings=tuple(
            Lettering(word, (x0, y0 + k * size, x1, y0 + (k + 1) * size), size, d.box)
            for k, word in enumerate(c.CHANNEL_PRINT)))
    assert rules(redraw(clean(), OBJECT, label)) == {"name"}


def test_the_name_stands_on_at_most_two_surfaces() -> None:
    scene = clean()
    far = [Thing(0, "scenery", 0.0, 6.0, _set("seabed", box, print_name=True), box)
           for box in ((0.0, H, W, 2 * H), (W, H, 2 * W, 2 * H))]
    things = (*scene.things[:2], *far, *scene.things[2:])
    shift = {i: i + 2 for i in range(2, len(scene.things))}
    shows = tuple(tuple(shift[i] for i in beat) for beat in scene.shows)
    assert "name" in rules(dataclasses.replace(scene, things=things, shows=shows))


def test_the_name_needs_all_three_words() -> None:
    assert rules(_letterings(lambda lets: tuple(lt for lt in lets if lt.text != "MYSTERIES"))) == {"name"}


def test_the_name_words_stay_in_order() -> None:
    assert rules(_letterings(lambda lets: (*lets[1:2], *lets[:1], *lets[2:]))) == {"name"}


def test_the_name_is_held_long_enough_to_read() -> None:
    assert rules(clean(hold=0.3, glide=0.4)) == {"name"}


def test_the_name_is_large_enough_on_screen() -> None:
    small = (c.BOARD_NAME_MIN_PX - 1) / NAME_ZOOM
    shrunk = _letterings(lambda lets: tuple(dataclasses.replace(lt, size=small) for lt in lets))
    assert rules(shrunk) == {"name"}


def test_the_name_is_never_covered() -> None:
    """A fill over the whole printed surface, every corner of it outside the lettering boxes."""
    lets = clean().things[SEABED].draw(5.0).letterings
    x0, y0 = min(lt.box[0] for lt in lets) - 20, min(lt.box[1] for lt in lets) - 20
    x1, y1 = max(lt.box[2] for lt in lets) + 20, max(lt.box[3] for lt in lets) + 20
    sheet = Mark("fill", (np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]),), TINT)

    def cover(t: float, d: Drawn) -> Drawn:
        return dataclasses.replace(d, marks=(*d.marks, sheet)) if d.marks else d
    assert rules(redraw(clean(), SHELL, cover)) == {"name"}


# reveal

def test_a_thing_drawn_where_the_camera_is_not_looking() -> None:
    """Station 1's object cued at 2 s, while the camera is still at station 0."""
    scene = swap(clean(), OBJECT, cue=2.0, length=10.0, draw=_object(1450, 1250, 2.0, 10.0))
    assert rules(scene) == {"reveal"}


def test_the_critic_frame_stays_inside_its_beat() -> None:
    """A length longer than the time left in the beat pushes the reveal's end past the beat."""
    scene = swap(clean(), OBJECT, cue=11.5, length=2.5, draw=_object(1450, 1250, 11.5, 2.5))
    assert "reveal" in rules(scene)


def test_a_revisited_thing_must_be_in_the_critic_frame() -> None:
    scene = clean()
    shows = (scene.shows[0], (*scene.shows[1], DATE))
    assert rules(dataclasses.replace(scene, shows=shows)) == {"reveal"}


# empty, set, place (p3i-look-contracts: the first antikythera render)

def test_a_long_stretch_with_nothing_drawn_in_view_is_empty() -> None:
    """The calendar moved from 0.5 s to 1.6 s: nothing but the set is in view until the copies at 1.5 s."""
    def late(t: float) -> Drawn:
        return props.calendar(["205 BC"], 300, 600, 300, t - 1.6, 4.4)
    found = checks.problems(swap(clean(), DATE, cue=1.6, length=4.4, draw=late))
    assert {p.split(": ")[1] for p in found} == {"empty"}
    assert any(p.startswith("beat 0: empty: ") for p in found)


def test_the_camera_waiting_at_a_station_for_a_late_word_is_empty() -> None:
    """Greece cued at 8.4 s: the camera rests at station 1 from ARRIVE with only the set in view (the
    render's 20, 40 and 50 s frames). Greece's zoom then runs into the number's cue, so place breaks too."""
    late = swap(clean(), PLACE, cue=8.4, length=3.6,
                draw=lambda t: globe.globe("Greece", 1500, 700, 300, t - 8.4, 3.6))
    assert "empty" in rules(late)


def test_a_resting_view_across_two_sets_is_caught() -> None:
    """Beat 0's view pans 20 px right at zoom 1, so its critic frame shows the edge of station 1."""
    scene = clean()
    keys = tuple(Key(k.t, View(V0.x + 20, V0.y, 1.0)) if k.view == V0_DRIFT else k for k in scene.keys)
    assert rules(dataclasses.replace(scene, keys=keys)) == {"set"}


def test_a_place_the_camera_never_zooms_in_on_is_caught() -> None:
    """Greece as a whole globe only (the render's black smudge at 10 s): its focus stays a few px."""
    assert rules(clean(zoom=False)) == {"place"}


def test_a_place_zoom_after_the_next_cue_does_not_count() -> None:
    """The number is cued at 9.0 s, before the camera reaches Greece's focus at 9.5 s."""
    scene = swap(clean(), NUMBER, cue=9.0, length=3.0,
                 draw=lambda t: props.numeral("1,200", 1750, 1100, 90, t - 9.0, 3.0))
    assert "place" in rules(scene)


def test_a_globe_that_zooms_in_on_its_place_needs_no_camera_zoom() -> None:
    """p3i-look-contracts, ruling (a): the real globe enlarges Greece itself by the end of its reveal
    (p3i-look-land), so the
    camera resting at zoom near 1 meets the place rule."""
    assert rules(swap(clean(zoom=False), PLACE, draw=_real_greece)) == set()


# stack (p3i-look-land: the shipwreck stood on the 60 BC calendar)

def test_an_object_stacked_above_a_date_is_caught() -> None:
    """Beat 0's shell moved from under the calendar (the clean scene, no stack) to stand just over it,
    as the render's shipwreck did."""
    scene = swap(clean(), SHELL, draw=_object(300, 450, 2.0, 4.0, gone=(8.5, 11.5)))
    found = checks.problems(scene)
    assert {p.split(": ")[1] for p in found} == {"stack"}
    assert any(p.startswith("beat 0: stack: ") for p in found)


def test_problems_name_the_beat() -> None:
    found = checks.problems(swap(clean(), COPIES, count=7))
    assert found and all(p.startswith("beat 0: count: ") for p in found)


def test_acceptance() -> None:
    """A scene of real drawings passes, and the owner's cut-off count is stopped before any frame."""
    assert checks.problems(clean()) == []
    test_a_count_cut_off_at_the_frame_edge_is_caught()


def test_the_name_view_frames_the_name() -> None:
    """Guards the fixture: the printed name is whole in the name view, so the name tests test the rule."""
    view = _name_view()
    box = seen(view)
    for lt in clean().things[SEABED].draw(5.0).letterings:
        assert box[0] <= lt.box[0] and lt.box[2] <= box[2] and box[1] <= lt.box[1] and lt.box[3] <= box[3]
        assert lt.size * view.zoom >= c.BOARD_NAME_MIN_PX

"""Toon layout contract (p3g-layout): places, spans, layout, fit, motion states, shots and cameras.

Unit cases on fake sprites (w, h, foot_w, pivot_x, piece_x0), so no scene build and no FFmpeg. The
spike's whole-build cases (test_overlays.py) belong to p3g-scene and p3g-checks. Locked.
"""

import math
import random
from types import SimpleNamespace

import pytest

from pipeline import constants as c
from pipeline.visuals.toon import layout as L
from pipeline.visuals.toon.types import HOME, Cam, ToonError

X0, X1 = c.TOON_X_RANGE
REGION = (c.TOON_HEADLINE_BOTTOM, c.TOON_FIT_BOTTOM)


def sprite(w: float = 100, h: float = 100) -> SimpleNamespace:
    return SimpleNamespace(w=w, h=h, foot_w=w * 0.6, pivot_x=w * 0.6, piece_x0=w * 0.5)


def member(mid: str = "rock", place: str = "ground", count: int = 1, accent: bool = False,
           kind: str = "object", segs: list | None = None, w: float = 100, h: float = 100) -> L.Member:
    return L.Member(mid, place, count, accent, kind, sprite(w, h), segs=segs or [])  # type: ignore[arg-type]


def placed(m: L.Member, x: float = 540, y: float = 1000, height: float = 200) -> L.Member:
    m.insts = [L.Inst(x, y, height, 0.0)]
    return m


def at(m: L.Member, t: float) -> L.State:
    s = L.state(m, 0, t)
    assert s is not None
    return s


# Boxes, places, spans -------------------------------------------------------------------------------

def test_union_holds_every_box_and_refuses_none() -> None:
    assert L.union([(0, 5, 10, 20), (-3, 8, 4, 30)]) == (-3, 5, 10, 30)
    with pytest.raises(ValueError):
        L.union([])


def test_staggered_needs_one_upper_and_one_lower() -> None:
    assert L.staggered([member("a", "sky"), member("b", "ground")])
    assert not L.staggered([member("a", "ground"), member("b", "ground")])
    assert not L.staggered([member("a", "sky"), member("b", "ground"), member("c", "ground")])


def test_base_y_per_place() -> None:
    assert L.base_y("sky", 200, False, 0) == c.TOON_SKY_Y
    assert L.base_y("horizon", 200, False, 0) == c.TOON_HORIZON_Y + c.TOON_HORIZON_LIFT
    assert L.base_y("horizon", 200, True, 0) == c.TOON_WATER_Y + c.TOON_HORIZON_LIFT
    assert L.base_y("in_water", 200, True, 0) == c.TOON_WATER_Y + c.TOON_IN_WATER_GAP + 200
    assert L.base_y("on_water", 200, True, 0) == pytest.approx(c.TOON_WATER_Y + c.TOON_ON_WATER_SINK * 200)
    lo, hi = c.TOON_GROUND_BAND
    assert L.base_y("ground", 200, False, 0) == hi - c.TOON_GROUND_FOOT_GAP
    assert L.base_y("ground", 200, False, 0.5) == pytest.approx((lo + hi) / 2)


def test_spans_split_a_shared_place_in_member_order() -> None:
    ms = [member("a"), member("b"), member("c")]
    room = L.spans(ms)
    width = (X1 - X0) / 3
    assert [room[m.id] for m in ms] == [pytest.approx((X0 + k * width, width)) for k in range(3)]


def test_spans_put_a_slider_on_the_right_of_two() -> None:
    slider = member("s", segs=[(0.0, "slide", "fact")])
    room = L.spans([slider, member("r")])
    assert room["r"][0] == X0 and room["s"][0] > room["r"][0]
    assert room["s"][0] + room["s"][1] == pytest.approx(X1)


def test_spans_stagger_the_upper_left_and_the_lower_right() -> None:
    room = L.spans([member("low", "ground"), member("up", "sky")])
    assert room["up"][0] == X0
    assert room["low"][0] + room["low"][1] == pytest.approx(X1)


# Layout and fit -------------------------------------------------------------------------------------

def test_a_row_centres_each_instance_in_its_cell_and_sorts_by_y() -> None:
    m = member(count=3, w=50, h=100)
    L.layout([m], False, random.Random(1), REGION[0])
    cell = (X1 - X0) / 3
    assert sorted(i.x for i in m.insts) == pytest.approx([X0 + cell * (k + 0.5) for k in range(3)])
    assert [i.y for i in m.insts] == sorted(i.y for i in m.insts)
    assert all(i.height <= c.TOON_PLACE_HEIGHT["ground"] + 1e-9 for i in m.insts)


def test_more_than_a_row_makes_a_smaller_grid() -> None:
    m = member(count=c.TOON_ROW_MAX + 2)
    L.layout([m], False, random.Random(1), REGION[0])
    assert len(m.insts) == c.TOON_ROW_MAX + 2
    assert max(i.height for i in m.insts) <= c.TOON_PLACE_HEIGHT["ground"] * c.TOON_GRID_HEIGHT + 1e-9
    assert len({round(i.y, 3) for i in m.insts}) > 1


def test_a_hero_grows_but_keeps_its_top_and_bottom() -> None:
    m = member(w=60, h=100)
    L.layout([m], False, random.Random(1), REGION[0])
    inst = m.insts[0]
    assert inst.height > c.TOON_PLACE_HEIGHT["ground"]
    assert inst.y - inst.height >= REGION[0] - 1e-9 and inst.y <= c.TOON_SUBJECT_BOTTOM


def test_two_members_are_capped() -> None:
    ms = [member("a", w=60), member("b", w=60)]
    L.layout(ms, False, random.Random(1), REGION[0], size=c.TOON_FIT_SIZE[1])
    cap = c.TOON_SUBJECT_MAX_SHARE[0] * (c.TOON_FIT_BOTTOM - c.TOON_HEADLINE_BOTTOM)
    assert all(i.height <= cap + 1e-9 for m in ms for i in m.insts)


def test_staggered_lower_stands_under_the_upper() -> None:
    up, low = member("up", "sky"), member("low", "ground")
    L.layout([up, low], False, random.Random(1), REGION[0])
    gap = min(i.y - i.height for i in low.insts) - max(i.y for i in up.insts)
    assert gap == pytest.approx(c.TOON_STAGGER_GAP)
    assert up.insts[0].height == pytest.approx(low.insts[0].height)


def test_a_slider_keeps_room_on_its_right() -> None:
    m = member(count=2, segs=[(0.0, "slide", "fact")])
    L.layout([m], False, random.Random(1), REGION[0])
    right = max(i.x + m.width(i) / 2 for i in m.insts)
    assert right <= X1 - c.TOON_SLIDE_ROOM * (X1 - X0) + 1e-6


def test_a_seed_repeats_the_layout() -> None:
    def run() -> list[tuple[float, float, float, float]]:
        m = member(count=7)
        L.layout([m], False, random.Random(5), REGION[0])
        return [(i.x, i.y, i.height, i.phase) for i in m.insts]
    assert run() == run()


def test_fit_centres_the_subjects_in_the_region() -> None:
    m = member(w=80)
    cam = L.fit([m], False, random.Random(1), REGION)
    inst = m.insts[0]
    top, bottom = cam(inst.x, inst.y - inst.height)[1], cam(inst.x, inst.y)[1]
    assert cam.z == 1.0
    assert (top + bottom) / 2 == pytest.approx(sum(REGION) / 2, abs=1.0)


def test_fit_refuses_a_layout_that_fills_too_little() -> None:
    m = member("needle", w=10, h=100)
    with pytest.raises(ToonError, match="needle"):
        L.fit([m], False, random.Random(1), (0.0, 6000.0))


# Slides and taps ------------------------------------------------------------------------------------

def test_a_shove_slides_once_its_ice_has_cracked() -> None:
    m = member(segs=[(1.0, "shove", "fact")])
    assert L.slide_time(m, 1.0 + c.TOON_CRACK_GROW_S) == 0
    assert L.slide_time(m, 3.0 + c.TOON_CRACK_GROW_S) == pytest.approx(2.0)
    assert L.slide_time(member(segs=[(1.0, "slide", "fact"), (2.0, "still", "fact")]), 5.0) == 1.0


def test_set_speed_lands_the_front_edge_inside_the_range() -> None:
    m = placed(member(segs=[(0.0, "slide", "fact")]), x=300, height=100)
    L.set_speed(m, 4.0)
    s = at(m, 4.0)
    assert s.x + m.width(m.insts[0]) / 2 == pytest.approx(X1 - c.TOON_EDGE_PX)
    still = placed(member())
    L.set_speed(still, 4.0)
    assert still.speed == 0


def test_tap_knocks() -> None:
    step = c.TOON_TAP_S
    assert L.tap_knocks(2.0, 10.0, None) == [2.0]
    assert L.tap_knocks(2.0, 10.0, 3) == pytest.approx([2.0, 2.0 + step, 2.0 + 2 * step])
    assert len(L.tap_knocks(0.0, 100.0, 99)) == c.TOON_TAP_KNOCKS_MAX
    assert L.tap_knocks(0.0, 2 * step, 5) == pytest.approx([0.0, step])


# States ---------------------------------------------------------------------------------------------

def test_hidden_and_left_out_states_are_none() -> None:
    m = placed(member(segs=[(0.0, "still", "fact")]))
    m.hidden_until, m.gone_at = 1.0, 5.0
    m.insts[0].off.append((2.0, 3.0))
    assert [L.state(m, 0, t) is None for t in (0.5, 1.5, 2.5, 3.5, 5.0)] == [True, False, True, False, True]


def test_tones() -> None:
    assert at(placed(member(accent=True, segs=[(0.0, "still", "fact")])), 1).tone == "accent"
    assert at(placed(member(segs=[(0.0, "still", "fact")])), 1).tone == "plain"
    assert at(placed(member(accent=True, segs=[(0.0, "still", "theory")])), 1).tone == "ghost"
    grid = placed(member(segs=[(0.0, "still", "fact")]))
    grid.fill_at = [2.0]
    assert (at(grid, 1).tone, at(grid, 3).tone) == ("plain", "accent")


@pytest.mark.parametrize(("motion", "dy0"), [("fall", -c.TOON_FALL_PX), ("rise", c.TOON_RISE_PX)])
def test_entering_motions_start_off_and_land(motion: str, dy0: float) -> None:
    m = placed(member(segs=[(1.0, motion, "fact")]))
    assert at(m, 1.0).y == pytest.approx(1000 + dy0)
    assert at(m, 1.0 + c.TOON_ENTERS[motion]).y == pytest.approx(1000)
    assert L.entering(m, 1.0) and not L.entering(m, 1.0 + c.TOON_ENTERS[motion])


def test_appear_grows_from_nothing() -> None:
    m = placed(member(segs=[(1.0, "appear", "fact")]))
    assert at(m, 1.0).scale == pytest.approx(0)
    assert at(m, 1.0 + c.TOON_APPEAR_S).scale == pytest.approx(1)


def test_a_crack_grows_then_drops_its_piece() -> None:
    m = placed(member(segs=[(0.0, "crack", "fact")]))
    mid = at(m, c.TOON_CRACK_GROW_S / 2)
    assert 0 < mid.crack < c.SPRITE_CRACK_STEPS and mid.piece is None
    end = at(m, c.TOON_CRACK_GROW_S + c.TOON_CRACK_DROP_S)
    assert end.crack == c.SPRITE_CRACK_STEPS
    assert end.piece == pytest.approx((c.TOON_CRACK_TILT, c.TOON_CRACK_DROP * 200))
    m.drop_max = 50
    assert at(m, 10.0).piece == pytest.approx((c.TOON_CRACK_TILT, 50))


def test_a_tap_leans_on_each_knock_and_levels_between() -> None:
    m = placed(member(segs=[(1.0, "tap", "fact")]))
    m.taps = [1.0, 1.0 + c.TOON_TAP_S]
    assert at(m, 1.0).rot == pytest.approx(c.TOON_TAP_TILT)
    assert at(m, 1.0 + c.TOON_TAP_S).rot == pytest.approx(c.TOON_TAP_TILT)
    assert at(m, 1.0 + c.TOON_TAP_S / 2).rot == pytest.approx(0, abs=1e-9)
    assert at(m, 1.0 + c.TOON_TAP_S + c.TOON_TAP_HALF_S).rot == pytest.approx(0, abs=1e-9)


def test_a_spin_turns_about_the_centre() -> None:
    m = placed(member(segs=[(0.0, "spin", "fact")]))
    centre = None
    for u in (0.0, c.TOON_SPIN_S / 4, c.TOON_SPIN_S / 3, c.TOON_SPIN_S / 2):
        s = at(m, u)
        assert s.rot % (2 * math.pi) == pytest.approx(2 * math.pi * u / c.TOON_SPIN_S)
        box = L.body_rect(m, m.insts[0], s, HOME)
        here = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
        centre = centre or here
        assert here == pytest.approx(centre, abs=1e-6)


def test_colour_turns_accent_on_the_cue_with_a_bump() -> None:
    m = placed(member(segs=[(0.0, "still", "fact"), (2.0, "colour", "fact")]))
    assert (at(m, 1.9).tone, at(m, 2.0).tone, at(m, 5.0).tone) == ("plain", "accent", "accent")
    assert at(m, 2.0 + c.TOON_COLOUR_S / 2).scale > 1
    assert at(m, 2.0 + c.TOON_COLOUR_S).scale == pytest.approx(1)


def test_colour_on_a_character_is_refused() -> None:
    m = placed(member("horse", kind="character", segs=[(0.0, "colour", "fact")]))
    with pytest.raises(ToonError, match="horse"):
        L.state(m, 0, 1.0)


def test_a_motion_never_carries_the_body_past_the_range() -> None:
    m = placed(member(segs=[(0.0, "pulse", "fact")]), x=X1 - 100, height=200)
    for k in range(12):
        box = L.body_rect(m, m.insts[0], at(m, k * 0.1), HOME)
        assert X0 - 1e-6 <= box[0] and box[2] <= X1 + 1e-6


# Moving ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("motion", ["bob", "shake", "sway", "pulse", "spin", "drift"])
def test_periodic_motions_move(motion: str) -> None:
    assert L.moving(placed(member(segs=[(0.0, motion, "fact")])), 1.0)


def test_still_does_not_move() -> None:
    assert not L.moving(placed(member(segs=[(0.0, "still", "fact")])), 1.0)


def test_colour_moves_only_while_it_changes() -> None:
    m = placed(member(segs=[(0.0, "colour", "fact")]))
    assert L.moving(m, 0.0) and not L.moving(m, c.TOON_COLOUR_S + 0.1)


def test_a_tap_moves_near_a_knock() -> None:
    m = placed(member(segs=[(0.0, "tap", "fact")]))
    m.taps = [1.0]
    assert L.moving(m, 0.8) and not L.moving(m, 3.0)


def test_spread_counts_as_moving() -> None:
    assert L.moving(placed(member(segs=[(0.0, "spread", "fact")])), 1.0)


def test_subject_box_waits_for_an_entry() -> None:
    m = placed(member(segs=[(0.0, "fall", "fact")]))
    assert L.subject_box(m, 0, 0.1) is None
    box = L.subject_box(m, 0, 2.0)
    assert box == pytest.approx((540 - 100, 800, 540 + 100, 1000))


def test_may_leave_out() -> None:
    target, other = placed(member("t")), placed(member("o", segs=[(1.5, "bob", "fact")]))
    shot = L.Shot(1.0, 2.0, "detail", target, False)
    assert not L.may_leave_out(other, 0, shot, [1.0, 1.5], False)  # cued inside the shot
    ghost = placed(member("g", segs=[(0.0, "still", "theory")]))
    assert not L.may_leave_out(ghost, 0, shot, [1.0], False)
    assert L.may_leave_out(ghost, 0, shot, [1.0], True)
    assert L.may_leave_out(placed(member("p", segs=[(0.0, "still", "fact")])), 0, shot, [1.0], False)


# Shots and cameras ----------------------------------------------------------------------------------

def test_shots_open_wide_on_the_accent_and_cut_on_beats() -> None:
    a, b = placed(member("a")), placed(member("b", accent=True))
    shots = L.shots_for([a, b], [(2.0, "detail", "a")], 0.0, 3.0, None)
    assert [(s.t0, s.kind, s.target.id if s.target else None) for s in shots] == [
        (0.0, "wide", "b"), (2.0, "detail", "a")]


def test_a_long_gap_is_split_into_auto_shots() -> None:
    m = placed(member(segs=[(0.0, "bob", "fact")]))
    shots = L.shots_for([m], [], 0.0, 10.0, None)
    assert len(shots) == math.ceil(10.0 / c.TOON_SHOT_MAX_S)
    assert all(s.t1 - s.t0 <= c.TOON_SHOT_MAX_S + 1e-9 for s in shots)
    assert [s.auto for s in shots] == [False] + [True] * (len(shots) - 1)
    assert [s.kind for s in shots[1:]] == ["detail", "pull_out", "follow"][: len(shots) - 1]


def test_the_globe_drops_beats_under_it_and_resumes_after() -> None:
    m = placed(member("m"))
    beats = [(1.0, "detail", "m"), (2.0, "follow", "m")]
    shots = L.shots_for([m], beats, 0.0, 4.0, (1.5, 3.0))
    want = [(0.0, "wide"), (1.0, "detail"), (1.5, "globe"), (3.0, "follow")]
    assert [(s.t0, s.kind) for s in shots] == want


def test_of_two_marks_at_one_time_the_last_wins() -> None:
    m = placed(member("m"))
    shots = L.shots_for([m], [(0.0, "detail", "m")], 0.0, 2.0, None)
    assert [(s.t0, s.kind) for s in shots] == [(0.0, "detail")]


def test_fit_z_and_aimed() -> None:
    assert L.fit_z(3.0, [(0, 0, 100, 100)], (0, 1000)) == 3.0
    assert L.fit_z(3.0, [(0, 0, 600, 100)], (0, 1000)) == pytest.approx((X1 - X0) / 600)
    assert L.fit_z(3.0, [(0, 0, 2000, 100)], (0, 1000)) == 1.0
    cam = L.aimed(2.0, (100, 200, 300, 400), (400, 1000))
    assert cam(200, 300) == pytest.approx((c.TOON_FOCUS[0], 700))


def test_a_detail_holds_one_camera_on_its_subject() -> None:
    m = placed(member(segs=[(0.0, "still", "fact")]), height=200)
    shot = L.Shot(0.0, 1.0, "detail", m, False)
    cams = L.shot_cams(shot, 0, list(range(c.FPS)), c.TOON_DETAIL_Z, REGION, HOME)
    assert len(set(cams.values())) == 1
    assert next(iter(cams.values())).z == pytest.approx(c.TOON_DETAIL_Z)


def test_a_pull_out_eases_home_while_its_subject_moves() -> None:
    m = placed(member(segs=[(0.0, "shake", "fact")]), height=200)
    frames = list(range(int(c.TOON_PULL_S * c.FPS) + 2 * c.FPS))
    cams = L.shot_cams(L.Shot(0.0, frames[-1] / c.FPS, "pull_out", m, False), 0, frames, 2.0, REGION, HOME)
    assert cams[frames[0]].z > 1.5
    end = cams[frames[-1]]
    assert (end.z, end.cx, end.cy) == pytest.approx((HOME.z, HOME.cx, HOME.cy))


def test_a_follow_keeps_its_subject_in_the_range() -> None:
    m = placed(member(segs=[(0.0, "slide", "fact")]), x=200, height=150)
    L.set_speed(m, 3.0)
    frames = list(range(3 * c.FPS))
    cams = L.shot_cams(L.Shot(0.0, 3.0, "follow", m, False), 0, frames, c.TOON_FOLLOW_Z, REGION, HOME)
    for k in frames:
        box = L.subject_box(m, 0, k / c.FPS)
        assert box is not None
        x0, _ = cams[k](box[0], box[1])
        x1, _ = cams[k](box[2], box[3])
        assert X0 - 1 <= x0 and x1 <= X1 + 1


def test_settle_widens_until_kept_and_else_goes_home() -> None:
    m = placed(member(segs=[(0.0, "still", "fact")]), height=150)
    shot = L.Shot(0.0, 0.5, "detail", m, False)
    frames = list(range(c.FPS // 2))
    home = Cam(1.0, *c.TOON_FOCUS)
    assert set(L.settle(shot, 0, frames, REGION, home, lambda cams: False).values()) == {home}
    cams = L.settle(shot, 0, frames, REGION, home, lambda cams: max(x.z for x in cams.values()) <= 1.5)
    zs = {x.z for x in cams.values()}
    assert len(zs) == 1 and 1.0 < zs.pop() <= 1.5


def test_acceptance() -> None:
    """A tapping hero fits its region, knocks three times, and a detail keeps it in the safe width."""
    m = member("horse", kind="character", segs=[(0.0, "still", "fact"), (1.0, "tap", "fact")], w=120)
    cam = L.fit([m], False, random.Random(3), REGION)
    m.taps = L.tap_knocks(1.0, 3.0, 3)
    assert cam.z == 1.0 and len(m.taps) == 3
    assert at(m, m.taps[1]).rot == pytest.approx(c.TOON_TAP_TILT) and L.moving(m, m.taps[2] - 0.1)
    shots = L.shots_for([m], [(1.0, "detail", "horse")], 0.0, 3.0, None)
    detail = shots[1]
    frames = list(range(round(detail.t0 * c.FPS), round(detail.t1 * c.FPS)))
    cams = L.settle(detail, 0, frames, REGION, cam, lambda cams: True)
    assert len(set(cams.values())) == 1
    box = L.subject_box(m, 0, detail.t0)
    assert box is not None
    (x0, y0), (x1, y1) = cams[frames[0]](box[0], box[1]), cams[frames[0]](box[2], box[3])
    assert X0 - 1 <= x0 and x1 <= X1 + 1 and y0 < y1

"""Toon effects contract (p3g-effects): drawing primitives, ground, particles, line cuts, rings, the flip
calendar and ice.

Unit cases with no scene build and no FFmpeg; Ice gets fake members (place, insts, width). The seeded
cases replay the documented draw order, so a port that reorders the spike's random draws fails here
before the golden plans. The owner's T3 deltas (line width cap, headline band cut) have their own
cases. Locked.
"""

import math
import random
import re
from types import SimpleNamespace

import pytest

from pipeline import constants as c
from pipeline.visuals.toon import effects as E
from pipeline.visuals.toon.types import HOME, Cam

INF = math.inf
HEAD = [(400.0, 300.0, 680.0, 440.0)]  # a narrow two-line headline box
DIALOGUE = r"Dialogue: (\d+),(\d+):(\d\d):(\d\d\.\d\d),(\d+):(\d\d):(\d\d\.\d\d),[^,]*,,0,0,0,,(.*)"


def quads(path: str) -> list[list[tuple[float, float]]]:
    """The polygons of a drawing made of "m x y l ..." parts."""
    out = []
    for part in path.split("m ")[1:]:
        nums = [float(v) for v in part.replace("l", " ").split()]
        out.append(list(zip(nums[::2], nums[1::2], strict=True)))
    return out


def quad_width(q: list[tuple[float, float]]) -> float:
    return math.dist(q[0], q[3])


def events(evs: list[str]) -> list[tuple[int, float, float, str]]:
    """(layer, start s, end s, text) of each Dialogue line."""
    out = []
    for e in evs:
        m = re.match(DIALOGUE, e)
        assert m, e
        g = m.groups()
        start = int(g[1]) * 3600 + int(g[2]) * 60 + float(g[3])
        end = int(g[4]) * 3600 + int(g[5]) * 60 + float(g[6])
        out.append((int(g[0]), start, end, g[7]))
    return out


# Drawing primitives -----------------------------------------------------------------------------

def test_poly_rounds_to_whole_px() -> None:
    assert E.poly([(0, 0), (10.4, 5.6), (-3.2, 7)]) == "m 0 0 l 10 6 -3 7 "


def test_circle_pts_start_at_angle_zero() -> None:
    pts = E.circle_pts(100, 50, 20, n=4)
    assert len(pts) == 4
    assert pts[0] == pytest.approx((120, 50))
    assert pts[1] == pytest.approx((100, 70))
    assert E.circle_pts(0, 0, 10, 5, 4)[1] == pytest.approx((0, 5))


def test_smooth_passes_through_every_point() -> None:
    pts = [(0.0, 0.0), (100.0, 0.0), (100.0, 100.0), (0.0, 100.0)]
    path = E.smooth(pts)
    assert path.startswith("m 0 0 ")
    segs = path.split("b ")[1:]
    assert len(segs) == 4
    ends = [tuple(float(v) for v in s.split()[4:6]) for s in segs]
    assert ends == [(100, 0), (100, 100), (0, 100), (0, 0)]
    assert tuple(float(v) for v in segs[0].split()[:2]) == (17, -17)  # p1 + (p2 - p0) / 6, rounded


def test_stroke_is_one_quad_per_segment() -> None:
    assert E.stroke([(0, 0), (10, 0)], 4) == "m 0 2 l 10 2 10 -2 0 -2 "
    assert len(quads(E.stroke([(0, 0), (10, 0), (10, 30)], 4))) == 2
    assert E.stroke([(5, 5)], 4) == ""


def test_line_w_grows_with_zoom_up_to_the_cap() -> None:
    """Owner T3: lines heavy at 2.4 zoom, so the width stops growing at TOON_LINE_MAX_PX."""
    assert E.line_w(c.TOON_LINE_PX, 1.0) == c.TOON_LINE_PX
    assert E.line_w(c.TOON_LINE_PX, 0.5) == pytest.approx(c.TOON_LINE_PX / 2)
    assert E.line_w(c.TOON_LINE_PX, c.TOON_DETAIL_Z) == c.TOON_LINE_MAX_PX
    assert c.TOON_LINE_PX < c.TOON_LINE_MAX_PX < c.TOON_LINE_PX * c.TOON_DETAIL_Z


def test_shape_event_format() -> None:
    e = E.shape(1.0, 2.0, 3, "m 0 0 l 1 1 ", "E8501E")
    assert e == ("Dialogue: 3,0:00:01.00,0:00:02.00,Shape,,0,0,0,,"
                 "{\\an7\\pos(0,0)\\1c&H1E50E8&\\1a&H00&\\bord0\\shad0\\p1}m 0 0 l 1 1 {\\p0}")
    edged = E.shape(0, 1, 1, "m 0 0 ", "F4F1EA", "1A1A1A", 1.5, alpha="60", blur=2)
    assert "\\1a&H60&\\3c&H1A1A1A&\\bord1.5\\blur2\\shad0\\p1}" in edged


def test_outline_has_a_clear_fill() -> None:
    e = E.outline(0, 1, 2, "m 0 0 ", "1A1A1A", 2)
    assert "\\1a&HFF&" in e and "\\3c&H1A1A1A&\\bord2" in e


def test_frame_spans_cover_each_frame_once() -> None:
    t0, t1 = 0.31, 1.27
    spans = E.frame_spans(t0, t1)
    ks = [k for k, _, _ in spans]
    assert ks == list(range(math.ceil(t0 * c.FPS), math.ceil(t1 * c.FPS)))
    assert spans[0][1] == max(t0, (ks[0] - 0.5) / c.FPS)
    assert spans[-1][2] == min(t1, (ks[-1] + 0.5) / c.FPS)
    for (_, _, e0), (_, s1, _) in zip(spans, spans[1:], strict=False):
        assert e0 == pytest.approx(s1)
    for k, s, e in spans:
        assert s <= k / c.FPS <= e


# Ground ---------------------------------------------------------------------------------------------

def test_no_ground_lines_for_none_and_sky() -> None:
    assert E.ground_shapes("none", random.Random(1)) == []
    assert E.ground_shapes("sky", random.Random(1)) == []


def test_water_is_a_far_shore_then_wave_rows_to_the_world_bottom() -> None:
    lines = E.ground_shapes("water", random.Random(4))
    rows = range(c.TOON_WATER_Y + c.TOON_WAVES[0], c.TOON_WORLD_BOTTOM, c.TOON_WAVES[1])
    assert len(lines) == 1 + len(rows)
    shore = lines[0]
    assert shore[0][0] == c.TOON_SHORE_X[0]
    assert all(abs(y - (c.TOON_WATER_Y - c.TOON_SHORE[0])) <= c.TOON_SHORE[1] + 1e-9 for _, y in shore)
    rng = random.Random(4)
    for row, y in zip(lines[1:], rows, strict=True):
        assert row[0][0] == int(rng.uniform(*c.TOON_WAVE_X0))
        assert all(abs(py - y) <= c.TOON_WAVE_SINE[0] + 1e-9 for _, py in row)


def test_plain_marks_replay_the_draw_order() -> None:
    lines = E.ground_shapes("plain", random.Random(9))
    assert lines[0] == [(c.TOON_GROUND_X[0], c.TOON_HORIZON_Y), (c.TOON_GROUND_X[1], c.TOON_HORIZON_Y)]
    assert len(lines) == 1 + c.TOON_GROUND_MARKS[0]
    rng = random.Random(9)
    for mark in lines[1:]:
        x = rng.uniform(*c.TOON_MARK_X)
        y = rng.uniform(c.TOON_HORIZON_Y + c.TOON_MARK_BAND[0], c.HEIGHT - c.TOON_MARK_BAND[1])
        assert mark == [(x, y), (x + c.TOON_MARK_LEN, y)]


def test_cracked_marks_are_jagged() -> None:
    lines = E.ground_shapes("cracked", random.Random(2))
    assert len(lines) == 1 + c.TOON_GROUND_MARKS[1]
    steps, dx, (dy0, dy1) = c.TOON_CRACK_MARK
    for mark in lines[1:]:
        assert len(mark) == steps + 1
        for (x0, y0), (x1, y1) in zip(mark, mark[1:], strict=False):
            assert abs(x1 - x0) <= dx and dy0 <= y1 - y0 <= dy1


# Particles ------------------------------------------------------------------------------------------

TOP, BOTTOM = c.TOON_HEADLINE_BOTTOM + c.TOON_PART_PAD, c.HEIGHT - c.TOON_PART_PAD


def test_no_particles() -> None:
    assert E.particle_shapes("none", random.Random(1), False)(3.0) == ([], [])


def test_wind_dashes_replay_the_draw_order() -> None:
    n, wrap, speeds, d0, d1, low = c.TOON_WIND
    lines, ells = E.particle_shapes("wind", random.Random(5), False)(1.5)
    assert ells == [] and len(lines) == n
    rng = random.Random(5)
    for dash in lines:
        x, y, v = rng.uniform(0, wrap), rng.uniform(TOP, low), rng.uniform(*speeds)
        assert dash == [((x + v * 1.5) % wrap - d0, y), ((x + v * 1.5) % wrap - d1, y)]


@pytest.mark.parametrize("kind", ["snow", "dust"])
def test_flakes_stay_in_the_band(kind: str) -> None:
    fall, _, r = c.TOON_FLAKES[kind]
    f = E.particle_shapes(kind, random.Random(3), False)
    for t in (0.0, 2.0, 7.5):
        lines, ells = f(t)
        assert lines == [] and len(ells) == c.TOON_FLAKE_COUNT
        for x, y, rx, ry in ells:
            assert 0 <= x < c.WIDTH and TOP <= y < BOTTOM and rx == ry == r
    span = BOTTOM - TOP
    for (_, y0, _, _), (_, y1, _, _) in zip(f(0.0)[1], f(0.1)[1], strict=True):
        assert (y1 - y0) % span == pytest.approx((fall * 0.1) % span, abs=1e-6)


@pytest.mark.parametrize("water", [False, True])
def test_bubbles_rise_from_the_bottom_to_the_floor(water: bool) -> None:
    n, (r0, r1), _ = c.TOON_BUBBLES
    lo = c.TOON_WATER_Y + c.TOON_BUBBLE_FLOOR if water else TOP
    lines, ells = E.particle_shapes("bubbles", random.Random(8), water)(1.0)
    assert lines == [] and len(ells) == n
    for _, y, rx, ry in ells:
        assert lo <= y <= BOTTOM and r0 <= rx == ry <= r1


def test_splash_particles_are_the_seeded_splash() -> None:
    seed = c.TOON_SPLASH[7]
    f = E.particle_shapes("splash", random.Random(1), True)
    at = (c.WIDTH / 2, c.TOON_WATER_Y)
    assert f(0.7) == ([], E.splash(0.7, at, random.Random(seed)))
    drops = E.splash(0.7, at, random.Random(seed))
    assert drops and all(y <= at[1] + c.TOON_SPLASH[5] and r == c.TOON_SPLASH[6] for _, y, r, _ in drops)


# Cutting lines --------------------------------------------------------------------------------------

def test_inside_clips_a_segment() -> None:
    assert E.inside((0, 5), (40, 5), (10, 0, 30, 10)) == pytest.approx((0.25, 0.75))
    u0, u1 = E.inside((0, 50), (40, 50), (10, 0, 30, 10))
    assert u0 >= u1
    u0, u1 = E.inside((0, 20), (0, 40), (10, 0, 30, 100))  # parallel to an edge, outside it
    assert u0 >= u1
    assert E.inside((0, 5), (40, 5), (-INF, 0, INF, 10)) == (0.0, 1.0)


def test_cut_stops_exactly_at_box_edges() -> None:
    assert E.cut([(0, 5), (40, 5)], [(10, 0, 30, 10)]) == [[(0, 5), (10, 5)], [(30, 5), (40, 5)]]
    assert E.cut([(0, 50), (20, 50), (40, 60)], [(10, 0, 30, 10)]) == [[(0, 50), (20, 50), (40, 60)]]
    assert E.cut([(12, 5), (28, 5)], [(10, 0, 30, 10)]) == []


def test_line_cuts_bands_and_padded_boxes() -> None:
    k = c.TOON_LINE_CLEAR
    cuts = E.line_cuts(HEAD, [(100, 600, 200, 650)])
    assert (-INF, c.TOON_CAPTION_TOP - k, INF, c.SAFE_BOTTOM_PX + k) in cuts
    assert (-INF, -INF, INF, 440 + k) in cuts
    assert (100 - k, 600 - k, 200 + k, 650 + k) in cuts
    assert len(cuts) == 3
    assert len(E.line_cuts([], [])) == 1


def test_no_line_beside_the_headline_at_zoom() -> None:
    """Owner T3: zoomed water lines rose beside the headline (round 10, B 14.5 s), because the spike cut
    only the headline's text boxes. A zoomed wave left of the headline box is cut whole."""
    cam = Cam(c.TOON_DETAIL_Z, 540.0, c.TOON_WATER_Y + 280)
    y = float(c.TOON_WATER_Y + c.TOON_WAVES[0])
    wave = [[(400.0, y), (480.0, y)]]
    sx0, sy = cam(*wave[0][0])
    sx1, _ = cam(*wave[0][1])
    assert 0 < sy < HEAD[0][3] and 0 < sx0 < sx1 < HEAD[0][0]  # on screen beside the box, not on it
    assert E.screen_lines(wave, cam, E.line_cuts(HEAD, [])) == []
    assert E.lines_path(wave, cam, c.TOON_LINE_PX, E.line_cuts(HEAD, [])) == ""


def test_lines_path_width_is_capped_at_zoom() -> None:
    line = [[(100.0, 900.0), (300.0, 900.0)]]
    home = quads(E.lines_path(line, HOME, c.TOON_LINE_PX, []))
    zoomed = quads(E.lines_path(line, Cam(c.TOON_DETAIL_Z, 540.0, 900.0), c.TOON_LINE_PX, []))
    assert quad_width(home[0]) == pytest.approx(c.TOON_LINE_PX, abs=1)
    assert quad_width(zoomed[0]) == pytest.approx(c.TOON_LINE_MAX_PX, abs=1)


def test_rings_path_keeps_its_width_and_is_cut() -> None:
    ell = [(540.0, 900.0, 50.0, 50.0)]
    path = E.rings_path(ell, Cam(2.0, 540.0, 900.0), 6, [])
    qs = quads(path)
    assert len(qs) == c.TOON_RING_PTS
    assert all(quad_width(q) == pytest.approx(6, abs=1) for q in qs)
    assert E.rings_path(ell, HOME, 6, [(0, 0, c.WIDTH, c.HEIGHT)]) == ""


def test_ellipses_path_scales_with_zoom() -> None:
    path = E.ellipses_path([(540.0, 900.0, 10.0, 10.0)], Cam(2.0, 540.0, 900.0))
    assert path.startswith(f"m {c.TOON_FOCUS[0] + 20:.0f} {c.TOON_FOCUS[1]:.0f} ")
    assert path.count("b ") == 10


# Rings -----------------------------------------------------------------------------------------------

def test_ring_room_frame_and_boxes() -> None:
    lose = c.TOON_RING_GAP + c.TOON_RING_W
    assert E.ring_room((540, 900), 0.5, []) == pytest.approx(540 - lose)
    assert E.ring_room((540, 900), 0.5, [(700, 0, 800, c.HEIGHT)]) == pytest.approx(160 - lose)
    assert E.ring_room((540, 900), 0.5, [(-INF, 0, INF, 850)]) == pytest.approx(100 - lose)


def test_fading_rings_grow_fade_and_share_room() -> None:
    rings = E.fading_rings([((540.0, 900.0), 200.0, 20.0, 0.1)], 0.5, [])
    assert len(rings) == c.TOON_RING_N
    for j, (cx, cy, rx, ry, fade) in enumerate(rings):
        v = (0.1 + j / c.TOON_RING_N) % 1
        assert (cx, cy) == (540, 900)
        assert rx == pytest.approx(20 + 180 * v) and ry == pytest.approx(rx * 0.5)
        assert fade == min(len(c.TOON_RING_FADES) - 1, int(v * len(c.TOON_RING_FADES)))
    pair = E.fading_rings([((500.0, 900.0), 200.0, 5.0, 0.9), ((600.0, 900.0), 200.0, 5.0, 0.9)], 1.0, [])
    assert pair and max(r[2] for r in pair) <= 50 - c.TOON_RING_W + 1e-9
    assert E.fading_rings([((540.0, 900.0), 10.0, 20.0, 0.1)], 0.5, []) == []


def test_ring_events_one_per_fade_step() -> None:
    rings = [(540.0, 900.0, 50.0, 25.0, 0), (540.0, 900.0, 80.0, 40.0, 0), (540.0, 900.0, 120.0, 60.0, 2)]
    evs = events(E.ring_events(rings, 1.0, 1.04, "1A1A1A"))
    assert [e[0] for e in evs] == [c.TOON_UNDER_LAYER["ring"]] * 2
    assert f"\\1a&H{c.TOON_RING_FADES[0]}&" in evs[0][3] and f"\\1a&H{c.TOON_RING_FADES[2]}&" in evs[1][3]
    assert evs[0][3].count("m ") == 2 * c.TOON_RING_PTS
    assert E.ring_events([], 0, 1, "1A1A1A") == []


# Flip calendar -----------------------------------------------------------------------------------------

def test_flip_times_land_on_the_word() -> None:
    far = E.flip_times(0.0, 5.0)
    assert len(far) == c.TOON_CAL_STEPS + 1 and far[-1] == 5.0
    assert far[1] - far[0] == pytest.approx(c.TOON_CAL_STEP_S)
    near = E.flip_times(4.36, 5.0)  # 0.08 s steps: under TOON_CAL_STEP_S, over 2 frames
    assert len(near) == c.TOON_CAL_STEPS + 1 and near[1] - near[0] == pytest.approx(0.64 / c.TOON_CAL_STEPS)
    tight = E.flip_times(4.9, 5.0)  # steps floor at 2 frames, so fewer pages
    assert tight[1] - tight[0] == pytest.approx(2 / c.FPS) and len(tight) < c.TOON_CAL_STEPS + 1
    assert E.flip_times(4.99, 5.0) == [5.0]


def test_calendar_steps_years_and_months() -> None:
    assert E.calendar_steps("1912", "", 3) == [("1909", ""), ("1910", ""), ("1911", ""), ("1912", "")]
    assert E.calendar_steps("1913", "february", 3) == [
        ("1912", "november"), ("1912", "december"), ("1913", "january"), ("1913", "february"),
    ]


def test_calendar_shows_one_date_every_frame() -> None:
    reveals = tuple(E.flip_times(1.0, 2.0))
    cal = E.Calendar((100.0, 600.0, 300.0, 790.0), 1.0, 1.0, 4.2, "1913", "february", reveals)
    evs = events(E.calendar_events(cal))
    layers = c.TOON_OVER_LAYER
    assert {e[0] for e in evs} <= {v for k, v in layers.items() if k.startswith("cal")}
    texts = [e for e in evs if e[0] == layers["cal_text"]]
    assert any(e[3].endswith("}1913") for e in texts[-2:])
    assert any("FEBRUARY" in e[3] for e in texts)
    years = [e for e in texts if re.search(r"}\d{4}$", e[3])]
    for k, _, _ in E.frame_spans(1.0, 4.2):
        t = k / c.FPS
        assert sum(s <= t < e for _, s, e, _ in years) == 1, t
    holes = [e for e in evs if e[0] == layers["cal_rings"]]
    assert len(holes) == 1 and holes[0][1] == 1.0 and holes[0][2] == pytest.approx(4.2)


# Ice ---------------------------------------------------------------------------------------------------

def ground_member(xs: list[float], width: float = 100) -> SimpleNamespace:
    return SimpleNamespace(place="ground", insts=[SimpleNamespace(x=x) for x in xs], width=lambda _i: width)


def ice(members: list, crack_t: float | None = 1.0, dx=lambda _m, _t: 0.0) -> E.Ice:  # noqa: ANN001
    return E.Ice(members, crack_t, random.Random(11), dx)  # type: ignore[arg-type]


def test_ice_cracks_between_and_beyond_the_ground_instances() -> None:
    a, b = ground_member([300.0]), ground_member([700.0])
    sheet = ice([a, b, SimpleNamespace(place="sky", insts=[SimpleNamespace(x=540.0)], width=lambda _i: 50)])
    pitch = max(c.TOON_ICE_PANEL_MIN, c.TOON_ICE_PITCH * 100)
    assert 500.0 in sheet.cuts
    assert sheet.cuts == sorted(sheet.cuts)
    left = sorted((x for x in sheet.cuts if x < 300), reverse=True)
    assert left[0] == pytest.approx(300 - pitch / 2)
    assert all(a - b == pytest.approx(pitch) for a, b in zip(left, left[1:], strict=False))
    assert all(c.TOON_ICE_X[0] < x < c.TOON_ICE_X[1] for x in sheet.cuts)
    for crack, x in zip(sheet.cracks, sheet.cuts, strict=True):
        assert len(crack) == c.TOON_ICE_CRACK_PTS
        assert crack[0][1] == c.TOON_HORIZON_Y and crack[-1][1] == c.TOON_WORLD_BOTTOM
        assert all(abs(px - x) <= c.TOON_ICE_JITTER for px, _ in crack)
    assert len(sheet.panels) == len(sheet.cuts) + 1
    assert sum(len(m) for m in sheet.carriers) == 2
    assert all(c.TOON_HORIZON_Y < y < c.HEIGHT for _, _, y in sheet.glints)


def test_ice_close_instances_share_a_panel() -> None:
    sheet = ice([ground_member([500.0, 540.0])])
    assert not any(500 < x < 540 for x in sheet.cuts)


def test_ice_events_before_and_after_the_crack() -> None:
    m = ground_member([300.0])
    sheet = ice([m], crack_t=1.0, dx=lambda _m, t: 40.0 * max(0.0, t - 2.0))
    layers = c.TOON_UNDER_LAYER
    before = events(sheet.events(0.5, 0.48, 0.52, HOME, []))
    assert [e[0] for e in before].count(layers["ice"]) == 1
    assert f"\\1a&H{c.TOON_ICE_ALPHA}&" in next(e[3] for e in before if e[0] == layers["ice"])
    growing = events(sheet.events(1.4, 1.38, 1.42, HOME, []))
    assert len([e for e in growing if e[0] == layers["ice_line"]]) > len(
        [e for e in before if e[0] == layers["ice_line"]])
    after = events(sheet.events(3.0, 2.98, 3.02, HOME, []))
    assert {layers["ice"], layers["ice_moving"], layers["ice_line"]} <= {e[0] for e in after}
    never = ice([m], crack_t=None)
    assert [e[0] for e in events(never.events(9.0, 8.98, 9.02, HOME, []))].count(layers["ice_moving"]) == 0


def test_ice_lines_are_capped_at_zoom() -> None:
    sheet = ice([ground_member([300.0])], crack_t=None)
    cam = Cam(c.TOON_DETAIL_Z, 540.0, 900.0)
    evs = events(sheet.events(0.5, 0.48, 0.52, cam, []))
    line = next(e for e in evs if e[0] == c.TOON_UNDER_LAYER["ice_line"])
    path = line[3].split("\\p1}")[1].split("{\\p0}")[0]
    assert max(quad_width(q) for q in quads(path)) <= c.TOON_LINE_MAX_PX + 1


def test_acceptance() -> None:
    """Water at the detail zoom under a two-line headline: every wave is capped at TOON_LINE_MAX_PX and
    no piece reaches into the headline band or the caption band."""
    cam = Cam(c.TOON_DETAIL_Z, 540.0, c.TOON_WATER_Y + 200)
    cuts = E.line_cuts(HEAD, [])
    waves = E.ground_shapes("water", random.Random(0))
    pieces = E.screen_lines(waves, cam, cuts)
    band = (c.TOON_CAPTION_TOP - c.TOON_LINE_CLEAR + 1e-6, c.SAFE_BOTTOM_PX + c.TOON_LINE_CLEAR - 1e-6)
    assert pieces
    for pl in pieces:
        for _, y in pl:
            assert y >= HEAD[0][3] + c.TOON_LINE_CLEAR - 1e-6
            assert not band[0] < y < band[1]
    widths = [quad_width(q) for q in quads(E.lines_path(waves, cam, c.TOON_LINE_PX, cuts))]
    assert widths and max(widths) <= c.TOON_LINE_MAX_PX + 1

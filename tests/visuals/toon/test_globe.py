"""Toon globe contract (p3g-globe): find, project, the spin and zoom, and the ocean highlight.

The ocean and straight-edge cases are the spike's rounds 8 to 10 regressions (test_overlays.py),
rewritten on `globe.paths` so they need no scene build. The places are the ones the spike's
sample-65s and paint-demo specs locate. Locked.
"""

import math
import re

import numpy as np
import pytest

from pipeline import constants as c
from pipeline.visuals.toon import globe
from pipeline.visuals.toon.types import ToonError

PLACES = ("South Pacific Ocean", "Antarctica", "California")
STEPS = (c.GLOBE_COUNTRY_AT, c.GLOBE_ZOOM_AT, c.GLOBE_S)
CAP_OPACITY = 1 - c.GLOBE_MARINE_ALPHA / 255
DRAWING = re.compile(r"^(m -?\d+ -?\d+ l( -?\d+ -?\d+)+ )*$")


def subpaths(path: str) -> list[np.ndarray]:
    """Each ring of a drawing as an (n, 2) array of its points."""
    rings = path.split("m ")[1:]
    return [np.array([float(v) for v in re.findall(r"-?[\d.]+", s)]).reshape(-1, 2) for s in rings]


def straight_runs(path: str) -> list[float]:
    """Lengths of the straight runs (direction within 3 degrees) along every subpath of a drawing."""
    runs = [0.0]
    for pts in subpaths(path):
        pts = np.vstack([pts, pts[:1]])
        seg = np.diff(pts, axis=0)
        seg = seg[np.hypot(*seg.T) > 0.5]
        ang, length, run = np.degrees(np.arctan2(seg[:, 1], seg[:, 0])), np.hypot(*seg.T), 0.0
        for j in range(len(seg)):
            turn = abs((ang[j] - ang[j - 1] + 180) % 360 - 180) if j else 0.0
            run = run + length[j] if turn <= 3 else length[j]
            runs.append(run)
    return runs


def inside(x: float, y: float, ring: np.ndarray) -> bool:
    """Even-odd ray cast of one point against one closed ring."""
    hit = False
    for (x0, y0), (x1, y1) in zip(ring, np.roll(ring, -1, axis=0), strict=True):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            hit = not hit
    return hit


def opacity(x: float, y: float, caps: tuple[str, ...]) -> float:
    clear = 1.0
    for cap in caps:
        if any(inside(x, y, ring) for ring in subpaths(cap)):
            clear *= 1 - CAP_OPACITY
    return 1 - clear


# ---------- find ----------


def test_find_reads_a_state_with_its_country_any_case() -> None:
    p = globe.find("  california ")
    assert (p.kind, p.name, p.country) == ("state", "California", "United States of America")


def test_find_reads_a_country_and_a_marine_area() -> None:
    assert globe.find("ANTARCTICA").kind == "country"
    assert globe.find("Antarctica").country == "Antarctica"
    ocean = globe.find("south pacific ocean")
    assert (ocean.kind, ocean.country) == ("marine", "")


def test_find_refuses_a_place_not_on_earth() -> None:
    with pytest.raises(ToonError, match="Cydonia"):
        globe.find("Cydonia")


def test_a_country_target_is_inside_its_radius_limits() -> None:
    p = globe.find("California")
    assert -125 <= p.lon <= -114 and 32 <= p.lat <= 42
    assert c.GLOBE_RADIUS_DEG[0] <= p.radius <= c.GLOBE_RADIUS_DEG[1]


def test_the_south_pacific_highlight_is_centred_on_its_open_water() -> None:
    p = globe.find("South Pacific Ocean")
    assert -170 <= p.lon <= -100 and -45 <= p.lat <= -15, f"centred on {p.lon:.0f}, {p.lat:.0f}"
    assert (p.lon, p.lat, p.radius) == pytest.approx(globe.ocean_cap("South Pacific Ocean"))


def test_a_state_lights_after_its_country() -> None:
    assert globe.highlight_at(globe.find("California")) == c.GLOBE_STATE_AT
    assert globe.highlight_at(globe.find("Antarctica")) == c.GLOBE_COUNTRY_AT
    assert globe.highlight_at(globe.find("South Pacific Ocean")) == c.GLOBE_COUNTRY_AT


# ---------- project ----------


def test_project_is_orthographic_north_up() -> None:
    pts = np.array([[0.0, 0.0], [90.0, 0.0], [0.0, 90.0], [-30.0, 0.0]])
    xy = globe.project(pts, 0.0, 0.0, 100.0, (500.0, 800.0))
    assert xy == pytest.approx(np.array([[500, 800], [600, 800], [500, 700], [450, 800]]), abs=1e-6)


def test_project_puts_a_point_behind_the_globe_on_the_limb() -> None:
    xy = globe.project(np.array([[170.0, 10.0]]), 0.0, 0.0, 100.0, (500.0, 800.0))
    assert math.hypot(xy[0, 0] - 500, xy[0, 1] - 800) == pytest.approx(100)


# ---------- paths ----------


@pytest.mark.parametrize("place", PLACES)
def test_every_drawing_is_whole_px_rings(place: str) -> None:
    p = globe.find(place)
    for u in (0.0, *STEPS):
        f = globe.paths(p, u)
        for d in (f.disc, f.land, f.country, f.state, *f.marine):
            assert DRAWING.match(d), f"{place} at {u}: {d[:60]!r}"


def test_the_disc_is_the_globe_radius_and_grows_on_the_zoom() -> None:
    p = globe.find("Antarctica")
    start, end = globe.paths(p, 0.0), globe.paths(p, c.GLOBE_S)
    assert start.r == c.GLOBE_R0
    assert globe.paths(p, c.GLOBE_ZOOM_AT).r == pytest.approx(c.GLOBE_R0)
    assert end.r >= 1.3 * start.r
    ring = subpaths(end.disc)[0]
    assert len(ring) == c.GLOBE_DISC_PTS
    assert np.hypot(*(ring - c.TOON_FOCUS).T) == pytest.approx(end.r, abs=1)


def test_the_globe_is_drawn_round_the_centre_it_is_given() -> None:
    f = globe.paths(globe.find("Antarctica"), 0.0, (300.0, 600.0), 200.0)
    ring = subpaths(f.disc)[0]
    assert np.hypot(ring[:, 0] - 300, ring[:, 1] - 600) == pytest.approx(200, abs=1)


def test_a_country_lights_on_its_time_at_full_strength() -> None:
    p = globe.find("Antarctica")
    before, after = globe.paths(p, c.GLOBE_COUNTRY_AT - 0.05), globe.paths(p, c.GLOBE_COUNTRY_AT)
    assert before.country == "" and after.country
    assert after.state == "" and after.country_alpha == 0
    assert after.marine == () and after.marine_blur == 0


def test_a_state_lights_over_its_faded_country_and_brings_its_neighbours() -> None:
    p = globe.find("California")
    early = globe.paths(p, c.GLOBE_STATE_AT - c.GLOBE_STATE_LEAD_S - 0.05)
    lead = globe.paths(p, c.GLOBE_STATE_AT - c.GLOBE_STATE_LEAD_S)
    lit = globe.paths(p, c.GLOBE_STATE_AT)
    assert lead.land.count("m ") > early.land.count("m "), "the country's state outlines did not appear"
    assert lead.state == "" and lit.state
    assert lit.country and lit.country_alpha == c.GLOBE_UNDER_STATE_ALPHA


def test_the_globe_lands_on_the_place_and_frames_it() -> None:
    """At the end of the spin and zoom the lit state sits in the middle of the globe, about
    GLOBE_VIEW_HALF_PX either side of its centre."""
    f = globe.paths(globe.find("California"), c.GLOBE_S)
    pts = np.concatenate(subpaths(f.state))
    dist = np.hypot(*(pts - c.TOON_FOCUS).T)
    assert np.hypot(*(pts.mean(0) - c.TOON_FOCUS)) <= 60
    assert 0.5 * c.GLOBE_VIEW_HALF_PX <= dist.max() <= c.GLOBE_VIEW_HALF_PX + 2


def test_the_ocean_highlight_starts_with_the_country_time() -> None:
    p = globe.find("South Pacific Ocean")
    assert globe.paths(p, c.GLOBE_COUNTRY_AT - 0.05).marine == ()
    lit = globe.paths(p, c.GLOBE_COUNTRY_AT)
    assert len(lit.marine) == c.GLOBE_MARINE_RINGS and lit.marine_blur > 0
    assert lit.country == "" and lit.state == ""


# ---------- spike rounds 8 to 10 ----------


@pytest.mark.parametrize("u", STEPS)
def test_globe_ocean_highlight_has_no_straight_cut_edge(u: float) -> None:
    """Owner, round 8: the South Pacific lit up as a flat-topped blob with a hard straight edge, since
    Natural Earth bounds an ocean with straight lines. Antarctica's pole seam drew a spoke from the
    pole. Neither a lit country nor an ocean cap has a straight run over 60 px."""
    country = globe.paths(globe.find("Antarctica"), u).country
    assert country and max(straight_runs(country)) <= 60, f"Antarctica: a straight edge at {u}"
    caps = globe.paths(globe.find("South Pacific Ocean"), u).marine
    assert any(caps), f"no highlight at {u}"
    for cap in caps:
        assert max(straight_runs(cap)) <= 60, f"a straight edge {max(straight_runs(cap)):.0f} px at {u}"


@pytest.mark.parametrize("u", (c.GLOBE_ZOOM_AT, c.GLOBE_S))
def test_ocean_highlight_fades_out_toward_its_edge(u: float) -> None:
    """Orchestrator, round 8: the highlight read as a flat stamped disc. It is strongest at the ocean's
    middle and fades to almost clear at its edge."""
    f = globe.paths(globe.find("South Pacific Ocean"), u)
    outer = subpaths(f.marine[-1])[0]
    cx, cy, rad = outer[:, 0].mean(), outer[:, 1].mean(), np.ptp(outer[:, 0]) / 2
    middle = opacity(cx, cy, f.marine)
    edge = [(cx + 0.9 * rad * math.cos(v), cy + 0.9 * rad * math.sin(v)) for v in np.linspace(0, 6, 8)]
    assert middle >= 0.45, f"the middle is faint: {middle:.2f}"
    assert max(opacity(x, y, f.marine) for x, y in edge) <= 0.5 * middle, "the highlight does not fade out"


@pytest.mark.parametrize("u", (c.GLOBE_ZOOM_AT, c.GLOBE_S))
def test_ocean_highlight_has_no_visible_steps(u: float) -> None:
    """Orchestrator, round 9 CI (run 47847569925): three blurred caps showed as a bullseye. Each cap
    adds little opacity, and the blur is at least the widest gap between caps on screen."""
    assert CAP_OPACITY <= 0.12
    f = globe.paths(globe.find("South Pacific Ocean"), u)
    radii = sorted(np.ptp(subpaths(cap)[0][:, 0]) / 2 for cap in f.marine)
    gap = max(b - a for a, b in zip([0.0, *radii], radii, strict=False))
    assert f.marine_blur >= gap, f"blur {f.marine_blur} under a {gap:.0f} px step at {u}"


@pytest.mark.parametrize("place", PLACES)
def test_ocean_zoom_keeps_a_coast_in_view(place: str) -> None:
    """Orchestrator, round 9 CI: at full zoom the South Pacific cap filled the whole window with no
    coast. In every frame some land shows inside the window (the globe's radius before the zoom)."""
    p = globe.find(place)
    for k in range(math.floor(c.GLOBE_S * c.FPS) + 1):
        pts = np.concatenate(subpaths(globe.paths(p, k / c.FPS).land))
        near = np.hypot(*(pts - c.TOON_FOCUS).T) < 0.95 * c.GLOBE_R0
        assert near.sum() >= 20, f"{place}: no coast in the window at {k / c.FPS:.2f}s"


def test_acceptance() -> None:
    """The three spike places resolve, light and zoom: an ocean fades, a state lands mid-globe."""
    for place in PLACES:
        f = globe.paths(globe.find(place), c.GLOBE_S)
        assert f.r > c.GLOBE_R0 and f.land
        assert f.marine or f.country

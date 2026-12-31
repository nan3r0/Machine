"""Locked tests of pipeline/visuals/board/globe.py (task p3i-globe): the globe turns to a place and
colours it, and nothing is ever added on it."""

import math

import numpy as np
import pytest

from pipeline import constants as c
from pipeline.visuals.board import globe
from pipeline.visuals.board.types import done_at
from pipeline.visuals.toon import globe as toon_globe
from pipeline.visuals.toon.types import ToonError
from tests.visuals.board.kit import LENGTHS, box_in, dense, inside, near, points, same

X, Y, R = 300.0, 900.0, 330.0
SHAKE = 3 * math.sqrt(2) * c.BOARD_WOBBLE_PX  # ink.wobble moves an added point at most 3 sigmas per axis
PLACES = ["Greece", "Texas", "Gulf of Mexico"]
ALLOWED = {c.BOARD_PALETTE["globe_sea"], c.BOARD_PALETTE["globe_land"], c.BOARD_ACCENT, c.BOARD_INK}


@pytest.mark.parametrize("place", PLACES)
@pytest.mark.parametrize("t", [0.1, 0.6, 2.0, 9.0])
def test_nothing_but_sea_land_place_and_rim(place: str, t: float) -> None:
    got = globe.globe(place, X, Y, R, t, 3.0)
    pts = points(got.marks)
    assert np.hypot(pts[:, 0] - X, pts[:, 1] - Y).max() <= R + SHAKE
    assert {m.rgb for m in got.marks} <= ALLOWED and got.letterings == ()
    assert all(m.kind == "fill" for m in got.marks if m.rgb in (c.BOARD_ACCENT, c.BOARD_PALETTE["globe_sea"]))
    assert all(m.kind != "body" for m in got.marks)
    reach = R + SHAKE
    assert inside(pts, got.box) and box_in(got.box, (X - reach, Y - reach, X + reach, Y + reach))
    assert len(pts) <= c.BOARD_POINTS_MAX


def _side(box: tuple[float, float, float, float]) -> float:
    return max(box[2] - box[0], box[3] - box[1])


def _zoom_start(length: float) -> float:
    """Where the map's zoom begins: BOARD_PLACE_ZOOM_S before the reveal's end on the reveal clock."""
    return done_at(length) * (1 - c.BOARD_PLACE_ZOOM_S / c.BOARD_REVEAL_S)


@pytest.mark.parametrize("place", PLACES)
@pytest.mark.parametrize("zoomed", [False, True])
def test_every_mark_is_the_sea_the_land_the_place_or_the_rim(place: str, zoomed: bool) -> None:
    """Once turned, the globe faces the place's target, so every drawn point, along its segments too,
    lies on the rim or on a world.json ring seen from there: no cross, pin, circle or arrow can hide.
    Coasts and fills are never wobbled, so they keep to their rings within the thinning step and 1 px
    (the rings are sampled every 2 px). Judged where the map's zoom starts and, once it has zoomed in
    on the place, at 9 s: there the rings are seen at k x R and moved so the place's box sits where the
    focus is, k from the focus over the unthinned place's box, with 0.03 x R more room for the error in
    k and the clipped edge along the rim left out."""
    p = toon_globe.find(place)
    raw = [toon_globe.project(ring, p.lon, p.lat, R, (X, Y)) for ring in toon_globe._rings(p.kind, p.name,
                                                                                         p.country)]
    every = np.concatenate(raw)
    box0 = (*every.min(axis=0), *every.max(axis=0))
    t, k, shift, extra = _zoom_start(3.0), 1.0, np.zeros(2), 0.0
    if zoomed:
        t, extra = 9.0, 0.03 * R
        focus = globe.globe(place, X, Y, R, t, 3.0).focus
        assert focus is not None
        k = _side(focus) / _side(box0)
        centre0 = np.array([(box0[0] + box0[2]) / 2, (box0[1] + box0[3]) / 2])
        centre1 = np.array([(focus[0] + focus[2]) / 2, (focus[1] + focus[3]) / 2])
        shift = centre1 - np.array([X, Y]) - k * (centre0 - np.array([X, Y]))
    coast_tol, place_tol = R / 110 + 1.0 + extra, R / 330 + 1.0 + extra

    def seen(rings: list[np.ndarray]) -> np.ndarray:
        return np.concatenate([dense(toon_globe.project(ring, p.lon, p.lat, k * R, (X, Y)) + shift)
                               for ring in rings])

    own = seen(toon_globe._rings(p.kind, p.name, p.country))
    land = np.concatenate([seen(toon_globe._land()), own])
    for m in globe.globe(place, X, Y, R, t, 3.0).marks:
        pts = np.concatenate([dense(path) for path in m.paths])
        rim = np.abs(np.hypot(pts[:, 0] - X, pts[:, 1] - Y) - R) <= SHAKE + extra
        if m.rgb == c.BOARD_PALETTE["globe_sea"]:
            assert rim.all(), place
        elif m.rgb == c.BOARD_ACCENT:
            assert near(pts, own, place_tol), place
        else:
            assert near(pts[~rim], land, coast_tol), (place, m.kind, m.rgb)


@pytest.mark.parametrize("place", ["Greece", "Texas"])
def test_a_country_is_coloured_over_the_coasts(place: str) -> None:
    """p3i-look-contracts: Greece's island coasts hid its red. A land place's accent fill is painted
    after the coasts (the first ink line; only the disc's outline may follow it)."""
    kinds = [(m.kind, m.rgb) for m in globe.globe(place, X, Y, R, 9.0, 3.0).marks]
    assert kinds.index(("fill", c.BOARD_ACCENT)) > kinds.index(("line", c.BOARD_INK))


def test_the_same_arguments_give_the_same_globe() -> None:
    one, two = (globe.globe("Texas", X, Y, R, 0.9, 3.0) for _ in range(2))
    assert same(one.marks, two.marks) and one.focus == two.focus


@pytest.mark.parametrize("place", PLACES)
@pytest.mark.parametrize("length", LENGTHS)
def test_it_turns_to_the_place_and_colours_it_by_done(place: str, length: float) -> None:
    got = globe.globe(place, X, Y, R, length + 2.0, length)
    assert got.done == pytest.approx(done_at(length))
    assert globe.globe(place, X, Y, R, 0.0, length).marks == ()
    early = globe.globe(place, X, Y, R, got.done * 0.5, length)
    assert not any(m.rgb == c.BOARD_ACCENT for m in early.marks)
    for t in (got.done, got.done + 1.0, 30.0):
        now = globe.globe(place, X, Y, R, t, length)
        red = points(m for m in now.marks if m.rgb == c.BOARD_ACCENT)
        assert len(red) and now.focus is not None
        x0, y0, x1, y1 = now.focus
        assert (x0, y0) == pytest.approx(tuple(red.min(axis=0)))
        assert (x1, y1) == pytest.approx(tuple(red.max(axis=0)))
        assert x0 <= X <= x1 and y0 <= Y <= y1  # the place faces the camera


@pytest.mark.parametrize("place", ["Greece", "Delhi", "Texas", "Gulf of Mexico"])
def test_the_map_zooms_in_on_the_place_by_done(place: str) -> None:
    """p3i-look-contracts, ruling (a): Greece read as a black smudge and the camera had no time to zoom
    15x, so the globe's own map zooms in on the place until it is BOARD_PLACE_MIN_PX across at camera
    zoom 1. p3i-look-land: a zoom after `done` left Greece 19 px in the critic frame, so the zoom takes
    the last BOARD_PLACE_ZOOM_S of the reveal and is over by `done`. It never shrinks a place, its box
    ends centred in the disc, and it stays inside the disc. Every place here starts under the target
    size, so every one is moved."""
    done = done_at(3.0)
    first = globe.globe(place, X, Y, R, _zoom_start(3.0) + 1e-3, 3.0).focus
    assert first is not None
    for t in (done, 30.0):
        now = globe.globe(place, X, Y, R, t, 3.0)
        assert now.focus is not None
        assert _side(now.focus) >= max(c.BOARD_PLACE_MIN_PX, _side(first) - 1.0), (place, t)
        assert box_in(now.focus, (X - R, Y - R, X + R, Y + R)), (place, t)
        centre = ((now.focus[0] + now.focus[2]) / 2, (now.focus[1] + now.focus[3]) / 2)
        assert centre == pytest.approx((X, Y), abs=R / 330 + 1.0), (place, t)  # moved to the disc's centre
        assert len(points(now.marks)) <= c.BOARD_POINTS_MAX


def test_the_radius_never_changes() -> None:
    for t in (0.2, 0.8, 5.0):
        rim = points(globe.globe("Greece", X, Y, R, t, 3.0).marks)
        assert np.hypot(rim[:, 0] - X, rim[:, 1] - Y).max() == pytest.approx(R, abs=SHAKE + 1.0)


@pytest.mark.parametrize("r", [60.0, 1500.0])
def test_any_radius_keeps_the_point_budget(r: float) -> None:
    """A globe turned to Pskov shows the most coast of any world.json place; the coasts thin with the
    radius."""
    for t in (0.6, 3.0):
        assert len(points(globe.globe("Pskov", X, Y, r, t, 3.0).marks)) <= c.BOARD_POINTS_MAX


def test_the_smallest_place_is_still_coloured() -> None:
    """Delhi is the smallest place in world.json: its rings are never thinned away."""
    got = globe.globe("Delhi", X, Y, R, 3.0, 3.0)
    assert len(points(m for m in got.marks if m.rgb == c.BOARD_ACCENT)) >= 3 and got.focus is not None


def test_world_json_names_only() -> None:
    with pytest.raises(ToonError, match="Atlantis"):
        globe.globe("Atlantis", X, Y, R, 1.0, 2.0)
    assert globe.globe(" greece ", X, Y, R, 2.0, 2.0).focus is not None


def test_acceptance() -> None:
    """In a one second beat the globe has turned to Greece and coloured it by the critic's frame, with
    only sea, land, the place and the rim on it."""
    got = globe.globe("Greece", X, Y, R, c.CRITIC_FRAME_AT, 1.0)
    assert got.done <= c.CRITIC_FRAME_AT and got.focus is not None
    assert {m.rgb for m in got.marks} <= ALLOWED
    assert any(m.rgb == c.BOARD_ACCENT for m in got.marks)

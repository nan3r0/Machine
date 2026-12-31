"""Locked tests of pipeline/visuals/board/scenery (task p3i-scenery): the sets, read as points."""

import json

import numpy as np
import pytest

from pipeline import constants as c
from pipeline.schema import Script
from pipeline.visuals import toon
from pipeline.visuals.board import layout, scenery
from pipeline.visuals.board.camera import view_at
from pipeline.visuals.board.scenery import PRINTABLE, SETS, Scenery, SetName, kit
from pipeline.visuals.board.scenery.kit import EDGE
from pipeline.visuals.board.types import Box, Mark, done_at, judged_at, screen
from pipeline.visuals.toon.types import ToonError
from tests.visuals.board import plans
from tests.visuals.board.kit import COLOURS, LENGTHS, box_in, enters, in_ring, inside, overlap, points, same
from tests.visuals.board.test_layout import DRAWINGS

STATION_W, SET_H = 1080.0, 1500.0


def area(stations: int) -> Box:
    return (-500.0, 2000.0, -500.0 + stations * STATION_W, 2000.0 + SET_H)


def flat(s: Scenery) -> list[Mark]:
    return [m for depth in s.depths for m in depth]


def draw(name: SetName, stations: int = 1, t: float = 9.0, length: float = 3.0, seed: int = 0,
         print_name: bool = False) -> Scenery:
    return scenery.scenery(name, area(stations), stations, t, length, seed, print_name)


def test_the_closed_lists() -> None:
    assert set(SETS) == {"sea", "seabed", "land", "ice", "street", "room", "sky"}
    assert PRINTABLE == set(SETS) - {"sky"}


@pytest.mark.parametrize("name", SETS)
@pytest.mark.parametrize("stations", [1, 3])
def test_a_set_has_depth_detail_and_its_box(name: SetName, stations: int) -> None:
    got = draw(name, stations)
    marks = flat(got)
    assert len(got.depths) >= c.BOARD_SET_DEPTHS and all(got.depths)
    colours = {m.rgb for m in marks}
    assert colours <= COLOURS and len(colours) >= c.BOARD_SET_COLOURS
    pts = points(marks)
    assert inside(pts, area(stations)) and inside(pts, got.box) and box_in(got.box, area(stations))
    assert len(pts) <= c.BOARD_POINTS_MAX
    assert area(stations)[1] < got.ground <= area(stations)[3]


@pytest.mark.parametrize("name", SETS)
@pytest.mark.parametrize("stations", [1, 2, 3])
def test_each_station_keeps_its_middle_free(name: SetName, stations: int) -> None:
    x0, y0, _, y1 = area(stations)
    for t in (0.5, 2.0, 9.0, 9.5, 30.0):
        got = draw(name, stations, t)
        assert len(got.free) == stations
        for i, free in enumerate(got.free):
            column: Box = (x0 + i * STATION_W, y0, x0 + (i + 1) * STATION_W, y1)
            assert box_in(free, column)
            assert free[2] - free[0] >= c.BOARD_FREE_SHARE * STATION_W - 1e-6
            assert free[3] - free[1] >= c.BOARD_FREE_SHARE * SET_H - 1e-6
            crossing = [m for m in flat(got) if m.kind != "fill" for p in m.paths if enters(p, free)]
            assert not crossing, (name, t, i)


@pytest.mark.parametrize("name", SETS)
def test_something_moves_in_every_second(name: SetName) -> None:
    for start in (1.0, 2.0, 3.0, 6.5, 20.0):
        frames = [points(flat(draw(name, t=start + k * 0.25))) for k in range(5)]
        pairs = zip(frames, frames[1:], strict=False)
        assert any(a.shape != b.shape or not np.array_equal(a, b) for a, b in pairs)


@pytest.mark.parametrize("name", SETS)
@pytest.mark.parametrize("length", LENGTHS)
def test_a_set_is_drawn_on_and_then_whole(name: SetName, length: float) -> None:
    got = draw(name, t=length, length=length)
    assert got.done == pytest.approx(done_at(length))
    assert flat(draw(name, t=0.0, length=length)) == []
    assert not draw(name, t=-0.5, length=length).depths or flat(draw(name, t=-0.5, length=length)) == []
    whole = [len(d) for d in draw(name, t=got.done, length=length).depths]
    assert whole == [len(d) for d in draw(name, t=got.done + 7.0, length=length).depths]


@pytest.mark.parametrize("name", SETS)
def test_the_same_arguments_give_the_same_set(name: SetName) -> None:
    assert same(flat(draw(name)), flat(draw(name)))
    assert not same(flat(draw(name, seed=1)), flat(draw(name, seed=2)))


OUTDOOR: tuple[SetName, ...] = ("sea", "sky", "land", "ice", "street")


def top_fill(marks: list[Mark], x: float, y: float) -> Mark | None:
    """The last-drawn fill over the point, the one seen there."""
    over = [m for m in marks if m.kind == "fill" and in_ring(x, y, m.paths)]
    return over[-1] if over else None


def sky_of(s: Scenery) -> Mark:
    return next(m for m in s.depths[0] if m.kind == "fill")


@pytest.mark.parametrize("name", OUTDOOR)
@pytest.mark.parametrize("stations", [1, 3])
@pytest.mark.parametrize("seed", [0, 1])
def test_an_outdoor_subject_has_sky_behind_it(name: SetName, stations: int, seed: int) -> None:
    """The first render's land set filled a close view with a flat green ridge. p3i-look-land: sky at
    the free box's top middle alone was not enough, since a resting view can start 52 px under the
    free box's top; every point of its upper half, EDGE px inside its sides and top, and of its middle
    column down to its bottom (behind a standing figure) shows the sky."""
    got = draw(name, stations, seed=seed)
    marks, sky = flat(got), sky_of(got)
    for x0, y0, x1, y1 in got.free:
        for x in np.arange(x0 + EDGE, x1 - EDGE + 1e-6, 30.0):
            for y in np.arange(y0 + EDGE, (y0 + y1) / 2 + 1e-6, 30.0):
                assert top_fill(marks, float(x), float(y)) is sky, (name, float(x), float(y))
        for y in np.arange(y0 + EDGE, y1 + 1e-6, 30.0):
            assert top_fill(marks, (x0 + x1) / 2, float(y)) is sky, (name, "middle", float(y))


LAND_BEAT = 12  # antikythera's figure alone on the land set: the render's flat green frame at 60 s


@pytest.mark.parametrize("name", OUTDOOR)
def test_a_resting_view_of_an_outdoor_set_has_sky_at_its_top(name: SetName) -> None:
    """p3i-look-land: antikythera's beat 12 rested at zoom 1.55 with the top of the frame 52 px under
    its free box's top, below the ridges' valleys, so the frame was flat green above the ground.
    Built through layout with that beat's set swapped for each outdoor set: at its critic frame the top
    of the screen lies above the free box's vertical middle, across the free box every point EDGE px
    under the top of the screen (or of the free box, when the screen's top is above it) shows sky, and
    so does every point EDGE px left and right of the figure, from there down to its middle."""
    data = json.loads(plans.ANTIKYTHERA.read_text(encoding="utf-8"))
    data["board"]["beats"][LAND_BEAT]["scenery"] = name
    script = Script.model_validate_json(json.dumps(data))
    dry, duration = toon.dry_timings(script)
    scene = layout.layout(script, dry, DRAWINGS, duration)
    at = judged_at(scene, LAND_BEAT)
    top = screen(view_at(scene.keys, at))[1]
    station = scene.stations[LAND_BEAT]
    st = next(th for th in scene.things if th.kind == "scenery" and box_in(station, th.station))
    p = kit.plan(st.station, round((st.station[2] - st.station[0]) / c.WIDTH))
    x0, y0, x1, y1 = p.free[round((station[0] - st.station[0]) / c.WIDTH)]
    assert top < (y0 + y1) / 2, (name, top)
    marks = list(st.draw(at).marks)
    sky = next(m for m in marks if m.kind == "fill")
    y = max(top, y0) + EDGE
    for x in np.arange(x0 + EDGE, x1 - EDGE + 1e-6, 20.0):
        assert top_fill(marks, float(x), y) is sky, (name, float(x), y)
    fig = next(th for th in scene.things if th.beat == LAND_BEAT and th.kind == "figure").draw(at).box
    for x in (fig[0] - EDGE, fig[2] + EDGE):
        for fy in np.arange(y, (fig[1] + fig[3]) / 2 + 1e-6, 20.0):
            assert top_fill(marks, x, float(fy)) is sky, (name, "beside the figure", x, float(fy))


@pytest.mark.parametrize("name", [n for n in SETS if n != "sky"])
@pytest.mark.parametrize("stations", [1, 3])
@pytest.mark.parametrize("seed", [0, 1])
def test_no_sky_shows_under_the_ground_line(name: SetName, stations: int, seed: int) -> None:
    """The first render showed a sliver of sky under the figure's feet on the land set."""
    got = draw(name, stations, seed=seed)
    marks, sky = flat(got), sky_of(got)
    for x in np.arange(got.box[0] + EDGE, got.box[2] - EDGE + 1e-6, 20.0):
        assert top_fill(marks, float(x), got.ground + 3) is not sky, (name, float(x))


@pytest.mark.parametrize("name", SETS)
@pytest.mark.parametrize("stations", [1, 3])
@pytest.mark.parametrize("seed", [0, 1])
def test_neighbouring_sets_meet_without_a_seam(name: SetName, stations: int, seed: int) -> None:
    """The first render's glide from one set to the next showed a gap in the floor line at the seam."""
    got = draw(name, stations, seed=seed)
    marks = flat(got)
    x0, y0, x1, y1 = got.box
    rim = [(x, y) for x in (x0 + 0.5, x1 - 0.5) for y in np.arange(y0 + 0.5, y1, 20.0)]
    rim += [(x, y) for y in (y0 + 0.5, y1 - 0.5) for x in np.arange(x0 + 0.5, x1, 20.0)]
    bare = [(float(x), float(y)) for x, y in rim if top_fill(marks, float(x), float(y)) is None]
    assert not bare, (name, bare[:3])
    if name == "sky":
        return

    def at_ground(e: np.ndarray, edge: float) -> bool:
        return x0 <= e[0] <= x1 and abs(e[0] - edge) <= 1.0 and abs(e[1] - got.ground) <= 1.0

    for t in (9.0, 9.5, 20.0):
        paths = [p for m in flat(draw(name, stations, t=t, seed=seed)) if m.kind == "line" for p in m.paths]
        ends = [(p[0], p[-1]) for p in paths] + [(p[-1], p[0]) for p in paths]
        assert any(at_ground(a, x0) and at_ground(b, x1) for a, b in ends), (name, t)


def covers(m: Mark, corners: list[tuple[float, float]]) -> bool:
    """Whether a fill covers any of the corners."""
    return m.kind == "fill" and any(in_ring(x, y, m.paths) for x, y in corners)


@pytest.mark.parametrize("name", sorted(PRINTABLE))
def test_the_name_stands_on_a_surface_of_the_set(name: SetName) -> None:
    """The surface under the name is drawn the same without the name, so it belongs to the set and is no
    sign added to carry it, and in that set nothing is drawn over it."""
    got = draw(name, 2, print_name=True)
    assert [lt.text for lt in got.letterings] == list(c.CHANNEL_PRINT)
    assert len({lt.size for lt in got.letterings}) == 1 and got.letterings[0].size > 0
    marks = flat(got)
    plain = draw(name, 2)
    bare = flat(plain)
    assert plain.letterings == ()
    for lt in got.letterings:
        assert box_in(lt.box, lt.frame) and box_in(lt.frame, got.box)
        assert not any(overlap(lt.frame, free) for free in got.free)
        x0, y0, x1, y1 = lt.box
        corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), ((x0 + x1) / 2, (y0 + y1) / 2)]
        under = [i for i, m in enumerate(marks) if m.kind == "fill"
                 and all(in_ring(x, y, m.paths) for x, y in corners)]
        assert under, (name, lt.text)  # lettered on a filled surface
        assert not any(covers(m, corners) for m in marks[under[-1] + 1 :]), (name, lt.text)
        same_in_bare = [j for j, m in enumerate(bare) if same([marks[under[-1]]], [m])]
        assert same_in_bare, (name, lt.text)  # the set has that surface without the name
        over = bare[same_in_bare[-1] + 1 :]
        assert not any(covers(m, corners) for m in over), (name, lt.text)
        assert not any(enters(p, lt.box) for m in over if m.kind != "fill" for p in m.paths), (name, lt.text)


def test_the_sky_has_no_surface_for_the_name() -> None:
    with pytest.raises(ToonError):
        draw("sky", print_name=True)


@pytest.mark.parametrize("bad", [{"name": "moon"}, {"stations": 0}])
def test_a_bad_set_is_refused(bad: dict[str, object]) -> None:
    args: dict[str, object] = {"name": "sea", "stations": 1} | bad
    with pytest.raises(ToonError):
        scenery.scenery(args["name"], area(1), args["stations"], 1.0, 2.0)  # type: ignore[arg-type]


def test_acceptance() -> None:
    """The seabed over three stations: three depths or more, moving, every station's middle free, and
    the name on a large surface when asked."""
    got = draw("seabed", 3, t=5.0, length=4.0, print_name=True)
    assert len(got.depths) >= c.BOARD_SET_DEPTHS and len(got.free) == 3
    assert [lt.text for lt in got.letterings] == list(c.CHANNEL_PRINT)
    assert not same(flat(got), flat(draw("seabed", 3, t=5.4, length=4.0, print_name=True)))
    for free in got.free:
        assert not any(enters(p, free) for m in flat(got) if m.kind != "fill" for p in m.paths)

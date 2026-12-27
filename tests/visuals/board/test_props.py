"""Locked tests of pipeline/visuals/board/props.py (task p3i-props): the self-drawing calendar, counted
copies and the lettered number, read as points and letterings."""

import numpy as np
import pytest

from pipeline import constants as c
from pipeline.script import validate
from pipeline.visuals.board import ink, props
from pipeline.visuals.board.types import Box, Drawn, Mark, done_at
from pipeline.visuals.toon.types import ToonError
from tests.visuals.board.kit import COLOURS, LENGTHS, box_in, grows, inked, inside, overlap, points, same

W = 340.0
SHAKE = 3 * np.sqrt(2) * c.BOARD_WOBBLE_PX  # ink.wobble moves an added point at most 3 sigmas per axis


def page(x: float = 0.0, y: float = 0.0, w: float = W) -> Box:
    h = c.BOARD_CAL_ASPECT * w
    return (x - w / 2, y - h / 2, x + w / 2, y + h / 2)


def widest(labels: list[str]) -> str:
    return max(labels, key=lambda s: ink.text_width(s, 1.0))


def _labels() -> list[str]:
    """The widest label of each form validate.timeline_years gives over the whole year range."""
    low, high = c.SHOT_YEAR_RANGE
    bc = widest([f"{n} BC" for n in range(1, -low + 1)])
    ad = widest([f"AD {n}" for n in range(1, high + 1)])
    plain = widest([str(n) for n in range(c.TOON_YEAR_RANGE[0], high + 1)])
    return [bc, ad, plain]


WIDEST = _labels()
DATES = [[label] for label in WIDEST] + [
    [y.label for y in validate.timeline_years("205 BC", "87 BC")],
    [y.label for y in validate.timeline_years(WIDEST[0], "2100")],
    [y.label for y in validate.timeline_years("1901")],
]


@pytest.mark.parametrize("dates", DATES, ids=" / ".join)
def test_every_year_fits_inside_the_page(dates: list[str]) -> None:
    got = props.calendar(dates, 100.0, 200.0, W, 5.0, 3.0)
    sheet = page(100.0, 200.0)
    assert [lt.text for lt in got.letterings] == dates
    for lt in got.letterings:
        assert box_in(lt.box, lt.frame) and box_in(lt.frame, sheet)
        assert lt.box[2] - lt.box[0] >= ink.text_width(lt.text, lt.size) - 1e-6
        assert lt.box[3] - lt.box[1] >= lt.size - 1e-6
        assert lt.size >= c.BOARD_CAL_TEXT_MIN * (sheet[3] - sheet[1])
    if len(got.letterings) == 2:
        one, two = got.letterings
        assert not overlap(one.box, two.box) and one.box[1] < two.box[1]
    assert inside(points(got.marks), got.box) and box_in(sheet, got.box)
    x0, _, x1, y1 = got.letterings[0].frame
    y0 = got.letterings[0].box[1]  # the rings may hang over the page above the first date
    pts = points(m for m in got.marks if m.kind != "fill")
    on_page = pts[(pts[:, 0] > x0 + SHAKE) & (pts[:, 0] < x1 - SHAKE)
                  & (pts[:, 1] > y0) & (pts[:, 1] < y1 - SHAKE)]
    lettered = np.zeros(len(on_page), bool)
    for lt in got.letterings:
        bx0, by0, bx1, by1 = lt.box
        lettered |= ((on_page[:, 0] >= bx0 - SHAKE) & (on_page[:, 0] <= bx1 + SHAKE)
                     & (on_page[:, 1] >= by0 - SHAKE) & (on_page[:, 1] <= by1 + SHAKE))
    assert lettered.all()  # every stroke on the page is a date's, inside its box


def test_the_band_is_red_and_the_page_white() -> None:
    marks = props.calendar(["1901"], 0.0, 0.0, W, 5.0, 3.0).marks
    fills = {m.rgb for m in marks if m.kind == "fill"}
    assert c.BOARD_ACCENT in fills and c.BOARD_PALETTE["white"] in fills
    assert {m.rgb for m in marks} <= COLOURS | {c.BOARD_ACCENT}
    assert all(m.rgb != c.BOARD_ACCENT for m in marks if m.kind != "fill")


@pytest.mark.parametrize("length", LENGTHS)
def test_the_calendar_draws_itself_and_never_flips(length: float) -> None:
    def at(t: float) -> Drawn:
        return props.calendar(["205 BC", "87 BC"], 0.0, 0.0, W, t, length)

    done = at(length).done
    assert done == pytest.approx(done_at(length))
    assert at(0.0).marks == () and at(-1.0).marks == ()
    steps = [done * k / 10 for k in range(1, 11)]
    for early, late in zip(steps, steps[1:], strict=False):
        assert inked(at(early).marks) <= inked(at(late).marks) + 1e-6
        assert grows(at(early).marks, at(late).marks), (early, late)
    assert inked(at(done * 0.5).marks) < inked(at(done).marks)
    for later in (done + 0.5, length, 30.0):
        assert same(at(done).marks, at(later).marks)


@pytest.mark.parametrize("dates", [[], ["1", "2", "3"]])
def test_a_calendar_holds_one_or_two_dates(dates: list[str]) -> None:
    with pytest.raises(ToonError):
        props.calendar(dates, 0.0, 0.0, W, 1.0, 2.0)


def gear() -> tuple[list[Mark], Box]:
    """A small toothed wheel round (0, 0): a fill and its ink line."""
    a = np.linspace(0, 2 * np.pi, 41)
    r = np.where(np.arange(41) % 4 < 2, 50.0, 40.0)
    ring = np.c_[r * np.cos(a), r * np.sin(a)]
    return [Mark("fill", (ring,), c.BOARD_PALETTE["bronze"]), Mark("line", (ring,), c.BOARD_INK, 5.0)], \
        (-50.0, -50.0, 50.0, 50.0)


def groups(marks: tuple[Mark, ...], k: int) -> list[tuple[Mark, ...]]:
    return [marks[i : i + k] for i in range(0, len(marks), k)]


@pytest.mark.parametrize("n", [1, 2, 7, 35, c.SHOT_MANY_MAX])
def test_the_count_drawn_is_the_count_stated(n: int) -> None:
    cell, cell_box = gear()
    area: Box = (0.0, 0.0, 900.0, 700.0)
    got = props.copies(cell, cell_box, n, area, 9.0, 3.0)
    assert len(got.marks) == n * len(cell)
    boxes: list[Box] = []
    scales = set()
    for copy in groups(got.marks, len(cell)):
        fill = copy[0].paths[0]
        scale = (fill[:, 0].max() - fill[:, 0].min()) / 100.0
        middle = fill[0] - cell[0].paths[0][0] * scale
        scales.add(round(float(scale), 6))
        for mine, theirs in zip(copy, cell, strict=True):
            assert mine.rgb == theirs.rgb and mine.kind == theirs.kind
            assert np.allclose(mine.paths[0], theirs.paths[0] * scale + middle)
        half = 50 * scale
        boxes.append((middle[0] - half, middle[1] - half, middle[0] + half, middle[1] + half))
    tightest = max(min(900.0 / (k * 100.0), 700.0 / (-(-n // k) * 100.0)) for k in range(1, n + 1))
    assert len(scales) == 1 and min(scales) >= 0.5 * tightest  # as large as fits, gaps allowed
    assert all(box_in(b, area) for b in boxes)
    assert same(got.marks, props.copies(cell, cell_box, n, area, 9.0, 3.0).marks)
    assert not any(overlap(a, b) for i, a in enumerate(boxes) for b in boxes[i + 1 :])
    assert inside(points(got.marks), got.box)


@pytest.mark.parametrize("n", [0, -3, c.SHOT_MANY_MAX + 1])
def test_a_count_out_of_range_is_refused(n: int) -> None:
    cell, cell_box = gear()
    with pytest.raises(ToonError):
        props.copies(cell, cell_box, n, (0.0, 0.0, 900.0, 700.0), 1.0, 2.0)


def test_copies_too_dense_to_paint_are_refused() -> None:
    a = np.linspace(0, 2 * np.pi, c.BOARD_POINTS_MAX // 20)
    ring = np.c_[50 * np.cos(a), 50 * np.sin(a)]
    cell = [Mark("line", (ring,), c.BOARD_INK, 3.0)]
    with pytest.raises(ToonError, match=r"\d"):
        props.copies(cell, (-50.0, -50.0, 50.0, 50.0), c.SHOT_MANY_MAX, (0.0, 0.0, 900.0, 700.0), 1.0, 2.0)


@pytest.mark.parametrize("length", LENGTHS)
def test_copies_are_drawn_one_after_the_other(length: float) -> None:
    cell, cell_box = gear()
    got = props.copies(cell, cell_box, 12, (0.0, 0.0, 900.0, 700.0), length, length)
    assert got.done == pytest.approx(done_at(length))
    early = props.copies(cell, cell_box, 12, (0.0, 0.0, 900.0, 700.0), got.done * 0.3, length)
    assert 0 < inked(early.marks) < 0.6 * inked(got.marks)
    assert props.copies(cell, cell_box, 12, (0.0, 0.0, 900.0, 700.0), 0.0, length).marks == ()


@pytest.mark.parametrize("text", ["35", "1,200", "99%"])
def test_a_number_is_lettered_in_red(text: str) -> None:
    got = props.numeral(text, 50.0, 60.0, 120.0, 9.0, 3.0)
    [lt] = got.letterings
    assert lt.text == text and lt.size == 120.0
    assert lt.box[2] - lt.box[0] == pytest.approx(ink.text_width(text, 120.0), abs=1e-6)
    assert box_in(lt.box, lt.frame) and inside(points(got.marks), lt.box, slack=3 * c.BOARD_WOBBLE_PX)
    assert {m.rgb for m in got.marks} == {c.BOARD_ACCENT}
    half = props.numeral(text, 50.0, 60.0, 120.0, got.done * 0.5, 3.0)
    assert grows(half.marks, got.marks) and inked(half.marks) < inked(got.marks)


def test_acceptance() -> None:
    """Two BC dates sit on two rows inside the page, 35 gears are 35 gears, all drawn by the critic's
    frame of a one second beat."""
    cal = props.calendar(["205 BC", "87 BC"], 0.0, 0.0, W, 0.7, 1.0)
    assert len(cal.letterings) == 2 and all(box_in(lt.box, page()) for lt in cal.letterings)
    assert cal.done <= c.CRITIC_FRAME_AT
    cell, cell_box = gear()
    gears = props.copies(cell, cell_box, 35, (-400.0, -300.0, 400.0, 300.0), 0.7, 1.0)
    assert len(gears.marks) == 35 * len(cell) and gears.done <= c.CRITIC_FRAME_AT

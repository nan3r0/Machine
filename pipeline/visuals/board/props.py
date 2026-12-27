"""Dates and numbers on the whiteboard (Phase 3i, task p3i-props; port of `calendar` and `gears` of
spike/toon/b9/sample.py on branch spike/b9-sample): a wall calendar that draws itself, counted copies of
any drawing, and a number lettered in the accent. Drawn with ink.py only. Contract: signatures and
docstrings are the Architect's.
"""

import math
from collections.abc import Iterable, Sequence

import numpy as np

from pipeline import constants as c
from pipeline.visuals.board import ink
from pipeline.visuals.board.types import Box, Drawn, Lettering, Mark, Points, done_at, reveal
from pipeline.visuals.toon.types import ToonError

# Drawing data, in shares of the page's width or height or of a letter's size (the spike's 340 x 300 page).
CAL_BAND = 0.22  # the red band's height, of the page's height
CAL_RING_X, CAL_RING_UP, CAL_RING_DOWN = 0.235, 0.093, 0.08  # a ring's x, of width; its reach, of height
CAL_MARGIN, CAL_TEXT_MAX = 0.06, 0.26  # a date's side margin and its tallest letters, of the width
CAL_EDGE_PEN, CAL_RING_PEN = 8 / 340, 12 / 340  # of the width
DATE_PEN, NUMBER_PEN = 0.115, 0.075  # a letter's stroke, of its size
EDGE_AMP, LETTER_AMP = 1.0, 1.2  # the shake of a page edge and of lettering, px
COPY_GAP = 0.15  # the gap round a copy in its grid cell, of the copy's size

_Step = tuple[Mark | None, Mark]  # a fill that shows once its line is whole, and the line the pen draws


def _share(t: float, length: float) -> float:
    """How much of the pen's work is done at `t`: 0 to 1, and 1 as soon as the reveal is over."""
    share = reveal(t, length) / c.BOARD_REVEAL_S
    return 1.0 if share > 1 - 1e-9 else max(share, 0.0)


def _size(paths: Iterable[Points]) -> float:
    return sum(float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum()) for p in paths)


def _bounds(marks: Iterable[Mark]) -> Box:
    pts = np.concatenate([p for m in marks for p in m.paths])
    return (float(pts[:, 0].min()), float(pts[:, 1].min()), float(pts[:, 0].max()), float(pts[:, 1].max()))


def _hand(strokes: Sequence[Points], seed: int, amp: float) -> tuple[Points, ...]:
    return tuple(ink.wobble(s, seed + i, amp) for i, s in enumerate(strokes))


def _rect(box: Box) -> Points:
    x0, y0, x1, y1 = box
    return np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)], np.float64)


def _pen(steps: Sequence[_Step], share: float) -> list[Mark]:
    """The steps after the pen has used `share` of their total length, one line after the other."""
    sizes = [_size(line.paths) for _, line in steps]
    left = share * sum(sizes)
    marks: list[Mark] = []
    for (under, line), size in zip(steps, sizes, strict=True):
        taken = 1.0 if share >= 1 else min(max(left / size, 0.0), 1.0)
        if under and taken >= 1:
            marks.append(under)
        marks += ink.draw_on(line.paths, taken, line.rgb, line.width)
        left -= size
    return marks


def calendar(dates: Sequence[str], x: float, y: float, w: float, t: float, length: float) -> Drawn:
    """A wall calendar, page centred on (x, y), `w` wide and BOARD_CAL_ASPECT x `w` high. In order the pen
    draws the page's outline, the BOARD_ACCENT band across its top, the two rings over the band, then
    each date (a label of validate.timeline_years, such as "205 BC", "AD 50", "1911") lettered in
    BOARD_INK on its own row under the band, centred, at ink.fit_size within the page's margins and at
    least BOARD_CAL_TEXT_MIN of the page's height. The page is filled white (BOARD_PALETTE) under the
    lines. It never flips: from `done` its marks stay exactly the same, and a line being drawn only grows
    (its points at an earlier t are the first points at a later one, the cut end aside). One Lettering a
    date, its frame the page under the band, its box holding the date's strokes: from the first date's
    top down the page carries no other line (the rings may hang over the page above it). Raises
    ToonError for no dates or more than two."""
    if len(dates) not in (1, 2):
        raise ToonError(f"a calendar holds one or two dates, got {len(dates)}")
    if w <= 0:
        raise ToonError(f"a calendar needs a positive width, got {w}")
    share = _share(t, length)
    h = c.BOARD_CAL_ASPECT * w
    page: Box = (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
    band: Box = (page[0], page[1], page[2], page[1] + CAL_BAND * h)
    frame: Box = (page[0], band[3], page[2], page[3])
    size = min(ink.fit_size(d, w * (1 - 2 * CAL_MARGIN), CAL_TEXT_MAX * w) for d in dates)
    if size < c.BOARD_CAL_TEXT_MIN * h:
        raise ToonError(f"{list(dates)} do not fit a calendar page {w:g} wide at a readable size")
    ring_xs = (x - CAL_RING_X * w, x + CAL_RING_X * w)
    rings = [np.array([(rx, page[1] - CAL_RING_UP * h), (rx, page[1] + CAL_RING_DOWN * h)], np.float64)
             for rx in ring_xs]
    steps: list[_Step] = [
        (Mark("fill", (_rect(page)[:-1],), c.BOARD_PALETTE["white"]),
         Mark("line", _hand([_rect(page)], 0, EDGE_AMP), c.BOARD_INK, CAL_EDGE_PEN * w)),
        (Mark("fill", (_rect(band)[:-1],), c.BOARD_ACCENT),
         Mark("line", _hand([_rect(band)], 1, EDGE_AMP), c.BOARD_INK, CAL_EDGE_PEN * w)),
        (None, Mark("line", _hand(rings, 2, 0.0), c.BOARD_INK, CAL_RING_PEN * w)),
    ]
    letterings: list[Lettering] = []
    row = (frame[3] - frame[1]) / len(dates)
    for k, date in enumerate(dates):
        mid = frame[1] + (k + 0.5) * row
        half = ink.text_width(date, size) / 2
        letterings.append(Lettering(date, (x - half, mid - size / 2, x + half, mid + size / 2), size, frame))
        steps.append((None, Mark("line", _hand(ink.letters(date, x, mid, size), 10 * (k + 1), LETTER_AMP),
                                 c.BOARD_INK, DATE_PEN * size)))
    return Drawn(tuple(_pen(steps, share)), _bounds(_pen(steps, 1.0)), done_at(length), tuple(letterings))


def copies(cell: Sequence[Mark], cell_box: Box, count: int, area: Box, t: float, length: float) -> Drawn:
    """`count` copies of the finished drawing `cell` (its points inside `cell_box`) in a grid inside
    `area`, all at one scale, as large as fits (at least half the scale of the tightest grid), no two
    copies' boxes overlapping. Drawn on one copy after
    the other in reading order, each copy's lines by the pen and its fills from BOARD_TINT_SHARE of its
    share; from `done` the marks are the copies in order, each exactly `cell` scaled about the origin and
    moved (ink.place), so len(marks) == count x len(cell). Raises ToonError for a count under 1 or over
    SHOT_MANY_MAX, or when the copies hold over BOARD_POINTS_MAX points: such a count is shown with
    `numeral` instead."""
    share = _share(t, length)
    if not 1 <= count <= c.SHOT_MANY_MAX:
        raise ToonError(f"{count} copies are not drawn: 1 to {c.SHOT_MANY_MAX} are")
    points = count * sum(len(p) for m in cell for p in m.paths)
    if points > c.BOARD_POINTS_MAX:
        raise ToonError(f"{count} copies hold {points} points, over {c.BOARD_POINTS_MAX}: letter the number")
    cw, ch = cell_box[2] - cell_box[0], cell_box[3] - cell_box[1]
    aw, ah = area[2] - area[0], area[3] - area[1]
    if not cell or min(cw, ch, aw, ah) <= 0:
        raise ToonError("copies need a drawing and a box with room in it")
    pw, ph = cw * (1 + COPY_GAP), ch * (1 + COPY_GAP)

    def fit(cols: int) -> float:
        return min(aw / (cols * pw), ah / (math.ceil(count / cols) * ph))

    cols = max(range(1, count + 1), key=fit)
    rows, scale = math.ceil(count / cols), fit(cols)
    mid = ((cell_box[0] + cell_box[2]) / 2, (cell_box[1] + cell_box[3]) / 2)
    placed: list[list[Mark]] = []
    for i in range(count):
        row, col = divmod(i, cols)
        in_row = min(cols, count - row * cols)
        cx = (area[0] + area[2]) / 2 + (col - (in_row - 1) / 2) * pw * scale
        cy = (area[1] + area[3]) / 2 + (row - (rows - 1) / 2) * ph * scale
        placed.append(ink.place(cell, cx - mid[0] * scale, cy - mid[1] * scale, scale))
    marks: list[Mark] = []
    for i, copy in enumerate(placed):
        mine = 1.0 if share >= 1 else min(max(share * count - i, 0.0), 1.0)
        if mine <= 0:
            break
        for m in copy:
            if m.kind != "fill":
                marks += ink.draw_on(m.paths, mine, m.rgb, m.width, m.kind)
            elif mine >= c.BOARD_TINT_SHARE:
                marks.append(m)
    return Drawn(tuple(marks), _bounds(m for copy in placed for m in copy), done_at(length))


def numeral(text: str, x: float, y: float, size: float, t: float, length: float) -> Drawn:
    """`text` (a stated number, such as "35" or "1,200") hand-lettered in BOARD_ACCENT, `size` high and
    centred on (x, y), one letter after the other. One Lettering, its box and frame both the
    ink.text_width(text, size) x `size` box about (x, y). A line being
    drawn only grows, as in `calendar`. Raises ToonError as ink.letters does."""
    if size <= 0 or not text.strip():
        raise ToonError(f"a number needs text and a positive size, got {text!r} at {size}")
    share = _share(t, length)
    half = ink.text_width(text, size) / 2
    box: Box = (x - half, y - size / 2, x + half, y + size / 2)
    strokes = _hand(ink.letters(text, x, y, size), 0, LETTER_AMP)
    marks = ink.draw_on(strokes, share, c.BOARD_ACCENT, NUMBER_PEN * size)
    full = ink.draw_on(strokes, 1.0, c.BOARD_ACCENT, NUMBER_PEN * size)
    return Drawn(tuple(marks), _bounds(full), done_at(length), (Lettering(text, box, size, box),))

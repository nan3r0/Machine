"""Dates and numbers on the whiteboard (Phase 3i, task p3i-props; port of `calendar` and `gears` of
spike/toon/b9/sample.py on branch spike/b9-sample): a wall calendar that draws itself, counted copies of
any drawing, and a number lettered in the accent. Drawn with ink.py only. Contract: signatures and
docstrings are the Architect's.
"""

from collections.abc import Sequence

from pipeline.visuals.board.types import Box, Drawn, Mark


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
    raise NotImplementedError


def copies(cell: Sequence[Mark], cell_box: Box, count: int, area: Box, t: float, length: float) -> Drawn:
    """`count` copies of the finished drawing `cell` (its points inside `cell_box`) in a grid inside
    `area`, all at one scale, as large as fits (at least half the scale of the tightest grid), no two
    copies' boxes overlapping. Drawn on one copy after
    the other in reading order, each copy's lines by the pen and its fills from BOARD_TINT_SHARE of its
    share; from `done` the marks are the copies in order, each exactly `cell` scaled about the origin and
    moved (ink.place), so len(marks) == count x len(cell). Raises ToonError for a count under 1 or over
    SHOT_MANY_MAX, or when the copies hold over BOARD_POINTS_MAX points: such a count is shown with
    `numeral` instead."""
    raise NotImplementedError


def numeral(text: str, x: float, y: float, size: float, t: float, length: float) -> Drawn:
    """`text` (a stated number, such as "35" or "1,200") hand-lettered in BOARD_ACCENT, `size` high and
    centred on (x, y), one letter after the other. One Lettering, its box and frame both the
    ink.text_width(text, size) x `size` box about (x, y). A line being
    drawn only grows, as in `calendar`. Raises ToonError as ink.letters does."""
    raise NotImplementedError

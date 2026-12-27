"""Pen, lettering and paint of the whiteboard (Phase 3i, task p3i-ink; port of `wobble`, `cut`,
`letters`, `write` and `paint` of spike/toon/b9/sample.py on branch spike/b9-sample). Rasterizes with
visuals.shots.draw only. Contract: signatures and docstrings are the Architect's.
"""

from collections.abc import Sequence
from typing import Literal

import numpy as np

from pipeline import constants as c
from pipeline.visuals.board.types import Mark, Points, Rgb, Traced, View
from pipeline.visuals.shots.types import Layer


def wobble(points: Points, seed: int, amp: float = c.BOARD_WOBBLE_PX) -> Points:
    """The polyline with a point at least every BOARD_WOBBLE_STEP_PX and the added points shaken, so it
    looks drawn by hand. The given points stay exactly where they are and in order; an added point moves
    at most 3 x `amp` px per axis (a normal of sigma `amp`, clipped). The same seed gives the same line;
    `amp` 0 only resamples."""
    raise NotImplementedError


def cut(points: Points, share: float) -> Points:
    """The first `share` (clipped to 0 to 1) of a polyline by length, ending exactly there; 1 gives the
    whole polyline. A share of 0 is the first point alone, as a (1, 2) array."""
    raise NotImplementedError


def draw_on(paths: Sequence[Points], share: float, rgb: Rgb, width: float,
            kind: Literal["line", "body"] = "line") -> list[Mark]:
    """`paths` as the pen has drawn them after `share` (0 to 1) of their total length: one path after the
    other in the given order, the current one cut, the later ones missing. No mark at share 0 or below,
    else one mark; every path whole from share 1."""
    raise NotImplementedError


def draw_object(traced: Traced, share: float, rgb: Rgb) -> list[Mark]:
    """A traced object as drawn after `share` of its time. Up to BOARD_RIM_SHARE the pen goes round the
    silhouette (closed, BOARD_RIM_PX wide); from there to 1 it follows the `ink` rings (closed,
    BOARD_DETAIL_PX wide) in their order. From BOARD_TINT_SHARE the silhouette is filled with `rgb`
    under the lines. From share 1 the ink rings are one `fill` in BOARD_INK in place of their outlines,
    so solid black areas are solid; before that there is no BOARD_INK fill. No mark at share 0 or
    below."""
    raise NotImplementedError


def place(marks: Sequence[Mark], x: float, y: float, scale: float) -> list[Mark]:
    """The marks scaled by `scale` about (0, 0) and moved to (x, y), order kept. A `body` width scales
    too; a `line` keeps its pen width. The given marks are not changed."""
    raise NotImplementedError


def letters(text: str, x: float, y: float, size: float) -> list[Points]:
    """The pen strokes of one line of hand lettering, `size` high, centred on (x, y), in writing order;
    every point is inside the `text_width(text, size)` x `size` box about (x, y). Capitals only: small
    letters are drawn as capitals and an accented letter as its base letter. Knows A to Z, 0 to 9, space
    and ' ( ) - . , : ? ! %, no two of them alike. Raises ToonError naming the character for any other:
    a digit is never dropped in silence."""
    raise NotImplementedError


def text_width(text: str, size: float) -> float:
    """The width of `text` lettered `size` high. Proportional to `size`."""
    raise NotImplementedError


def fit_size(text: str, w: float, h: float) -> float:
    """The largest size at which `text` fits a `w` x `h` box."""
    raise NotImplementedError


def paint(layer: Layer, marks: Sequence[Mark], view: View) -> None:
    """Draw the marks over `layer` in place, in order, as seen by `view` (types.View): world (x, y)
    lands on BOARD_FOCUS + ((x, y) - (view.x, view.y)) x zoom. Widths as in types.Mark. A mark outside
    the layer changes nothing; one partly outside is cut at the edge."""
    raise NotImplementedError


def frame(marks: Sequence[Mark], view: View) -> np.ndarray:
    """The (HEIGHT, WIDTH, 3) uint8 frame: BOARD_PAPER with the marks painted over it to every edge,
    caption rows included; nothing is cleared or faded. The caption is not drawn here: the renderer lays
    it over the finished frame, dark with a white outline (BOARD_CAPTION_*), so nothing covers it."""
    raise NotImplementedError

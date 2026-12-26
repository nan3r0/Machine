"""Painted line art to pen strokes (Phase 3i, task p3i-trace): how the whiteboard draws an object the
library does not have. Flux paints it once in Workflow A (the existing paint job and key check), and
this turns the keyed sprite into rings that stay sharp at any zoom and can be drawn on. numpy only.
Contract: signatures and docstrings are the Architect's.
"""

import numpy as np

from pipeline.visuals.board.types import Points, Traced
from pipeline.visuals.toon.sprites import Sprite


def rings(mask: np.ndarray) -> list[Points]:
    """The boundaries of a bool mask as closed rings on pixel corners (the pixel in row r, column k
    covers x k to k + 1, y r to r + 1), the first point not repeated at the end. Filled together by the
    even-odd rule they give back exactly the mask: a hole is a ring of its own, and pixels on the
    mask's edge are closed off there. [] for an empty mask. Areas touching at a corner only may share
    a ring or not."""
    raise NotImplementedError


def simplify(ring: Points, tolerance: float) -> Points:
    """The closed ring with the stairs of the pixel grid smoothed out and the points dropped that the
    rest describe: no point of the given ring is over `tolerance` + 1 px from the new one."""
    raise NotImplementedError


def trace(sprite: Sprite) -> Traced:
    """The sprite's opaque shape (alpha over 0.5) and its ink (the line mask inside that shape) as
    simplified rings (TRACE_TOLERANCE_PX), rings under TRACE_RING_MIN_PX2 of area left out, largest
    first, moved so the bottom centre of the sprite's box is (0, 0). Raises ToonError with the measured
    number when the match is under TRACE_MATCH_MIN (fine texture or small print the pen cannot follow,
    such as a page of text), when the rings hold over TRACE_POINTS_MAX points, or when no ink or no
    shape is left."""
    raise NotImplementedError

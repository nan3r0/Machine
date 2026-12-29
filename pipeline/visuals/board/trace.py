"""Painted line art to pen strokes (Phase 3i, task p3i-trace): how the whiteboard draws an object the
library does not have. Flux paints it once in Workflow A (the existing paint job and key check), and
this turns the keyed sprite into rings that stay sharp at any zoom and can be drawn on. numpy only.
Contract: signatures and docstrings are the Architect's.
"""

import numpy as np

from pipeline import constants as c
from pipeline.visuals.board.types import Points, Traced
from pipeline.visuals.shots import draw
from pipeline.visuals.toon.sprites import Sprite
from pipeline.visuals.toon.types import ToonError


def _edges(mask: np.ndarray) -> tuple[list[int], list[int]]:
    """Every unit edge between a mask pixel and a clear one (or the mask's edge) as start and end corner
    keys (y x (w + 1) + x), directed so the mask is always on the right hand."""
    h, w = mask.shape
    pad = np.pad(mask, 1)
    core = pad[1:-1, 1:-1]
    sides = (
        (core & ~pad[:-2, 1:-1], (0, 0), (1, 0)),  # top: the mask lies below
        (core & ~pad[1:-1, 2:], (1, 0), (1, 1)),  # right
        (core & ~pad[2:, 1:-1], (1, 1), (0, 1)),  # bottom
        (core & ~pad[1:-1, :-2], (0, 1), (0, 0)),  # left
    )
    starts: list[int] = []
    ends: list[int] = []
    for edge, (sx, sy), (ex, ey) in sides:
        r, k = np.nonzero(edge)
        starts += ((r + sy) * (w + 1) + k + sx).tolist()
        ends += ((r + ey) * (w + 1) + k + ex).tolist()
    return starts, ends


def rings(mask: np.ndarray) -> list[Points]:
    """The boundaries of a bool mask as closed rings on pixel corners (the pixel in row r, column k
    covers x k to k + 1, y r to r + 1), the first point not repeated at the end. Filled together by the
    even-odd rule they give back exactly the mask: a hole is a ring of its own, and pixels on the
    mask's edge are closed off there. [] for an empty mask. Areas touching at a corner only may share
    a ring or not."""
    starts, ends = _edges(mask)
    stride = mask.shape[1] + 1
    onward: dict[int, list[int]] = {}
    for start, end in zip(starts, ends, strict=True):
        onward.setdefault(start, []).append(end)
    out: list[Points] = []
    while onward:
        first = next(iter(onward))
        keys = [first]
        here = first
        while True:
            options = onward[here]
            came_from, here = here, options.pop()
            if not options:
                del onward[came_from]
            if here == first:
                break
            keys.append(here)
        ids = np.array(keys)
        out.append(np.column_stack([ids % stride, ids // stride]).astype(np.float64))
    return out


def _douglas_peucker(path: Points, tolerance: float) -> Points:
    """The open `path` reduced to the points that keep every dropped one within `tolerance` of the
    line. Iterative: a ring of thousands of points would pass the recursion limit."""
    keep = np.zeros(len(path), bool)
    keep[[0, -1]] = True
    todo = [(0, len(path) - 1)]
    while todo:
        i, j = todo.pop()
        if j - i < 2:
            continue
        a, d = path[i], path[j] - path[i]
        rest = path[i + 1 : j] - a
        length = float(np.hypot(*d))
        far = np.hypot(*rest.T) if length == 0 else np.abs(d[0] * rest[:, 1] - d[1] * rest[:, 0]) / length
        k = int(far.argmax())
        if far[k] > tolerance:
            keep[i + 1 + k] = True
            todo += [(i, i + 1 + k), (i + 1 + k, j)]
    kept: Points = path[keep]
    return kept


def simplify(ring: Points, tolerance: float) -> Points:
    """The closed ring with the stairs of the pixel grid smoothed out and the points dropped that the
    rest describe: no point of the given ring is over `tolerance` + 1 px from the new one."""
    if len(ring) < 4:
        return ring
    # the middle of each unit edge, not each corner: a stair of corners is off the line by up to a
    # pixel, the middles by under half. It needs the unit steps `rings` gives.
    return thin((ring + np.roll(ring, -1, axis=0)) / 2, tolerance)


def thin(ring: Points, tolerance: float) -> Points:
    """The closed ring with the points dropped that the rest describe within `tolerance` px; the points
    kept are the ring's own, so a traced ring keeps its corners (layout thins copies with it)."""
    if len(ring) < 4:
        return ring
    # one Douglas-Peucker pass over a closed ring has no ends to anchor on, so cut it in two at the
    # point farthest from the first
    far = int(np.hypot(*(ring - ring[0]).T).argmax())
    one = _douglas_peucker(ring[: far + 1], tolerance)
    two = _douglas_peucker(np.vstack([ring[far:], ring[:1]]), tolerance)
    return np.vstack([one[:-1], two[:-1]])


def _area(ring: Points) -> float:
    x, y = ring.T
    return abs(float((x * np.roll(y, -1) - y * np.roll(x, -1)).sum())) / 2


def _outline(mask: np.ndarray) -> list[Points]:
    """The mask's simplified rings, the specks dropped, largest first."""
    simple = [simplify(r, c.TRACE_TOLERANCE_PX) for r in rings(mask)]
    return sorted((r for r in simple if _area(r) >= c.TRACE_RING_MIN_PX2), key=_area, reverse=True)


def _match(drawn: list[Points], ink: np.ndarray) -> float:
    layer = np.zeros((*ink.shape, 4), np.float32)
    draw.polygon(layer, drawn, (255, 255, 255))
    got = layer[..., 3] > 127
    return float((got & ink).sum() / (got | ink).sum())


def trace(sprite: Sprite) -> Traced:
    """The sprite's opaque shape (alpha over 0.5) and its ink (the line mask inside that shape) as
    simplified rings (TRACE_TOLERANCE_PX), rings under TRACE_RING_MIN_PX2 of area left out, largest
    first, moved so the bottom centre of the sprite's box is (0, 0). Raises ToonError with the measured
    number when the match is under TRACE_MATCH_MIN (fine texture or small print the pen cannot follow,
    such as a page of text), when the rings hold over TRACE_POINTS_MAX points, or when no ink or no
    shape is left."""
    shape = sprite.alpha > 0.5
    ink = sprite.line & shape
    outline, strokes = _outline(shape), _outline(ink)
    if not outline:
        raise ToonError(f"sprite {sprite.w}x{sprite.h} px: no shape left to trace")
    if not strokes:
        raise ToonError(f"sprite {sprite.w}x{sprite.h} px: no ink left to trace")
    points = sum(len(r) for r in outline + strokes)
    if points > c.TRACE_POINTS_MAX:
        raise ToonError(f"trace holds {points} points, over {c.TRACE_POINTS_MAX}")
    match = _match(strokes, ink)
    if match < c.TRACE_MATCH_MIN:
        raise ToonError(f"trace matches the ink at {match:.2f}, under {c.TRACE_MATCH_MIN}")
    foot = np.array([sprite.w / 2, sprite.h])
    return Traced(
        w=float(sprite.w),
        h=float(sprite.h),
        silhouette=tuple(r - foot for r in outline),
        ink=tuple(r - foot for r in strokes),
        match=match,
    )

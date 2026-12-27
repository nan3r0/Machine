"""Helpers the drawing library's locked tests share (p3i-library-contracts). Points, never pixels."""

from collections.abc import Iterable, Sequence

import numpy as np

from pipeline import constants as c
from pipeline.visuals.board.types import Box, Mark, Points

COLOURS = {*c.BOARD_PALETTE.values(), c.BOARD_INK}
LENGTHS = (1.0, 2.5, 8.0)


def points(marks: Iterable[Mark]) -> Points:
    """Every point of the marks as one (n, 2) array; (0, 2) for none."""
    every = [p for m in marks for p in m.paths if len(p)]
    return np.concatenate(every) if every else np.zeros((0, 2))


def count(marks: Iterable[Mark]) -> int:
    return len(points(marks))


def inside(pts: Points, box: Box, slack: float = 1e-6) -> bool:
    x0, y0, x1, y1 = box
    return bool(len(pts) == 0 or ((pts[:, 0] >= x0 - slack) & (pts[:, 0] <= x1 + slack)
                                  & (pts[:, 1] >= y0 - slack) & (pts[:, 1] <= y1 + slack)).all())


def box_in(a: Box, b: Box, slack: float = 1e-6) -> bool:
    return a[0] >= b[0] - slack and a[1] >= b[1] - slack and a[2] <= b[2] + slack and a[3] <= b[3] + slack


def overlap(a: Box, b: Box, slack: float = 1e-6) -> bool:
    """Whether two boxes share an area; boxes that only touch, within `slack`, do not (copies packed edge
    to edge meet with float error)."""
    return a[0] < b[2] - slack and b[0] < a[2] - slack and a[1] < b[3] - slack and b[1] < a[3] - slack


def inked(marks: Iterable[Mark]) -> float:
    """The total length of the line and body paths."""
    return sum(float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum())
               for m in marks if m.kind != "fill" for p in m.paths)


def same(a: Sequence[Mark], b: Sequence[Mark]) -> bool:
    """Whether two mark lists are identical: kinds, colours, widths and every point."""
    return len(a) == len(b) and all(
        x.kind == y.kind and x.rgb == y.rgb and x.width == y.width and len(x.paths) == len(y.paths)
        and all(p.shape == q.shape and np.array_equal(p, q) for p, q in zip(x.paths, y.paths, strict=True))
        for x, y in zip(a, b, strict=True))


def grows(early: Sequence[Mark], late: Sequence[Mark]) -> bool:
    """Whether every line path of `early` is the start of the matching path of `late`: all its points but
    the last (the pen's cut end) are the first points of the later path. Fills are not compared."""
    lines = [m for m in late if m.kind != "fill"]
    for m in (m for m in early if m.kind != "fill"):
        match = [n for n in lines if n.rgb == m.rgb and n.width == m.width]
        if not match:
            return False
        later = [p for n in match for p in n.paths]
        for path in m.paths:
            head = path[:-1]
            if not any(len(q) >= len(head) and np.array_equal(q[: len(head)], head) for q in later):
                return False
    return True


def seg_dist(p: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
    """The distance from point p to the segment a to b."""
    pv, av, bv = (np.array(v, np.float64) for v in (p, a, b))
    d = bv - av
    u = 0.0 if not d.any() else float(np.clip((pv - av) @ d / (d @ d), 0, 1))
    return float(np.linalg.norm(pv - (av + u * d)))


def dense(path: Points) -> Points:
    """The polyline sampled at least every 2 px along its segments."""
    if len(path) < 2:
        return path
    pairs = zip(path[:-1], path[1:], strict=True)
    return np.concatenate([np.linspace(a, b, int(np.linalg.norm(b - a) / 2) + 2) for a, b in pairs])


def enters(path: Points, box: Box) -> bool:
    """Whether a polyline has a point strictly inside `box` or a segment crossing it (sampled finely)."""
    x0, y0, x1, y1 = box
    d = dense(path)
    hit = (d[:, 0] > x0) & (d[:, 0] < x1) & (d[:, 1] > y0) & (d[:, 1] < y1)
    return bool(hit.any())


def near(pts: Points, ref: Points, tol: float) -> bool:
    """Whether every point of `pts` lies within `tol` of some point of `ref`. Both are swept in x order,
    a block of at most 64 points against the strip of `ref` that can reach it."""
    if not len(pts):
        return True
    pts, ref = pts[np.argsort(pts[:, 0])], ref[np.argsort(ref[:, 0])]
    start = 0
    while start < len(pts):
        end = min(int(np.searchsorted(pts[:, 0], pts[start, 0] + tol, "right")), start + 64)
        block = pts[start:end]
        lo = int(np.searchsorted(ref[:, 0], block[0, 0] - tol))
        hi = int(np.searchsorted(ref[:, 0], block[-1, 0] + tol, "right"))
        window = ref[lo:hi]
        if not len(window) or (((block[:, None] - window[None]) ** 2).sum(-1).min(1) > tol * tol).any():
            return False
        start = end
    return True


def in_ring(x: float, y: float, rings: Sequence[Points]) -> bool:
    """Even-odd point in polygon over closed rings."""
    hit = False
    for ring in rings:
        xs, ys = ring[:, 0], ring[:, 1]
        xn, yn = np.roll(xs, -1), np.roll(ys, -1)
        cross = (ys > y) != (yn > y)
        with np.errstate(divide="ignore", invalid="ignore"):
            at = xs + (y - ys) * (xn - xs) / (yn - ys)
        hit ^= bool((cross & (x < at)).sum() % 2)
    return hit

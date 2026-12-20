"""Antialiased numpy shapes for shots and the act figure (Phase 3h, task p3h-look; one rasterizer in
place of the spikes' draw.py and raster.py). Every function composites a flat RGB colour "over" a
premultiplied layer in place, only inside the shape's bounding box, and ignores parts outside the
frame. Edges are antialiased: a pixel's coverage is between 0 and 1 along an edge, 1 well inside.
Contract: signatures and docstrings are the Architect's.
"""

from collections.abc import Sequence

import numpy as np

from pipeline.visuals.shots.types import Layer

Pt = tuple[float, float]
Rgb = tuple[int, int, int]

POLYGON_SUPERSAMPLE = 4  # sub-samples per pixel side for the even-odd fill


def _over(layer: Layer, coverage: np.ndarray, x0: int, y0: int, rgb: Rgb) -> None:
    """Composite `rgb` through `coverage` (h, w, 0 to 1) with its top left at (x0, y0), clipped."""
    h, w = coverage.shape
    ya, xa = max(0, -y0), max(0, -x0)
    yb, xb = min(h, layer.shape[0] - y0), min(w, layer.shape[1] - x0)
    if ya >= yb or xa >= xb:
        return
    a = coverage[ya:yb, xa:xb, None]
    dst = layer[y0 + ya : y0 + yb, x0 + xa : x0 + xb]
    dst *= 1 - a
    dst[..., :3] += np.array(rgb, np.float32) * a
    dst[..., 3:] += 255 * a


def _grid(x0: int, y0: int, x1: int, y1: int) -> tuple[np.ndarray, np.ndarray]:
    """Pixel centre coordinates (xx, yy) of the box [x0, x1) x [y0, y1)."""
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    return xx + 0.5, yy + 0.5


def disc(layer: Layer, centre: Pt, radius: float, rgb: Rgb) -> None:
    """A filled circle."""
    reach = radius + 2
    x0, y0 = int(centre[0] - reach), int(centre[1] - reach)
    x1, y1 = int(centre[0] + reach) + 1, int(centre[1] + reach) + 1
    xx, yy = _grid(x0, y0, x1, y1)
    dist = np.hypot(xx - centre[0], yy - centre[1])
    _over(layer, np.clip(radius + 0.5 - dist, 0, 1), x0, y0, rgb)


def stroke(layer: Layer, points: Sequence[Pt], width: float, rgb: Rgb) -> None:
    """A polyline `width` px wide with round caps and joins (a chain of capsules). One point draws a
    disc of diameter `width`."""
    if len(points) == 1:
        disc(layer, points[0], width / 2, rgb)
        return
    pts = np.asarray(points, np.float64)
    pad = width / 2 + 2
    x0, y0 = int(pts[:, 0].min() - pad), int(pts[:, 1].min() - pad)
    x1, y1 = int(pts[:, 0].max() + pad) + 1, int(pts[:, 1].max() + pad) + 1
    # a long stroke mostly off screen only needs the visible part
    x0, y0 = max(x0, -1), max(y0, -1)
    x1, y1 = min(x1, layer.shape[1] + 1), min(y1, layer.shape[0] + 1)
    if x0 >= x1 or y0 >= y1:
        return
    xx, yy = _grid(x0, y0, x1, y1)
    best = np.full(xx.shape, np.inf, np.float32)
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:], strict=True):
        dx, dy = bx - ax, by - ay
        u = np.clip(((xx - ax) * dx + (yy - ay) * dy) / max(dx * dx + dy * dy, 1e-6), 0, 1)
        np.minimum(best, np.hypot(xx - (ax + u * dx), yy - (ay + u * dy)), out=best)
    _over(layer, np.clip(width / 2 + 0.5 - best, 0, 1), x0, y0, rgb)


def polygon(layer: Layer, rings: Sequence[np.ndarray], rgb: Rgb) -> None:
    """Fill one or more closed rings (each an (n, 2) array of x, y px) by the even-odd rule, so a ring
    inside another is a hole."""
    every = np.concatenate(rings)
    x0, y0 = max(0, int(every[:, 0].min())), max(0, int(every[:, 1].min()))
    x1 = min(layer.shape[1], int(every[:, 0].max()) + 2)
    y1 = min(layer.shape[0], int(every[:, 1].max()) + 2)
    if x0 >= x1 or y0 >= y1:
        return
    ss = POLYGON_SUPERSAMPLE
    w, h = (x1 - x0) * ss, (y1 - y0) * ss
    toggles = np.zeros((h, w + 1), np.int8)
    for ring in rings:
        a = (np.asarray(ring, np.float64) - (x0, y0)) * ss
        b = np.roll(a, -1, axis=0)
        for (ax, ay), (bx, by) in zip(a, b, strict=True):
            if ay == by:
                continue
            top, bottom = (ay, by) if ay < by else (by, ay)
            rows = np.arange(max(0, int(np.ceil(top - 0.5))), min(h, int(np.ceil(bottom - 0.5))))
            cross = ax + (rows + 0.5 - ay) * (bx - ax) / (by - ay)
            cols = np.clip(np.ceil(cross - 0.5), 0, w).astype(np.int64)
            np.add.at(toggles, (rows, cols), 1)
    inside = (np.cumsum(toggles, axis=1, dtype=np.int32)[:, :w] % 2).astype(np.float32)
    coverage = inside.reshape(h // ss, ss, w // ss, ss).mean(axis=(1, 3))
    _over(layer, coverage, x0, y0, rgb)


def outline(layer: Layer, rings: Sequence[np.ndarray], width: float, rgb: Rgb) -> None:
    """Stroke each closed ring `width` px wide."""
    for ring in rings:
        pts = [(float(x), float(y)) for x, y in ring]
        stroke(layer, [*pts, pts[0]], width, rgb)

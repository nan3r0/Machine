"""Numpy shape drawing for the shot spike: capsule strokes (marks) and ring fills and outlines
(the globe). Everything returns a coverage alpha, 0 to 1, for `look.over`; nothing here picks a colour."""

import math

import numpy as np

from pipeline import constants as c

Rings = list[np.ndarray]


def capsules(points: np.ndarray, width: float) -> tuple[np.ndarray, int, int]:
    """(alpha, x0, y0) of a thick polyline through `points` (n, 2) px, with round ends."""
    pad = width / 2 + 2
    x0, y0 = int(points[:, 0].min() - pad), int(points[:, 1].min() - pad)
    x1, y1 = int(points[:, 0].max() + pad) + 1, int(points[:, 1].max() + pad) + 1
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    best = np.full(xx.shape, np.inf, np.float32)
    for (ax, ay), (bx, by) in zip(points[:-1], points[1:], strict=True):
        dx, dy = bx - ax, by - ay
        span = max(dx * dx + dy * dy, 1e-6)
        u = np.clip(((xx - ax) * dx + (yy - ay) * dy) / span, 0, 1)
        best = np.minimum(best, np.hypot(xx - (ax + u * dx), yy - (ay + u * dy)))
    return np.clip(width / 2 + 0.5 - best, 0, 1), x0, y0


def arc(centre: tuple[float, float], radius: float, start: float, end: float, steps: int = 24) -> np.ndarray:
    """Points of a circle arc from `start` to `end` degrees (y down, so +90 is up on screen)."""
    a = np.radians(np.linspace(start, end, steps))
    return np.stack([centre[0] + radius * np.cos(a), centre[1] - radius * np.sin(a)], 1)


def _window(centre: tuple[float, float], reach: float) -> tuple[int, int, int, int]:
    """(x0, y0, x1, y1) of the square round `centre`, clipped to the frame."""
    return (
        max(0, int(centre[0] - reach)),
        max(0, int(centre[1] - reach)),
        min(c.WIDTH, int(centre[0] + reach) + 2),
        min(c.HEIGHT, int(centre[1] + reach) + 2),
    )


def _distance(centre: tuple[float, float], reach: float) -> tuple[np.ndarray, int, int]:
    x0, y0, x1, y1 = _window(centre, reach)
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    return np.hypot(xx - centre[0], yy - centre[1]), x0, y0


def disc(centre: tuple[float, float], radius: float) -> tuple[np.ndarray, int, int]:
    """(alpha, x0, y0) of a filled circle, clipped to the frame."""
    dist, x0, y0 = _distance(centre, radius + 2)
    return np.clip(radius + 0.5 - dist, 0, 1), x0, y0


def ring_alpha(centre: tuple[float, float], radius: float, width: float) -> tuple[np.ndarray, int, int]:
    """(alpha, x0, y0) of a circle outline `width` px thick on the circle of `radius` (clipped)."""
    dist, x0, y0 = _distance(centre, radius + width)
    return np.clip(width / 2 + 0.5 - np.abs(dist - radius), 0, 1), x0, y0


def _soften(mask: np.ndarray) -> np.ndarray:
    """A 3 x 3 box blur: the cheap antialiasing of the ring fills and outlines."""
    a = mask.astype(np.float32)
    p = np.pad(a, 1)
    out: np.ndarray = sum(p[i : i + a.shape[0], j : j + a.shape[1]] for i in range(3) for j in range(3)) / 9
    return out


def parse(drawing: str) -> Rings:
    """The rings of an ASS drawing string ("m x y l x y ..." per ring) as (n, 2) float arrays."""
    rings = []
    for chunk in drawing.split("m")[1:]:
        numbers = np.array(chunk.replace("l", " ").split(), np.float64)
        if len(numbers) >= 6:
            rings.append(numbers.reshape(-1, 2))
    return rings


def fill(rings: Rings) -> np.ndarray:
    """Coverage (HEIGHT, WIDTH) of the rings filled even-odd: crossings of every edge with the pixel
    row centres, sorted along each row and paired into spans."""
    if not rings:
        return np.zeros((c.HEIGHT, c.WIDTH), np.float32)
    a = np.concatenate(rings)
    b = np.concatenate([np.roll(r, -1, axis=0) for r in rings])
    keep = a[:, 1] != b[:, 1]
    a, b = a[keep], b[keep]
    top, bottom = np.where(a[:, 1] < b[:, 1], a[:, 1], b[:, 1]), np.where(a[:, 1] < b[:, 1], b[:, 1], a[:, 1])
    r0 = np.maximum(np.ceil(top - 0.5), 0).astype(np.int64)
    r1 = np.minimum(np.ceil(bottom - 0.5), c.HEIGHT).astype(np.int64)
    count = np.maximum(r1 - r0, 0)
    edge = np.repeat(np.arange(len(a)), count)
    first = np.cumsum(count) - count
    row = r0[edge] + np.arange(count.sum()) - first[edge]
    slope = (b[edge, 0] - a[edge, 0]) / (b[edge, 1] - a[edge, 1])
    x = a[edge, 0] + (row + 0.5 - a[edge, 1]) * slope
    order = np.lexsort((x, row))
    row, x = row[order], x[order]
    if len(x) % 2:
        row, x = row[:-1], x[:-1]
    start = np.clip(np.round(x[0::2]), 0, c.WIDTH).astype(np.int64)
    end = np.clip(np.round(x[1::2]), 0, c.WIDTH).astype(np.int64)
    spans = np.zeros((c.HEIGHT, c.WIDTH + 1), np.int16)
    np.add.at(spans, (row[0::2], start), 1)
    np.add.at(spans, (row[0::2], end), -1)
    return _soften(np.cumsum(spans, axis=1)[:, : c.WIDTH] > 0)


def outline(rings: Rings, width: int = 1) -> np.ndarray:
    """Coverage (HEIGHT, WIDTH) of the rings' edges drawn `width` px thick."""
    mask = np.zeros((c.HEIGHT, c.WIDTH), bool)
    for ring in rings:
        nxt = np.roll(ring, -1, axis=0)
        steps = np.maximum(np.ceil(np.hypot(*(nxt - ring).T)), 1).astype(np.int64)
        edge = np.repeat(np.arange(len(ring)), steps)
        u = (np.arange(steps.sum()) - (np.cumsum(steps) - steps)[edge]) / steps[edge]
        pts = np.round(ring[edge] + (nxt[edge] - ring[edge]) * u[:, None]).astype(np.int64)
        ok = (pts[:, 0] >= 0) & (pts[:, 0] < c.WIDTH) & (pts[:, 1] >= 0) & (pts[:, 1] < c.HEIGHT)
        mask[pts[ok, 1], pts[ok, 0]] = True
    out = mask
    reach = max(0, math.ceil(width / 2) - 1)
    for _ in range(reach):
        grown = out.copy()
        grown[1:] |= out[:-1]
        grown[:-1] |= out[1:]
        grown[:, 1:] |= out[:, :-1]
        grown[:, :-1] |= out[:, 1:]
        out = grown
    return _soften(out)

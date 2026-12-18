"""numpy-only rasterizer: antialiased capsules, discs and polygons blended into a float canvas.

Capsules and discs use the signed distance (exact edge coverage). Polygons are filled on a
supersampled grid and averaged down. Everything works on the bounding box of the shape only.
"""

import numpy as np

SS = 2
Color = tuple[float, float, float]


class Canvas:
    """RGB float canvas; with `alpha` set it is a premultiplied layer that records its coverage."""

    def __init__(self, rgb: np.ndarray, alpha: np.ndarray | None = None) -> None:
        self.rgb, self.alpha = rgb, alpha
        self.h, self.w = rgb.shape[:2]

    def box(self, x0: float, y0: float, x1: float, y1: float) -> tuple[int, int, int, int] | None:
        bx0, by0 = max(0, int(np.floor(x0))), max(0, int(np.floor(y0)))
        bx1, by1 = min(self.w, int(np.ceil(x1))), min(self.h, int(np.ceil(y1)))
        return (bx0, by0, bx1, by1) if bx1 > bx0 and by1 > by0 else None

    def paint(self, cov: np.ndarray, x0: int, y0: int, color: Color | np.ndarray) -> None:
        sl = (slice(y0, y0 + cov.shape[0]), slice(x0, x0 + cov.shape[1]))
        c = cov[..., None]
        self.rgb[sl] = self.rgb[sl] * (1 - c) + np.asarray(color, np.float32) * c
        if self.alpha is not None:
            self.alpha[sl] = cov + self.alpha[sl] * (1 - cov)

    def capsule(
        self, a: tuple[float, float], b: tuple[float, float], r: float, color: Color, opacity: float = 1.0
    ) -> None:
        box = self.box(
            min(a[0], b[0]) - r - 1, min(a[1], b[1]) - r - 1, max(a[0], b[0]) + r + 1, max(a[1], b[1]) + r + 1
        )
        if box is None:
            return
        x0, y0, x1, y1 = box
        px = (np.arange(x0, x1, dtype=np.float32) + 0.5)[None, :]
        py = (np.arange(y0, y1, dtype=np.float32) + 0.5)[:, None]
        abx, aby = b[0] - a[0], b[1] - a[1]
        len2 = abx * abx + aby * aby
        t = np.clip(((px - a[0]) * abx + (py - a[1]) * aby) / len2, 0, 1) if len2 > 1e-9 else 0.0
        d = np.hypot(px - (a[0] + t * abx), py - (a[1] + t * aby))
        self.paint(np.clip(r + 0.5 - d, 0, 1).astype(np.float32) * opacity, x0, y0, color)

    def disc(self, c: tuple[float, float], r: float, color: Color, opacity: float = 1.0) -> None:
        self.capsule(c, c, r, color, opacity)

    def polygon_cov(self, pts: list[tuple[float, float]]) -> tuple[np.ndarray, int, int] | None:
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        box = self.box(min(xs), min(ys), max(xs) + 1, max(ys) + 1)
        if box is None:
            return None
        x0, y0, x1, y1 = box
        px = ((np.arange(x0 * SS, x1 * SS, dtype=np.float32) + 0.5) / SS)[None, :]
        py = ((np.arange(y0 * SS, y1 * SS, dtype=np.float32) + 0.5) / SS)[:, None]
        inside = np.zeros((py.shape[0], px.shape[1]), bool)
        for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1], strict=False):
            if ay == by:
                continue
            crosses = (ay > py) != (by > py)
            inside ^= crosses & (px < ax + (py - ay) * (bx - ax) / (by - ay))
        cov = inside.reshape(y1 - y0, SS, x1 - x0, SS).mean(axis=(1, 3)).astype(np.float32)
        return cov, x0, y0

    def polygon(
        self, pts: list[tuple[float, float]], fill: Color, outline: float = 0, line: Color = (0, 0, 0)
    ) -> None:
        if outline:
            for a, b in zip(pts, pts[1:] + pts[:1], strict=False):
                self.capsule(a, b, outline, line)
        got = self.polygon_cov(pts)
        if got is not None:
            self.paint(got[0], got[1], got[2], fill)


def box_blur(img: np.ndarray, radius: int) -> np.ndarray:
    """Separable box blur with edge padding, on (h, w) or (h, w, c)."""
    out = img
    for axis in (0, 1):
        pad = [(0, 0)] * img.ndim
        pad[axis] = (radius + 1, radius)
        csum = np.cumsum(np.pad(out, pad, mode="edge"), axis=axis, dtype=np.float32)
        hi = np.take(csum, np.arange(2 * radius + 1, csum.shape[axis]), axis=axis)
        lo = np.take(csum, np.arange(0, csum.shape[axis] - 2 * radius - 1), axis=axis)
        out = (hi - lo) / (2 * radius + 1)
    return out

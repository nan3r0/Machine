"""Shared toon renderer types (p3g-contracts-render; contract, implemented here).

World coordinates are frame pixels of the home camera (zoom 1, world equals screen). A camera maps a
world point to the screen about TOON_FOCUS.
"""

from dataclasses import dataclass

from pipeline.constants import HEIGHT, TOON_FOCUS, TOON_WORLD_BOTTOM, WIDTH

Pt = tuple[float, float]
Rect = tuple[float, float, float, float]  # x0, y0, x1, y1


class ToonError(Exception):
    """A toon spec, sprite or build that breaks a renderer rule. Raised, never logged and skipped:
    in Workflow A's dry build it is a PR flag, at render time a QA failure."""


@dataclass(frozen=True)
class Cam:
    """Zoom `z` with the world point (cx, cy) on TOON_FOCUS."""

    z: float
    cx: float
    cy: float

    def __call__(self, x: float, y: float) -> Pt:
        """The screen point of world point (x, y)."""
        return TOON_FOCUS[0] + self.z * (x - self.cx), TOON_FOCUS[1] + self.z * (y - self.cy)

    def clamped(self) -> "Cam":
        """Never wider than the home camera, never past the world's sides or TOON_WORLD_BOTTOM. Above
        the world is empty sky, so the top is free."""
        z = max(1.0, self.z)
        fx, fy = TOON_FOCUS
        cx = min(WIDTH - fx / z, max(fx / z, self.cx))
        cy = min(TOON_WORLD_BOTTOM - (HEIGHT - fy) / z, self.cy)
        return Cam(z, cx, cy)


HOME = Cam(1.0, *TOON_FOCUS)


def ease(u: float) -> float:
    """Smoothstep of `u` clamped to 0 to 1: 0 at 0, 1 at 1, flat at both ends."""
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def blend(a: Cam, b: Cam, e: float) -> Cam:
    """The camera a share `e` (0 to 1) of the way from `a` to `b`, each field linear."""
    return Cam(a.z + (b.z - a.z) * e, a.cx + (b.cx - a.cx) * e, a.cy + (b.cy - a.cy) * e)

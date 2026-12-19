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


def disc(layer: Layer, centre: Pt, radius: float, rgb: Rgb) -> None:
    """A filled circle."""
    raise NotImplementedError


def stroke(layer: Layer, points: Sequence[Pt], width: float, rgb: Rgb) -> None:
    """A polyline `width` px wide with round caps and joins (a chain of capsules). One point draws a
    disc of diameter `width`."""
    raise NotImplementedError


def polygon(layer: Layer, rings: Sequence[np.ndarray], rgb: Rgb) -> None:
    """Fill one or more closed rings (each an (n, 2) array of x, y px) by the even-odd rule, so a ring
    inside another is a hole."""
    raise NotImplementedError


def outline(layer: Layer, rings: Sequence[np.ndarray], width: float, rgb: Rgb) -> None:
    """Stroke each closed ring `width` px wide."""
    raise NotImplementedError

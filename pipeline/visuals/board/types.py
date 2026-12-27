"""Shared whiteboard types (Phase 3i, p3i-plan). Locked contract.

Everything a video shows is a list of `Mark`s in world px (x right, y down): a library function returns
marks for a moment, `ink.paint` is the only code that turns marks into pixels, and the checks read the
marks, not the pixels. Library functions are pure: the same arguments give the same marks (randomness
only from an explicit seed), so worker processes reproduce a frame exactly. A bad argument raises
toon.types.ToonError.
"""

from dataclasses import dataclass
from typing import Literal

import numpy as np
import numpy.typing as npt

Points = npt.NDArray[np.float64]
"""An (n, 2) array of x, y."""
Rgb = tuple[int, int, int]


@dataclass(frozen=True, eq=False)
class Mark:
    """One thing the pen or the brush leaves on the canvas.

    `fill`: `paths` are closed rings (the last point joins the first) filled together by the even-odd
    rule, so a ring inside another is a hole; `width` is unused.
    `line`: each path is an open polyline inked `width` world px wide. Its width on screen is
    `width` x zoom kept between BOARD_LINE_MIN_PX and BOARD_LINE_MAX_SCALE x `width`, so a zoom never
    makes a pen line vanish or turn into a bar.
    `body`: as `line`, but the width scales with the zoom without limits (limbs and their outlines)."""

    kind: Literal["fill", "line", "body"]
    paths: tuple[Points, ...]
    rgb: Rgb
    width: float = 0.0


@dataclass(frozen=True)
class View:
    """What the camera looks at: world point (x, y) stands on BOARD_FOCUS, `zoom` screen px a world px."""

    x: float
    y: float
    zoom: float


@dataclass(frozen=True)
class Key:
    """The camera is at `view` at video time `t` (seconds)."""

    t: float
    view: View


@dataclass(frozen=True, eq=False)
class Traced:
    """A painted object as vector rings, in sprite px with the origin at its bottom centre (so every y
    is at most 0). `silhouette` are the rings of its opaque shape, `ink` those of its black lines, both
    even-odd and largest first. `match` is how much of the sprite's ink the rings keep: intersection
    over union of the ink mask and the filled `ink` rings, 0 to 1."""

    w: float
    h: float
    silhouette: tuple[Points, ...]
    ink: tuple[Points, ...]
    match: float

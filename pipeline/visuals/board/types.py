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

from pipeline import constants as c
from pipeline.visuals.toon.types import ToonError

Points = npt.NDArray[np.float64]
"""An (n, 2) array of x, y."""
Rgb = tuple[int, int, int]
Box = tuple[float, float, float, float]
"""x0, y0, x1, y1 in world px, x0 <= x1 and y0 <= y1."""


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


@dataclass(frozen=True)
class Lettering:
    """One line of hand lettering in a drawing (ink.letters): `text` as given, lettered `size` world px
    high, its strokes inside `box`, which lies inside `frame`, the surface it is lettered on (a calendar's
    page under its band, a hull, a wall). The checks read these, not the strokes."""

    text: str
    box: Box
    size: float
    frame: Box


@dataclass(frozen=True, eq=False)
class Drawn:
    """What a library function returns for one moment.

    Library functions take `t`, seconds from the drawing's cue, and `length`, the seconds its beat
    lasts. Coordinates are world px: the caller passes where the drawing stands and how big it is.
    Nothing is drawn at t <= 0. The pen's work (`reveal`) is over at `done` seconds after the cue, and
    `done` <= min(BOARD_REVEAL_S, CRITIC_FRAME_AT x `length`). `t` may run far past `length`: a drawing
    stays and the camera may come back to it, so motion goes on and nothing disappears.

    `marks` in painting order; `box` holds every point of every mark (pen widths aside); `letterings`
    every lettering of the marks a check must read; `focus` the part a close camera frames (the named
    place on a globe), else None."""

    marks: tuple[Mark, ...]
    box: Box
    done: float
    letterings: tuple[Lettering, ...] = ()
    focus: Box | None = None


def reveal(t: float, length: float) -> float:
    """The pen's clock, for drawing on only (motion runs on plain `t`): t x max(1, BOARD_REVEAL_S /
    (CRITIC_FRAME_AT x length)). A reveal that takes BOARD_REVEAL_S on this clock is over by the critic's
    frame of any beat, a one second beat included. Raises ToonError for a length that is not over 0."""
    if length <= 0:
        raise ToonError(f"a beat needs a positive length, got {length}")
    return float(t * max(1.0, c.BOARD_REVEAL_S / (c.CRITIC_FRAME_AT * length)))


def done_at(length: float) -> float:
    """The cue-relative time at which `reveal` reaches BOARD_REVEAL_S: the `done` of a full reveal."""
    return c.BOARD_REVEAL_S / (reveal(1.0, length))

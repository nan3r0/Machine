"""Shared whiteboard types (Phase 3i, p3i-plan). Locked contract.

Everything a video shows is a list of `Mark`s in world px (x right, y down): a library function returns
marks for a moment, `ink.paint` is the only code that turns marks into pixels, and the checks read the
marks, not the pixels. Library functions are pure: the same arguments give the same marks (randomness
only from an explicit seed), so worker processes reproduce a frame exactly. A bad argument raises
toon.types.ToonError.
"""

from collections.abc import Callable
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


# The built scene (p3i-scene-contracts): layout.py makes it, checks.py reads it, render draws it.

Kind = Literal["scenery", "date", "place", "count", "object", "figure"]


@dataclass(frozen=True, eq=False)
class Thing:
    """One drawing of the built scene. `beat` is the plan beat that first names it (scenery: the first
    beat of its set). `cue` is the video time its drawing starts and `length` the seconds from `cue` to
    the end of that beat, the `length` its library function was called with, so its reveal ends by
    `cue` + CRITIC_FRAME_AT x `length`. `draw(t)` is the library function's Drawn at video time `t`
    (scenery as one Drawn: its depths in order, back first). `station` is the box of the beat that
    first names it, a set's whole box for scenery.

    For a count: `count` is the number the narration states (from the plan's words, not from the
    layout) and `cell` the marks of one copy, so a finished count has count x `cell` marks, copy i being
    marks[i x cell : (i + 1) x cell]; `cell` is 0 when the number is lettered (props.numeral). For a
    date, place or count, `said` is the text its Lettering shows or the globe's place. For a figure,
    `pose(t)` gives figure.joints at video time `t` as a dict of joint name to point and `height` is its
    Actor's height; None and 0 otherwise."""

    beat: int
    kind: Kind
    cue: float
    length: float
    draw: Callable[[float], Drawn]
    station: Box
    count: int = 0
    cell: int = 0
    said: str = ""
    pose: Callable[[float], dict[str, tuple[float, float]]] | None = None
    height: float = 0.0


@dataclass(frozen=True, eq=False)
class Scene:
    """A script's whole whiteboard: `things` in painting order (scenery first, then the rest in cue
    order), the camera `keys`, `beats` as (start, end) video seconds of each plan beat, then one more
    for the loop line, and `stations` one box a plan beat, each WIDTH x HEIGHT world px (the whole frame
    at zoom 1).
    `duration` is the video's length. `shows` holds, a plan beat, the indices into `things` of every
    thing that beat names, scenery left out: its own things and those it revisits (a revisited thing
    keeps the `beat` that first drew it). Built once in each render worker from the script, its timings
    and the traced drawings (closures do not pickle)."""

    things: tuple[Thing, ...]
    keys: tuple[Key, ...]
    beats: tuple[tuple[float, float], ...]
    stations: tuple[Box, ...]
    duration: float
    shows: tuple[tuple[int, ...], ...]


def seen(view: View) -> Box:
    """The world box the picture area shows at `view`: screen x SAFE_LEFT_PX to SAFE_RIGHT_PX, y
    SAFE_TOP_PX to BOARD_CAPTION_TOP, mapped through world = (screen - BOARD_FOCUS) / zoom + view."""
    fx, fy = c.BOARD_FOCUS
    return ((c.SAFE_LEFT_PX - fx) / view.zoom + view.x, (c.SAFE_TOP_PX - fy) / view.zoom + view.y,
            (c.SAFE_RIGHT_PX - fx) / view.zoom + view.x, (c.BOARD_CAPTION_TOP - fy) / view.zoom + view.y)


def screen(view: View) -> Box:
    """The world box the whole frame (0 to WIDTH, 0 to HEIGHT) shows at `view`."""
    fx, fy = c.BOARD_FOCUS
    return (-fx / view.zoom + view.x, -fy / view.zoom + view.y,
            (c.WIDTH - fx) / view.zoom + view.x, (c.HEIGHT - fy) / view.zoom + view.y)


def judged_at(scene: Scene, beat: int) -> float:
    """The video time of a plan beat's critic frame: CRITIC_FRAME_AT of the way through the beat, or
    later when one of the things it names finishes drawing later (a thing cued on the beat's last
    word), so every reveal of the beat is over in the frame. Always inside the beat, since a thing's
    reveal ends by CRITIC_FRAME_AT of the time from its cue to the beat's end."""
    start, end = scene.beats[beat]
    ends = [t.cue + t.draw(t.cue + c.BOARD_REVEAL_S).done for t in scene.things
            if t.beat == beat and t.kind != "scenery"]
    return max([start + c.CRITIC_FRAME_AT * (end - start), *ends])

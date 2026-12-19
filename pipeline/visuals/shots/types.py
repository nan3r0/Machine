"""Shared shot types (Phase 3h, p3h-contracts). Locked contract.

A layer is premultiplied RGBA float32, 0 to 255, shape (HEIGHT, WIDTH, 4). Every shot kind has one
drawer: `drawer(shot, t, ctx) -> Picture`, `t` seconds after the shot's cut. Drawers are pure: the
same shot, t and ctx give the same Picture (no unseeded randomness), so worker processes reproduce
frame_at exactly. Every SHOT_* time is read on the shot clock `look.shot_time(t, ctx.length)`, so a
short beat plays its whole reveal before its critic frame. A bad param (a cast id with no sprite, a
tint or place that does not exist) raises toon.types.ToonError, never KeyError.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

import numpy as np
import numpy.typing as npt

from pipeline.schema import WordTiming
from pipeline.visuals.toon.sprites import Sprite

Layer = npt.NDArray[np.float32]


@dataclass(frozen=True)
class Ctx:
    """What a drawer may read besides its shot: the cast sprites by id, each drawn cast id's tint
    name (a LOOK_TINTS key), the shot's length in seconds, and its words timed from the cut."""

    sprites: Mapping[str, Sprite]
    tints: Mapping[str, str]
    length: float
    words: Sequence[WordTiming]


@dataclass(frozen=True)
class Picture:
    """One shot's drawing at one time: `front` casts the hard shadow; `back`, when set, is an opaque
    or partly opaque backdrop drawn over the background gradient with no shadow (the act stage)."""

    front: Layer
    back: Layer | None = None


class Drawer(Protocol):
    def __call__(self, shot: Any, t: float, ctx: Ctx) -> Picture: ...


class Texter(Protocol):
    def __call__(self, shot: Any, start: float, end: float) -> list[str]: ...

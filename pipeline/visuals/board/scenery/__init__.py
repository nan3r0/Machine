"""Scenery sets (Phase 3i, task p3i-scenery; port of the seabed, water, weed, amphorae, coral and fish of
spike/toon/b9/sample.py on branch spike/b9-sample, without its two ropes). The detail bar is the
spike's seabed (docs/DESIGN.md). A set may be split into more files under this package. Contract:
signatures and docstrings are the Architect's.
"""

from dataclasses import dataclass
from typing import Literal

from pipeline.visuals.board.types import Box, Lettering, Mark

SetName = Literal["sea", "seabed", "land", "ice", "street", "room", "sky"]
SETS: tuple[SetName, ...] = ("sea", "seabed", "land", "ice", "street", "room", "sky")
PRINTABLE: frozenset[SetName] = frozenset({"sea", "seabed", "land", "ice", "street", "room"})
"""Sets with a large surface (a hull, a big rock, a wall) that can carry CHANNEL_PRINT."""


@dataclass(frozen=True, eq=False)
class Scenery:
    """A set at one moment. `depths` are its marks in groups from the back to the front, painted in that
    order; `free` one box a station, left to right, that no line or body mark enters, for the beat's
    subject; `ground` the y the figure stands on (the sand, the floor, the street; the water line for
    sea, the bottom of the box for sky). `box`, `done` and `letterings` as in types.Drawn."""

    depths: tuple[tuple[Mark, ...], ...]
    free: tuple[Box, ...]
    ground: float
    box: Box
    done: float
    letterings: tuple[Lettering, ...] = ()


def scenery(name: SetName, box: Box, stations: int, t: float, length: float, seed: int = 0,
            print_name: bool = False) -> Scenery:
    """The set `name` filling `box`, which neighbouring beats share: `stations` equal columns side by side,
    the camera travelling inside it. At least BOARD_SET_DEPTHS depths (each with marks from `done`),
    several different things drawn to the spike's detail and at least BOARD_SET_COLOURS colours, from
    BOARD_PALETTE and BOARD_INK only (no BOARD_ACCENT). Something moves in every second (water, weed,
    fish, clouds, smoke). Free box i lies inside column i, at least BOARD_FREE_SHARE of its width and of
    the box's height; no rope or line crosses it. Every point inside `box`, at most BOARD_POINTS_MAX
    points for up to 3 stations; the same arguments give the same marks, and `seed` varies the details.
    Drawn on over the reveal as types.Drawn says.
    With `print_name` the set letters CHANNEL_PRINT, one Lettering a word in order, all one size, on a
    large filled surface of its own (its frame), outside every free box, and no later mark covers it.
    That surface is part of the set, drawn the same with or without `print_name`, never a sign added
    to carry the name.
    Raises ToonError for an unknown set, `stations` under 1, or `print_name` for a set not in
    PRINTABLE."""
    raise NotImplementedError

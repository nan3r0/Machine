"""Scenery sets (Phase 3i, task p3i-scenery; port of the seabed, water, weed, amphorae, coral and fish of
spike/toon/b9/sample.py on branch spike/b9-sample, without its two ropes). The detail bar is the
spike's seabed (docs/DESIGN.md). A set may be split into more files under this package. Contract:
signatures and docstrings are the Architect's.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from pipeline.visuals.board.scenery import air, ice, kit, land, room, sea, seabed, street
from pipeline.visuals.board.types import Box, Lettering, Mark, done_at
from pipeline.visuals.toon.types import ToonError

SetName = Literal["sea", "seabed", "land", "ice", "street", "room", "sky"]
SETS: tuple[SetName, ...] = ("sea", "seabed", "land", "ice", "street", "room", "sky")
PRINTABLE: frozenset[SetName] = frozenset({"sea", "seabed", "land", "ice", "street", "room"})
"""Sets with a large surface (a hull, a big rock, a wall) that can carry CHANNEL_PRINT."""
BUILDERS: dict[str, Callable[[kit.Sketch, kit.Plan], None]] = {
    "seabed": seabed.seabed, "sea": sea.sea, "sky": air.sky, "land": land.land, "ice": ice.ice,
    "street": street.street, "room": room.room}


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
    the box's height; no rope or line crosses it. In an outdoor set (sea, sky, land, ice, street) the
    topmost fill at every point of the upper half of each free box, EDGE px inside its sides and top,
    and at every point of its middle column from EDGE px under its top down to its bottom, is the set's
    sky (the first fill of depth 0), so a close view of the subject shows sky behind it, a standing
    figure included
    (p3i-look-land: the land set's ridges dipped only to 2 x EDGE under the free box's top, and a resting
    view at zoom 1.55, its top 52 px under the free box's top, was flat green); and in every set but sky
    the topmost fill at each point of the ground line, every 20 px from EDGE px inside the box's left
    side to EDGE px inside its right side, and 3 px under
    `ground`, is not that sky, so no sky shows under the ground (p3i-look-contracts: the land set's
    far ridge filled the whole view and a sliver of sky showed under the figure's feet). Neighbouring
    sets meet without a seam: every point 0.5 px inside each edge of `box` lies under a fill, so two
    sets side by side or one above the other show no paper between them; and in every set but sky, at
    every moment after `done`, one path of a line of the ground (its contour, the floor line, the water
    line) runs from one side edge to the other, each end inside the box, within 1 px of its side edge
    and within 1 px of `ground`, so the ground lines of two neighbours in a row join
    (p3i-look-contracts round 1: a glide from one set to the next showed a gap in the floor line,
    since kit.earth's contour stopped EDGE px short of each side and rolled off `ground`). Every point
    inside `box`, at most BOARD_POINTS_MAX
    points for up to 3 stations; the same arguments give the same marks, and `seed` varies the details.
    Drawn on over the reveal as types.Drawn says.
    With `print_name` the set letters CHANNEL_PRINT, one Lettering a word in order, all one size, on a
    large filled surface of its own (its frame), outside every free box, and no later mark covers it.
    That surface is part of the set, drawn the same with or without `print_name`, never a sign added
    to carry the name.
    Raises ToonError for an unknown set, `stations` under 1, or `print_name` for a set not in
    PRINTABLE."""
    if name not in SETS:
        raise ToonError(f"unknown scenery set {name!r}")
    if stations < 1:
        raise ToonError(f"a set needs at least one station, got {stations}")
    if print_name and name not in PRINTABLE:
        raise ToonError(f"the {name} set has no surface for the channel's name")
    done = done_at(length)
    p = kit.plan(box, stations)
    ground = box[3] if name == "sky" else p.ground
    if t <= 0:
        return Scenery(tuple(() for _ in range(kit.DEPTHS)), p.free, ground, box, done)
    sk = kit.Sketch(seed, t, print_name)
    BUILDERS[name](sk, p)
    return Scenery(sk.depths(kit.share_at(t, length)), p.free, ground, box, done, tuple(sk.letterings))

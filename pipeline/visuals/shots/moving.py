"""Shots built on a movement or a reveal (Phase 3h, task p3h-shots-b): locate, timeline, xray, crack,
travel.

Each drawer follows shots.types.Drawer (see posed.py). A cast id with no sprite, or a place not in
assets/geo/world.json, raises ToonError. Contract: signatures and docstrings are the Architect's.
"""

from pipeline.schema import CrackShot, LocateShot, TimelineShot, TravelShot, XrayShot
from pipeline.visuals.shots.types import Ctx, Picture


def locate(shot: LocateShot, t: float, ctx: Ctx) -> Picture:
    """A globe in numpy (toon.globe.find and toon.globe.paths rings, filled with shots.draw): sea
    LOOK_RGB["xray"], land a LOOK_LAND fill, outlines LOOK_RGB["line"], turning to the place and
    zooming in; the place's country (and region) filled LOOK_TINTS["gold"] and outlined in
    LOOK_RGB["text"]. Never dust."""
    raise NotImplementedError


def timeline(shot: TimelineShot, t: float, ctx: Ctx) -> Picture:
    """A calendar page drawn in numpy (flat fill, outline) that enters and, when `end` is set, flips
    once toward the end date. The dates themselves are text (`timeline_texts`)."""
    raise NotImplementedError


def timeline_texts(shot: TimelineShot, start: float, end: float) -> list[str]:
    """ASS Dialogue events on the calendar page at SHOT_TEXT_SIZE: `start` from `start`, then, when
    `end` is set, `end` from the flip until `end`; ASS-escaped. Every event lies within [start, end]."""
    raise NotImplementedError


def xray(shot: XrayShot, t: float, ctx: Ctx) -> Picture:
    """`inner` shows at SHOT_XRAY_INNER_SHARE of the shell's width; the shell closes over it as two
    halves over SHOT_XRAY_CLOSE_S; a LOOK_RGB["scan"] line sweeps down over SHOT_XRAY_SCAN_S and the
    shell it has passed turns flat LOOK_RGB["xray"] with the inner subject visible inside."""
    raise NotImplementedError


def crack(shot: CrackShot, t: float, ctx: Ctx) -> Picture:
    """The subject's crack (its Sprite.piece split) grows and the two parts move apart over
    SHOT_CRACK_S, leaving a clear gap between them; `inner`, when set, shows in the gap."""
    raise NotImplementedError


def travel(shot: TravelShot, t: float, ctx: Ctx) -> Picture:
    """The subject moves in `direction` at SHOT_TRAVEL_PX_S (it enters from the opposite side), so its
    middle at a later t lies further that way."""
    raise NotImplementedError

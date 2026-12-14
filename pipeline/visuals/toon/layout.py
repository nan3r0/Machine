"""Toon layout: members, places, motion states and camera shots (contract; p3g-layout implements it).

The spike's render.py at e2c22e7 (Member, spans, layout, base_y, State, state, moving, Shot,
shots_for, shot_cams, settle, Scene.fit), with every number from constants.py and no Scene: what the
spike read from a Scene comes in as arguments, so this module tests alone. Deltas from the spike:
- no slide trail (owner 2026-12-11): subject boxes, follow zoom and slider speed ignore it;
- three motions more, `tap`, `spin` and `colour` (owner T8, 2026-12-12; constants.py "New motions");
- `fit` refuses a layout under TOON_FILL_MIN (writer-retry plan, wave 6);
- `colour` on a character is refused, so the accent never lands on a person or an animal (M3 bar 3).

World px are frame px of the home camera (types.HOME). A segment is (start s, motion, frame) from a
beat; a member's segments are in start order.
"""

import random
from collections.abc import Callable
from dataclasses import dataclass, field

from pipeline.constants import TOON_MOVE_DT, TOON_X_RANGE
from pipeline.visuals.toon.sprites import Sprite
from pipeline.visuals.toon.types import Cam, Rect

Seg = tuple[float, str, str]


@dataclass
class Inst:
    """One copy of a member at rest: bottom centre (x, y) and height in world px, phase 0 to 1 (offsets
    periodic motions), and `off`, the [start, end) spans of shots that leave it out."""

    x: float
    y: float
    height: float
    phase: float
    off: list[tuple[float, float]] = field(default_factory=list)


@dataclass
class Member:
    """A cast member in one scene. `kind` is the cast's ("object" or "character"). `hidden_until` and
    `gone_at` bound when it shows; `fill_at` (a grid) holds when each instance turns accent; `taps`, the
    knock times of its tap segments (`tap_knocks`, set by the scene); `speed`, a slider's px per s
    (`set_speed`); `drop_max`, how far a crack piece may drop, world px."""

    id: str
    place: str
    count: int
    accent: bool
    kind: str
    sprite: Sprite
    insts: list[Inst] = field(default_factory=list)
    segs: list[Seg] = field(default_factory=list)
    hidden_until: float = -1.0
    gone_at: float = float("inf")
    fill_at: list[float] = field(default_factory=list)
    taps: list[float] = field(default_factory=list)
    speed: float = 0.0
    drop_max: float = float("inf")

    @property
    def slides(self) -> bool:
        """Whether any segment is in TOON_SLIDES."""
        raise NotImplementedError("p3g-layout")

    def width(self, inst: Inst) -> float:
        """The instance's width: its height times the sprite's w / h."""
        raise NotImplementedError("p3g-layout")

    def foot(self, inst: Inst) -> float:
        """The instance's foot width: its height times the sprite's foot_w / h."""
        raise NotImplementedError("p3g-layout")

    def seg_at(self, t: float) -> Seg | None:
        """The last segment starting at or before `t`, None before the first."""
        raise NotImplementedError("p3g-layout")


@dataclass
class State:
    """Where an instance is at one moment, world px: bottom centre (x, y), scale, rot (rad, clockwise on
    screen, about the bottom centre), tone (sprites.TONES: "plain", "accent" or "ghost"), crack stages
    shown, and `piece`, the crack piece's (tilt rad, drop px) or None."""

    x: float
    y: float
    scale: float
    rot: float
    tone: str
    crack: int
    piece: tuple[float, float] | None

    def key(self) -> tuple[float, ...]:
        """The numbers `moving` compares: (x, y, scale x 100, rot x 100, tilt x 100, drop, crack), tilt
        and drop 0 without a piece."""
        raise NotImplementedError("p3g-layout")


def union(boxes: list[Rect]) -> Rect:
    """The smallest box holding every box. Raises ValueError when `boxes` is empty."""
    raise NotImplementedError("p3g-layout")


def staggered(members: list[Member]) -> bool:
    """Exactly two members, one in TOON_UPPER and one not."""
    raise NotImplementedError("p3g-layout")


def spans(members: list[Member], right: float = TOON_X_RANGE[1]) -> dict[str, tuple[float, float]]:
    """Each member's (left x, width) in TOON_X_RANGE; a TOON_UPPER member's room ends at `right` (clear of
    the THEORY tag; the default is TOON_X_RANGE's right end). Staggered: each takes the width its count
    needs at the TOON_SUBJECT_MAX_SHARE caps (over TOON_WIDTH_FILL, over 1 - TOON_SLIDE_ROOM for a
    slider), the upper from the left, the lower to the right. Two others: side by side, shares by count x
    aspect, a slider on the right. More: members sharing a place split its width in member order."""
    raise NotImplementedError("p3g-layout")


def base_y(place: str, height: float, water: bool, depth: float) -> float:
    """World y of an instance's bottom edge (constants.py "Layout"); `depth` 0 to 1 is a grid row's
    place down TOON_GROUND_BAND (0: one row, standing TOON_GROUND_FOOT_GAP over the band's foot)."""
    raise NotImplementedError("p3g-layout")


def layout(
    members: list[Member], water: bool, rng: random.Random, top: float, size: float = 1.0,
    right: float = TOON_X_RANGE[1],
) -> None:
    """Set every member's `insts`, sorted by y, from its span (`spans`). A row up to TOON_ROW_MAX, else a
    grid (constants.py "Layout"). A slider keeps the right TOON_SLIDE_ROOM of its span free. A hero (the
    only member, one instance) takes the largest of TOON_HERO_TRIES heights from TOON_HERO_SCALE x its
    place height down that keeps its top at or under `top` and its bottom at or over TOON_SUBJECT_BOTTOM.
    Two or more members are capped at TOON_SUBJECT_MAX_SHARE; staggered ones both take the larger place
    height and the lower stands TOON_STAGGER_GAP under the upper's lowest bottom. `size` scales every
    place height. Instance phases come from `rng`, so a seed repeats the layout."""
    raise NotImplementedError("p3g-layout")


def fit(
    members: list[Member], water: bool, rng: random.Random, region: tuple[float, float],
    right: float = TOON_X_RANGE[1],
) -> Cam:
    """Lay the members out (`layout`, top region[0]) at the size, within TOON_FIT_SIZE, that brings their
    rest extent toward TOON_FIT_FILL of the region's height (up to TOON_FIT_TRIES tries, stopping when
    size no longer moves the extent), and return the home camera that centres them in the region (a group
    taller than it keeps its top on the region's top). Raises ToonError naming the members when their
    extent fills under TOON_FILL_MIN of the region's height and under TOON_FILL_MIN of TOON_X_RANGE's
    width."""
    raise NotImplementedError("p3g-layout")


def slide_time(m: Member, t: float) -> float:
    """Seconds `m` has slid by `t`: the time inside its TOON_SLIDES segments, a shove starting
    TOON_CRACK_GROW_S late (once its ice has cracked)."""
    raise NotImplementedError("p3g-layout")


def set_speed(m: Member, end: float) -> None:
    """Set a slider's speed so the instance closest to the right end has its front edge TOON_EDGE_PX
    inside TOON_X_RANGE at `end` (the scene's end); 0 when it has no room or never slides."""
    raise NotImplementedError("p3g-layout")


def tap_knocks(t0: float, t1: float, count: int | None) -> list[float]:
    """Knock times of a tap segment from the cue `t0` to the next beat `t1`: `count` knocks (1 when None,
    capped at TOON_TAP_KNOCKS_MAX) TOON_TAP_S apart from t0, dropping any at or after t1. The scene
    passes the counter value of a "counter" scene when it is a whole number from 1 up, else None."""
    raise NotImplementedError("p3g-layout")


def state(m: Member, k: int, t: float) -> State | None:
    """Instance `k`'s state at `t`, or None while hidden (before hidden_until, from gone_at, inside an
    `off` span). Tone: "accent" for an accent member (a grid: from its fill_at), "ghost" in a theory
    segment. Motions per constants.py "Motions" and "New motions": appear, drift, bob, fall, rise, pulse,
    shake, sway, crack (stages ceil(SPRITE_CRACK_STEPS x u / TOON_CRACK_GROW_S), then the piece, its drop
    at most drop_max), slide and shove (x += speed x slide_time), tap (rot from the nearest knock in
    `taps`), spin (rot 2 pi u / TOON_SPIN_S, x and y moved so the body's centre stays put), colour (tone
    "accent" from the cue, scale bump as appear's over TOON_COLOUR_S). Still and spread change nothing.
    Last, x shifts so the silhouette (home camera) stays inside TOON_X_RANGE. Raises ToonError for a
    colour segment on a "character" member."""
    raise NotImplementedError("p3g-layout")


def body_rect(m: Member, inst: Inst, s: State, cam: Cam) -> Rect:
    """Screen box of the sprite at state `s`, turned with it, without its crack piece."""
    raise NotImplementedError("p3g-layout")


def piece_rect(m: Member, inst: Inst, s: State, cam: Cam) -> Rect:
    """Screen box of the crack piece at state `s` (s.piece set), tilted about the sprite's pivot_x on its
    bottom row and dropped."""
    raise NotImplementedError("p3g-layout")


def silhouette(m: Member, inst: Inst, s: State, cam: Cam) -> list[Rect]:
    """`body_rect`, plus `piece_rect` when the state has a piece."""
    raise NotImplementedError("p3g-layout")


def entering(m: Member, t: float) -> bool:
    """Whether `m` is still coming in from off frame: inside the first TOON_ENTERS seconds of a fall or
    rise segment."""
    raise NotImplementedError("p3g-layout")


def moving(m: Member, t: float, dt: float = TOON_MOVE_DT) -> bool:
    """Whether any instance changes over [t, t + dt]: a spread segment, a shove still cracking, shown
    becoming hidden or back, or two of 5 even samples whose keys differ by over TOON_MOVE_EPS."""
    raise NotImplementedError("p3g-layout")


def subject_box(m: Member, k: int, t: float) -> Rect | None:
    """World box of instance `k`'s silhouette at `t`; None while hidden or entering."""
    raise NotImplementedError("p3g-layout")


def may_leave_out(m: Member, i: int, shot: "Shot", times: list[float], ghost: bool) -> bool:
    """Whether `shot` may leave out instance `i` of `m`: never a member cued inside the shot (not its
    target), and never a ghost instance unless the shot's subject is a ghost (`ghost`)."""
    raise NotImplementedError("p3g-layout")


@dataclass
class Shot:
    """One camera shot over [t0, t1): kind in TOON_CAMERAS or "globe", its target (None for the globe),
    and `auto` for a shot the renderer added in a long gap."""

    t0: float
    t1: float
    kind: str
    target: Member | None
    auto: bool


def shots_for(
    members: list[Member], beats: list[tuple[float, str, str]], a: float, b: float,
    globe_span: tuple[float, float] | None,
) -> list[Shot]:
    """The scene's shots over [a, b). Cuts: a wide on the accent member (else the first) at `a`, each beat
    (time, camera, subject id), and the globe span (beats inside it are dropped; after it the last of them
    resumes). Of marks at one time the last wins. A gap over TOON_SHOT_MAX_S is split evenly into shots of
    at most that; each added shot frames the moving target (else the first moving member) through detail,
    pull_out and follow in turn, or, when none moves, a detail after a wide (only on a shown subject) and
    else a wide."""
    raise NotImplementedError("p3g-layout")


def fit_z(z: float, boxes: list[Rect], region: tuple[float, float]) -> float:
    """`z`, lowered so the widest and tallest of `boxes` fit TOON_X_RANGE's width and the region's height;
    never under 1."""
    raise NotImplementedError("p3g-layout")


def aimed(z: float, box: Rect, region: tuple[float, float]) -> Cam:
    """Zoom `z` with the box's centre on the screen at the region's middle height (x on TOON_FOCUS)."""
    raise NotImplementedError("p3g-layout")


def shot_cams(
    shot: Shot, k_i: int, frames: list[int], z: float, region: tuple[float, float], home: Cam,
) -> dict[int, Cam]:
    """The cameras of a detail, pull_out or follow shot on instance `k_i` of its target, per frame index
    (time = index / FPS), at most zoom `z`. A detail holds one camera on the instance's whole path; a
    pull_out starts on it and eases home over TOON_PULL_S, advancing only in frames where the target
    moves; a follow tracks it, damped by TOON_FOLLOW_TAU, never zoomed past what its box allows now and
    shifted so the box stays inside TOON_X_RANGE's width. `home` for every frame when the box never
    shows."""
    raise NotImplementedError("p3g-layout")


def settle(
    shot: Shot, k_i: int, frames: list[int], region: tuple[float, float], home: Cam,
    keeps: Callable[[dict[int, Cam]], bool],
) -> dict[int, Cam]:
    """The shot's clamped cameras at the largest zoom (TOON_FOLLOW_Z for a follow, else TOON_DETAIL_Z,
    retrying TOON_ZOOM_STEP below the widest camera of the last try) for which `keeps` (the scene's
    whole-and-clear test, which may record leave-outs) is true; `home` for every frame when no zoom over
    1 passes."""
    raise NotImplementedError("p3g-layout")

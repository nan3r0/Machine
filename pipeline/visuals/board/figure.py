"""The cartoon figure (Phase 3i, task p3i-figure; port of `person` and its poses of spike/toon/b9/sample.py
on branch spike/b9-sample). One body for every person: a big round head, dot eyes and brows, a coat,
jointed arms and legs with an ink outline, a hat when the outfit has one, the same proportions in every
outfit. The mouth never talks. Colours come from BOARD_PALETTE and BOARD_INK; shape coordinates are drawing
data here, as the glyphs are in ink.py. `ik` and `rot` are ported from shots/act.py and act_figure.py
(git 6a1d63d). Contract: signatures and docstrings are the Architect's.
"""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Literal, NamedTuple

import numpy as np
import numpy.typing as npt

from pipeline import constants as c
from pipeline.visuals.board import ink
from pipeline.visuals.board.types import Box, Drawn, Mark, Points, Rgb, done_at, reveal
from pipeline.visuals.toon.types import ToonError, ease

Pt = tuple[float, float]
_Vec = npt.NDArray[np.float64]
Outfit = Literal["detective", "sailor", "diver", "doctor", "plain"]
Action = Literal["walk", "point", "react", "carry", "sit", "wave", "swim", "look"]
Face = Literal["calm", "smile", "shock"]
JOINTS = ("neck", "hip", "back_shoulder", "back_elbow", "back_hand", "front_shoulder", "front_elbow",
          "front_hand", "back_knee", "back_foot", "front_knee", "front_foot")

# Drawing data, in figure units (the spike's): y down from the hip, 546 from sole to the top of the head.
# Times are seconds. They belong to the figure's drawing and motion, not to the channel's numbers.
_FULL, _HIP = 546.0, 242.0
_LEG, _ARM1, _ARM2, _SHOE_H = 125.0, 105.0, 100.0, 16.0
_SHOULDER_X, _SHOULDER_Y, _NECK_Y, _HEAD_Y = 48.0, -160.0, -174.0, -238.0
_HEAD_R, _HAND_R, _OUTLINE = 66.0, 16.0, 16.0
_SIT_HIP = 132.0
_EASE_S, _SIT_S, _SETTLE_S, _SWAY_S, _GLANCE_S, _STRIDE = 0.35, 0.5, 0.3, 1.4, 2.6, 300.0
_FIELDS = ("hip", "lean", "bf_x", "bf_lift", "ff_x", "ff_lift", "bh_x", "bh_y", "fh_x", "fh_y", "spin",
           "gaze")
_COAT_EDGE = 9.0

_Shape = tuple[str, tuple[Pt, ...]]
_Stroke = tuple[str, float, tuple[Pt, ...]]
_Band = tuple[str, float, float]


@dataclass(frozen=True)
class _Look:
    """Palette names (or "ink") of an outfit: its colours, the bands across the coat (colour, width, height),
    other trim strokes, its hat shapes and the colour of a helmet's ring."""

    coat: str
    sleeve: str
    pants: str
    shoes: str
    bands: tuple[_Band, ...] = ()
    trim: tuple[_Stroke, ...] = ()
    hat: tuple[_Shape, ...] = ()
    ring: str | None = None


_STRIPES = tuple(("blue", 14.0, y) for y in (-130.0, -90.0, -50.0, -10.0))
_LOOKS: dict[Outfit, _Look] = {
    "detective": _Look("lilac", "lilac", "navy", "leather", (("leather", 20, -6),),
                       (("ink", 7, ((0, -44), (0, 36))),), (
        ("leather", ((-48, -296), (-44, -348), (-16, -360), (20, -360), (44, -348), (48, -296))),
        ("leather", ((-92, -284), (-52, -302), (52, -302), (92, -284), (52, -276), (-52, -276))))),
    "sailor": _Look("white", "blue", "blue", "charcoal", _STRIPES, (), (
        ("white", ((-60, -282), (-56, -318), (0, -334), (56, -318), (60, -282))),
        ("blue", ((-66, -280), (66, -280), (64, -296), (-64, -296))))),
    "diver": _Look("brass", "brass", "brass_dark", "slate", (("brass_dark", 20, -6),), (),
                   (("brass", ((-70, -168), (70, -168), (84, -130), (-84, -130))),), "brass"),
    "doctor": _Look("white", "white", "grey", "charcoal", (), (
        ("slate", 6, ((-20, -170), (-26, -122), (-8, -78), (0, -62))),
        ("slate", 6, ((20, -170), (26, -122), (8, -78), (0, -62))))),
    "plain": _Look("moss", "moss", "slate", "charcoal"),
}
_TORSO = ((-44, -174), (44, -174), (58, -40), (66, 40), (-66, 40), (-58, -40))
_SHOE = ((-14, -10), (14, -8), (40, 8), (40, 16), (-16, 16))


def _coat_half(y: float) -> float:
    """Half the coat's width at figure height `y` (its right edge, from `_TORSO`)."""
    right = _TORSO[1:4]
    return float(np.interp(y, [p[1] for p in right], [p[0] for p in right]))


def rot(p: Pt, a: float) -> Pt:
    """`p` turned `a` radians about (0, 0); with y down a positive angle turns clockwise on screen."""
    return (p[0] * math.cos(a) - p[1] * math.sin(a), p[0] * math.sin(a) + p[1] * math.cos(a))


def ik(root: Pt, target: Pt, l1: float, l2: float, bend: int = 1) -> tuple[Pt, Pt]:
    """Two-bone chain from `root`: (joint, end). Out of reach the chain stretches straight at `target`.
    `bend` +1 puts the joint clockwise of the root-to-target ray on screen, y down (an elbow below a
    forward arm), -1 on the other side (a knee in front of a downward leg)."""
    dx, dy = target[0] - root[0], target[1] - root[1]
    d = math.hypot(dx, dy)
    if d < 1e-9:
        dx, dy, d = 1.0, 0.0, 1.0
    ux, uy = dx / d, dy / d
    if d >= l1 + l2:
        return (root[0] + ux * l1, root[1] + uy * l1), (root[0] + ux * (l1 + l2), root[1] + uy * (l1 + l2))
    along = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
    off = math.sqrt(max(l1 * l1 - along * along, 0.0)) * bend
    return (root[0] + ux * along - uy * off, root[1] + uy * along + ux * off), (root[0] + dx, root[1] + dy)


@dataclass(frozen=True)
class Actor:
    """Who the figure is and what it does in one beat. It stands with its soles on `ground` at `x` (for a
    walk or carry, `x` is the middle of its path), `height` world px from sole to the top of the head
    (no hat), facing right for `facing` 1 and mirrored for -1. `seed` varies its blink."""

    outfit: Outfit
    action: Action
    x: float
    ground: float
    height: float
    face: Face = "calm"
    facing: Literal[1, -1] = 1
    seed: int = 0


@dataclass(frozen=True)
class Pose:
    """The figure's joints at one moment, world px: `joints` has every name in JOINTS; a foot is the
    sole under the ankle. `head` is the head's centre and `head_r` its radius, `hand_r` a hand's."""

    joints: dict[str, Pt]
    head: Pt
    head_r: float
    hand_r: float


class _Turn(NamedTuple):
    """How the figure is turned: the upper body (lean and spin), the whole body (spin, a swim only) and
    how far the face has slid sideways across the head."""

    upper: float
    spin: float
    gaze: float


def _sway(t: float, amp: float = 40.0) -> float:
    return amp * math.sin(2 * math.pi * t / _SWAY_S)


def _vec(**kw: float) -> _Vec:
    """A stance as the numbers of _FIELDS: figure units, hands from their shoulders, feet from their hip
    sides; the standing figure unless told otherwise."""
    base = {"hip": _HIP, "bf_x": -30.0, "ff_x": 30.0, "bh_x": -70.0, "bh_y": 185.0, "fh_x": 70.0,
            "fh_y": 185.0}
    base.update(kw)
    return np.array([base.get(f, 0.0) for f in _FIELDS], np.float64)


def _look(t: float) -> _Vec:
    """Standing and looking about: the face slides across the head, the body leans and the back hand sways."""
    glance = math.sin(2 * math.pi * t / _GLANCE_S)
    return _vec(lean=0.03 + 0.07 * glance, bh_x=-70 + _sway(t), gaze=-14 + 22 * glance)


def _gait(t: float, phase: float, amp: float, carrying: bool) -> _Vec:
    """The step cycle at `phase`, `amp` of the way from standing to full stride. Phase pi / 2 has both feet
    down and widest apart."""
    f, b = math.sin(phase), math.sin(phase + math.pi)
    lift_f, lift_b = max(0.0, math.cos(phase)), max(0.0, -math.cos(phase))
    bounce = math.cos(2 * phase)
    if carrying:
        hands = {"bh_x": 98.0, "bh_y": 78 + _sway(t), "fh_x": 128.0, "fh_y": 62 + _sway(t)}
        rest = _vec(hip=240, lean=-0.1, **hands)
        step = _vec(hip=240 + 4 * bounce, lean=-0.1, bf_x=50 * b, bf_lift=28 * lift_b, ff_x=50 * f,
                    ff_lift=28 * lift_f, **hands)
    else:
        rest = _look(t)
        step = _vec(hip=244 + 5 * bounce, lean=0.05, bf_x=65 * b, bf_lift=36 * lift_b, ff_x=65 * f,
                    ff_lift=36 * lift_f, bh_x=55 * f, bh_y=182, fh_x=55 * b, fh_y=182)
    return rest + (step - rest) * amp


def _stance(action: Action, t: float, phase: float, amp: float) -> _Vec:
    """The action's stance `t` seconds after the cue. Every one keeps some joint moving for ever."""
    k = ease(t / _EASE_S)
    if action in ("walk", "carry"):
        return _gait(t, phase, amp, action == "carry")
    if action == "point":
        return _vec(lean=0.05 * k, bh_x=-70 + _sway(t), fh_x=70 + 125 * k, fh_y=185 - 225 * k)
    if action == "wave":
        return _vec(lean=0.03, fh_x=70 + (45 + 45 * math.sin(9 * t)) * k, fh_y=185 - 305 * k)
    if action == "react":
        hop = 70 * abs(math.sin(math.pi * t / 1.1))
        return _vec(hip=_HIP - 8 * k + 0.6 * hop, lean=-0.26 * k, bf_x=-42, bf_lift=hop, ff_x=42, ff_lift=hop,
                    bh_x=-70 + 12 * k, bh_y=185 - 353 * k, fh_x=70 - 8 * k, fh_y=185 - 363 * k)
    if action == "sit":
        k = ease(t / _SIT_S)
        return _vec(hip=_HIP - (_HIP - _SIT_HIP) * k, lean=0.03, bf_x=-30 + 168 * k, ff_x=30 + 145 * k,
                    bh_x=-70 + 166 * k, bh_y=185 - 45 * k, fh_x=70 + 55 * k, fh_y=185 - 55 * k + _sway(t) * k)
    if action == "swim":
        kick, stroke = 8 * t, math.sin(4 * t)
        arm_y = -40 - 110 * abs(stroke)
        return _vec(hip=160, spin=0.15 + 0.35 * math.sin(1.6 * t), bf_x=-20 + 55 * math.sin(kick),
                    bf_lift=40 + 40 * math.cos(kick), ff_x=20 - 55 * math.sin(kick),
                    ff_lift=40 - 40 * math.cos(kick), bh_x=-150 - 60 * stroke, bh_y=arm_y,
                    fh_x=150 + 60 * stroke, fh_y=arm_y)
    return _look(t)


def _solve(actor: Actor, t: float, length: float) -> tuple[Pose, _Turn]:
    """The pose with the figure facing right, and how it is turned."""
    if not actor.height > 0 or not length > 0:
        raise ToonError(f"a figure needs a positive height and length, got {actor.height} and {length}")
    s = actor.height / _FULL
    walking = actor.action in ("walk", "carry")
    span = c.BOARD_WALK_SPAN * actor.height
    travelled = min(max(c.BOARD_WALK_SPEED * actor.height * t, 0.0), span) if walking else 0.0
    phase = math.pi / 2 + 2 * math.pi * travelled / s / _STRIDE
    amp = 1 - ease((t - c.BOARD_WALK_SPAN / c.BOARD_WALK_SPEED) / _SETTLE_S) if walking else 1.0
    stance = (float(v) for v in _stance(actor.action, t, phase, amp))
    hip_h, lean, bfx, bfl, ffx, ffl, bhx, bhy, fhx, fhy, spin, gaze = stance
    hip = (actor.x - span / 2 + travelled if walking else actor.x, actor.ground - hip_h * s)
    upper = lean + spin

    def at(x: float, y: float, turn: float) -> Pt:
        rx, ry = rot((x, y), turn)
        return (hip[0] + rx * s, hip[1] + ry * s)

    placed: dict[str, Pt] = {"hip": hip, "neck": at(0, _NECK_Y, upper)}
    sides = (("back", -1, (bhx, bhy), bfx, bfl), ("front", 1, (fhx, fhy), ffx, ffl))
    for side, sign, hand, foot_x, lift in sides:
        shoulder = at(sign * _SHOULDER_X, _SHOULDER_Y, upper)
        target = (shoulder[0] + hand[0] * s, shoulder[1] + hand[1] * s)
        # The back arm bends away from the head when it reaches up or back (the elbow clockwise of the ray
        # would run into the head); every other arm hangs or holds below its ray.
        bend = -1 if side == "back" and actor.action in ("react", "swim") else 1
        elbow, end = ik(shoulder, target, _ARM1 * s, _ARM2 * s, bend)
        root = at(sign * 16, 0, spin)
        knee, ankle = ik(root, at(sign * 16 + foot_x, hip_h - _SHOE_H - lift, spin), _LEG * s, _LEG * s, -1)
        placed |= {f"{side}_shoulder": shoulder, f"{side}_elbow": elbow, f"{side}_hand": end,
                   f"{side}_knee": knee, f"{side}_foot": (ankle[0], ankle[1] + _SHOE_H * s)}
    return Pose(placed, at(0, _HEAD_Y, upper), _HEAD_R * s, _HAND_R * s), _Turn(upper, spin, gaze)


def _mirror_pt(p: Pt, x: float) -> Pt:
    return (2 * x - p[0], p[1])


def joints(actor: Actor, t: float, length: float) -> Pose:
    """Where the joints are `t` seconds after the cue in a beat of `length` seconds. The outfit and the
    face change nothing here: the same proportions in every outfit. Motion runs on plain `t`, also past
    `length`. Rules:
    - In every one second window of the beat some joint moves at least BOARD_MOVE_SHARE x height.
    - No hand, and no forearm (elbow to hand), comes within `head_r` + `hand_r` of the head's centre,
      and no upper arm (shoulder to elbow) within `head_r`.
    - Except in a swim, no sole is ever below `ground`, and except in a react's hop the lower sole is on
      it; a sit rests on a stool drawn with the figure.
    - The top of the head is about `height` above `ground` when the figure stands.
    - A walk or carry starts BOARD_WALK_SPAN x height / 2 behind `x` (against `facing`), moves forward at
      BOARD_WALK_SPEED x height a second, and acts on the spot once BOARD_WALK_SPAN / 2 x height past
      `x`. A carry's hands hold the load in front of the chest.
    - `facing` -1 mirrors every joint about `x`.
    Raises ToonError for a height or length that is not over 0."""
    pose = _solve(actor, t, length)[0]
    if actor.facing == 1:
        return pose
    flipped = {name: _mirror_pt(p, actor.x) for name, p in pose.joints.items()}
    return Pose(flipped, _mirror_pt(pose.head, actor.x), pose.head_r, pose.hand_r)


def figure(actor: Actor, t: float, length: float) -> Drawn:
    """The figure drawn at `joints(actor, t, length)`: limbs as `body` marks (ink outline under the limb's
    colour), a hand a disc centred on its joint, the head a disc on `head`, coat, shoes, the outfit's
    hat and trim, the face (dot eyes and brows; "shock" opens the eyes; a blink now and then; the mouth
    rests and never moves on its own), the stool of a sit. Drawing on: the pen draws the outline over the
    reveal (ink.draw_on with kind "body") and the colours fill in from BOARD_TINT_SHARE of it; from
    `done` every part is whole. Colours from BOARD_PALETTE and BOARD_INK only, never BOARD_ACCENT, and no
    lettering: no outfit carries CHANNEL_PRINT. Different outfits give different colours."""
    pose, turn = _solve(actor, t, length)
    parts = _paint(actor, pose, turn, t)
    if actor.facing == -1:
        parts = [Mark(m.kind, tuple(p * (-1, 1) + (2 * actor.x, 0) for p in m.paths), m.rgb, m.width)
                 for m in parts]
    every = np.concatenate([p for m in parts for p in m.paths])
    lo, hi = every.min(axis=0), every.max(axis=0)
    box: Box = (float(lo[0]), float(lo[1]), float(hi[0]), float(hi[1]))
    share = reveal(t, length) / c.BOARD_REVEAL_S
    marks = parts if share >= c.BOARD_TINT_SHARE else _pen(parts, share / c.BOARD_TINT_SHARE, actor.height)
    return Drawn(tuple(marks), box, done_at(length))


@dataclass(frozen=True, eq=False)
class _Run:
    """One stroke of the pen phase: an ink path of `width`, and the width of the white core laid on it
    when it is a limb's ink bar."""

    path: Points
    width: float
    core: float | None


def _is_core(bar: Mark, m: Mark) -> bool:
    """Whether `m` is the colour laid on the ink bar `bar` of a limb: the same path, painted just after."""
    return (bar.kind == m.kind == "body" and bar.rgb == c.BOARD_INK and len(bar.paths) == len(m.paths)
            and all(np.array_equal(p, q) for p, q in zip(bar.paths, m.paths, strict=True)))


def _is_ring(path: Points) -> bool:
    return len(path) > 3 and bool(np.allclose(path[0], path[-1]))


def _length(path: Points) -> float:
    return float(np.linalg.norm(np.diff(path, axis=0), axis=1).sum())


def _dense(path: Points, step: float) -> Points:
    """The polyline with a point at least every `step` along its segments."""
    segments = zip(path[:-1], path[1:], strict=True)
    pieces = [np.linspace(a, b, int(np.linalg.norm(b - a) / step) + 2)[:-1] for a, b in segments]
    return np.vstack([*pieces, path[-1:]])


def _covered(pts: Points, ring: Points, margin: float) -> npt.NDArray[np.bool_]:
    """Which of `pts` lie inside the ring (even-odd) or within `margin` of its edge."""
    a, b = ring, np.roll(ring, -1, axis=0)
    edge = b - a
    rel = pts[:, None] - a
    u = np.clip((rel * edge).sum(-1) / np.maximum((edge * edge).sum(-1), 1e-12), 0, 1)
    near = np.linalg.norm(rel - u[..., None] * edge, axis=-1).min(axis=1) < margin
    crossing = (a[:, 1] > pts[:, 1:2]) != (b[:, 1] > pts[:, 1:2])
    with np.errstate(divide="ignore", invalid="ignore"):
        at = a[:, 0] + (pts[:, 1:2] - a[:, 1]) * edge[:, 0] / edge[:, 1]
    inside = (crossing & (pts[:, 0:1] < at)).sum(axis=1) % 2 == 1
    return np.asarray(near | inside, dtype=np.bool_)


def _visible(path: Points, rings: Sequence[Points], margin: float, step: float) -> list[Points]:
    """The parts of `path` no later fill hides, each stopping `margin` (the stroke's half width) short of
    the shape that covers it, so a stroke starts where the covering shape's own outline is."""
    lo, hi = path.min(axis=0) - margin, path.max(axis=0) + margin
    near = [r for r in rings if not ((r.max(axis=0) < lo).any() or (r.min(axis=0) > hi).any())]
    if not near:
        return [path]
    dense = _dense(path, step)
    hidden = np.zeros(len(dense), bool)
    for ring in near:
        hidden |= _covered(dense, ring, margin)
    if not hidden.any():
        return [path]
    cuts = np.flatnonzero(np.diff(hidden.astype(int)))
    spans = zip([0, *(cuts + 1)], [*(cuts + 1), len(dense)], strict=True)
    pieces = [dense[a:b] for a, b in spans if not hidden[a]]
    if _is_ring(path) and not hidden[0] and not hidden[-1] and len(pieces) > 1:
        pieces = [np.vstack([pieces[-1], pieces[0][1:]]), *pieces[1:-1]]
    return [p for p in pieces if len(p) > 1]


def _runs(parts: Sequence[Mark], step: float) -> list[_Run]:
    """Every ink stroke of the figure in painting order, with the stretches a later fill covers cut away."""
    fills = [(i, m.paths[0]) for i, m in enumerate(parts) if m.kind == "fill"]
    runs: list[_Run] = []
    for i, m in enumerate(parts):
        if m.kind != "body" or m.rgb != c.BOARD_INK:
            continue
        core = parts[i + 1].width if i + 1 < len(parts) and _is_core(m, parts[i + 1]) else None
        later = [ring for j, ring in fills if j > i]
        for path in m.paths:
            runs += [_Run(piece, m.width, core) for piece in _visible(path, later, m.width / 2, step)]
    return runs


def _entries(path: Points) -> list[int]:
    """Where the pen may start this stroke: both ends of a line, 16 points of a ring."""
    if _is_ring(path):
        return list(range(0, len(path) - 1, max(1, (len(path) - 1) // 16)))
    return [0, len(path) - 1]


def _started(path: Points, i: int) -> Points:
    """The stroke begun at index `i`: a ring turned to start there, a line reversed when begun at its end."""
    if _is_ring(path):
        return np.vstack([path[i:-1], path[: i + 1]])
    return path if i == 0 else path[::-1]


def _order(runs: Sequence[_Run]) -> list[_Run]:
    """The strokes in the order a pen would draw them: the highest first, then always the one that can start
    nearest to ink already down, turned so that it does. Painting order breaks ties."""
    left = list(runs)
    first = min(left, key=lambda r: float(r.path[:, 1].min()))
    left.remove(first)
    ordered = [first]
    gap = {id(r): np.full(len(_entries(r.path)), np.inf) for r in left}
    down = first.path
    while True:
        seen = down[:: max(1, len(down) // 12)]
        for r in left:
            at = r.path[_entries(r.path)]
            gap[id(r)] = np.minimum(gap[id(r)], np.linalg.norm(at[:, None] - seen[None], axis=-1).min(axis=1))
        if not left:
            return ordered
        best = min(left, key=lambda r: float(gap[id(r)].min()))
        left.remove(best)
        start = _entries(best.path)[int(gap[id(best)].argmin())]
        down = _started(best.path, start)
        ordered.append(_Run(down, best.width, best.core))


def _pen(parts: Sequence[Mark], share: float, height: float) -> list[Mark]:
    """The pen's work before the colours: one stroke after another, each starting at ink already down;
    a limb is its ink bar with a white core on it, so it reads as an outline and not a black tube."""
    runs = _order(_runs(parts, height / 150))
    left = share * sum(_length(r.path) for r in runs)
    white = c.BOARD_PALETTE["white"]
    marks: list[Mark] = []
    for r in runs:
        if left <= 0:
            break
        size = _length(r.path)
        if size <= 0:
            continue
        done = min(1.0, left / size)
        marks += ink.draw_on([r.path], done, c.BOARD_INK, r.width, "body")
        if r.core:
            marks += ink.draw_on([r.path], done, white, r.core, "body")
        left -= size
    return marks


def _rgb(name: str) -> Rgb:
    return c.BOARD_INK if name == "ink" else c.BOARD_PALETTE[name]


def _ring(centre: Pt, r: float, n: int = 28) -> Points:
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return np.column_stack([centre[0] + r * np.cos(a), centre[1] + r * np.sin(a)])


class _Sketch:
    """The marks of one figure in painting order. Sizes are figure units; `s` is world px a unit."""

    def __init__(self, s: float) -> None:
        self.s = s
        self.marks: list[Mark] = []

    def poly(self, pts: Sequence[Pt] | Points, rgb: Rgb, edge: float) -> None:
        ring = np.array(pts, np.float64)
        self.marks += [Mark("fill", (ring,), rgb),
                       Mark("body", (np.vstack([ring, ring[:1]]),), c.BOARD_INK, edge * self.s)]

    def disc(self, centre: Pt, r: float, rgb: Rgb, edge: float) -> None:
        self.poly(_ring(centre, r * self.s), rgb, edge)

    def dot(self, centre: Pt, r: float) -> None:
        self.marks.append(Mark("fill", (_ring(centre, r * self.s),), c.BOARD_INK))

    def limb(self, pts: Sequence[Pt] | Points, width: float, rgb: Rgb) -> None:
        path = np.array(pts, np.float64)
        self.marks += [Mark("body", (path,), c.BOARD_INK, (width + _OUTLINE) * self.s),
                       Mark("body", (path,), rgb, width * self.s)]

    def line(self, pts: Sequence[Pt], width: float, rgb: Rgb = c.BOARD_INK) -> None:
        self.marks.append(Mark("body", (np.array(pts, np.float64),), rgb, width * self.s))


def _paint(actor: Actor, pose: Pose, turn: _Turn, t: float) -> list[Mark]:
    """Every part of the right-facing figure, whole, back to front."""
    s = actor.height / _FULL
    look, j, skin = _LOOKS[actor.outfit], pose.joints, c.BOARD_PALETTE["skin"]
    hip = j["hip"]
    cv = _Sketch(s)

    def g(x: float, y: float) -> Pt:
        rx, ry = rot((x, y), turn.upper)
        return (hip[0] + rx * s, hip[1] + ry * s)

    def spun(origin: Pt, x: float, y: float) -> Pt:
        rx, ry = rot((x, y), turn.spin)
        return (origin[0] + rx * s, origin[1] + ry * s)

    def arm(side: str) -> None:
        cv.limb([j[f"{side}_shoulder"], j[f"{side}_elbow"], j[f"{side}_hand"]], 24, _rgb(look.sleeve))
        cv.disc(j[f"{side}_hand"], _HAND_R, skin, 8)

    if actor.action == "sit":
        _stool(cv, hip[0], actor.ground)
    arm("back")
    for side, sign in (("back", -1), ("front", 1)):
        sole = j[f"{side}_foot"]
        ankle = (sole[0], sole[1] - _SHOE_H * s)
        cv.limb([spun(hip, sign * 16, 0), j[f"{side}_knee"], ankle], 30, _rgb(look.pants))
        cv.poly([spun(ankle, x, y) for x, y in _SHOE], _rgb(look.shoes), 7)
    cv.poly([g(*p) for p in _TORSO], _rgb(look.coat), _COAT_EDGE)
    for colour, width, y in look.bands:  # a band stops inside the coat's outline, never past it
        x = _coat_half(y) - width / 2 - _COAT_EDGE / 2
        cv.line([g(-x, y), g(x, y)], width, _rgb(colour))
    for colour, width, pts in look.trim:
        cv.line([g(*p) for p in pts], width, _rgb(colour))
    cv.disc(pose.head, _HEAD_R, skin, 12)
    _face(cv, g, actor, t, turn.gaze)
    if look.ring:
        ring = _ring(pose.head, 98 * s, 40)
        cv.limb(np.vstack([ring, ring[:1]]), 14, _rgb(look.ring))
    for colour, pts in look.hat:
        cv.poly([g(*p) for p in pts], _rgb(colour), 9)
    if actor.action == "carry":
        _crate(cv, j["back_hand"], j["front_hand"])
    arm("front")
    return cv.marks


def _face(cv: _Sketch, body: Callable[[float, float], Pt], actor: Actor, t: float, gaze: float) -> None:
    """Dot eyes and brows, a mouth that only rests; a blink now and then. `gaze` slides the whole face
    sideways across the head, as a head turned."""

    def g(x: float, y: float) -> Pt:
        return body(x + gaze, y)

    shock = actor.face == "shock"
    blink = (t + 0.8 + 0.37 * actor.seed) % 3.1 < 0.12
    for dx in (-4, 34):
        eye = g(dx, -246)
        if blink:
            cv.line([g(dx - 10, -246), g(dx + 10, -246)], 8)
        elif shock:
            cv.disc(eye, 17, c.BOARD_PALETTE["white"], 7)
            cv.dot(eye, 6)
        else:
            cv.dot(eye, 8)
        high = -288 if shock else -270
        cv.line([g(dx - 13, high + 2), g(dx + 13, high - 2)], 8)
    if shock:
        cv.dot(g(16, -212), 12)
    else:
        curve = 16 if actor.face == "smile" else 5
        cv.line([g(-2, -216), g(16, -216 + curve), g(36, -218)], 8)


def _stool(cv: _Sketch, x: float, ground: float) -> None:
    s = cv.s
    top = ground - (_SIT_HIP - 24) * s
    for x0, x1 in ((-60, -36), (36, 60)):
        cv.poly([(x + x0 * s, top), (x + x1 * s, top), (x + x1 * s, ground), (x + x0 * s, ground)],
                c.BOARD_PALETTE["plank"], 7)
    cv.poly([(x - 70 * s, top), (x + 70 * s, top), (x + 70 * s, top + 26 * s), (x - 70 * s, top + 26 * s)],
            c.BOARD_PALETTE["wood"], 7)


def _crate(cv: _Sketch, back: Pt, front: Pt) -> None:
    s = cv.s
    mx, my = (back[0] + front[0]) / 2, (back[1] + front[1]) / 2
    half = math.dist(back, front) / 2 + 8 * s  # the hands grip its sides
    cv.poly([(mx - half, my - half), (mx + half, my - half), (mx + half, my + half), (mx - half, my + half)],
            c.BOARD_PALETTE["wood"], 9)
    inset = 11 * s  # the stripe's round caps stay inside the crate
    cv.line([(mx, my - half + inset), (mx, my + half - inset)], 22, c.BOARD_PALETTE["plank"])

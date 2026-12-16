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

import math
import random
from collections.abc import Callable
from dataclasses import dataclass, field

from pipeline import constants as c
from pipeline.constants import FPS, TOON_MOVE_DT, TOON_X_RANGE
from pipeline.visuals.toon.sprites import Sprite
from pipeline.visuals.toon.types import HOME, Cam, Rect, ToonError, blend, ease

Seg = tuple[float, str, str]

X0, X1 = TOON_X_RANGE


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
        return any(s[1] in c.TOON_SLIDES for s in self.segs)

    def width(self, inst: Inst) -> float:
        """The instance's width: its height times the sprite's w / h."""
        return float(inst.height * self.sprite.w / self.sprite.h)

    def foot(self, inst: Inst) -> float:
        """The instance's foot width: its height times the sprite's foot_w / h."""
        return float(inst.height * self.sprite.foot_w / self.sprite.h)

    def seg_at(self, t: float) -> Seg | None:
        """The last segment starting at or before `t`, None before the first."""
        return next((s for s in reversed(self.segs) if s[0] <= t), None)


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
        tilt, drop = self.piece or (0.0, 0.0)
        return (self.x, self.y, self.scale * 100, self.rot * 100, tilt * 100, drop, self.crack)


def union(boxes: list[Rect]) -> Rect:
    """The smallest box holding every box. Raises ValueError when `boxes` is empty."""
    x0, y0, x1, y1 = zip(*boxes, strict=True)
    return min(x0), min(y0), max(x1), max(y1)


def staggered(members: list[Member]) -> bool:
    """Exactly two members, one in TOON_UPPER and one not."""
    return len(members) == 2 and (members[0].place in c.TOON_UPPER) != (members[1].place in c.TOON_UPPER)


def _max_size() -> tuple[float, float]:
    """The height and width caps of a member that shares its scene."""
    share_h, share_w = c.TOON_SUBJECT_MAX_SHARE
    return share_h * (c.TOON_FIT_BOTTOM - c.TOON_HEADLINE_BOTTOM), share_w * (X1 - X0)


def spans(members: list[Member], right: float = TOON_X_RANGE[1]) -> dict[str, tuple[float, float]]:
    """Each member's (left x, width) in TOON_X_RANGE; a TOON_UPPER member's room ends at `right` (clear of
    the THEORY tag; the default is TOON_X_RANGE's right end). Staggered: each takes the width its count
    needs at the TOON_SUBJECT_MAX_SHARE caps (over TOON_WIDTH_FILL, over 1 - TOON_SLIDE_ROOM for a
    slider), the upper from the left, the lower to the right. Two others: side by side, shares by count x
    aspect, a slider on the right. More: members sharing a place split its width in member order."""
    out: dict[str, tuple[float, float]] = {}
    if staggered(members):
        max_h, max_w = _max_size()
        for m in members:
            need = m.count * min(max_h * m.sprite.w / m.sprite.h, max_w) / c.TOON_WIDTH_FILL
            need /= 1 - c.TOON_SLIDE_ROOM if m.slides else 1
            upper = m.place in c.TOON_UPPER
            w = min(need, (right if upper else X1) - X0)
            out[m.id] = (X0, w) if upper else (X1 - w, w)
    elif len(members) == 2:
        order = sorted(members, key=lambda m: m.slides)
        weights = [m.count * m.sprite.w / m.sprite.h for m in order]
        # both are on the same side of TOON_UPPER here, or they would be staggered
        share = ((right if order[0].place in c.TOON_UPPER else X1) - X0) / sum(weights)
        for k, (m, wt) in enumerate(zip(order, weights, strict=True)):
            out[m.id] = (X0 + share * sum(weights[:k]), share * wt)
    else:
        for m in members:
            peers = [p.id for p in members if p.place == m.place]
            width = ((right if m.place in c.TOON_UPPER else X1) - X0) / len(peers)
            out[m.id] = (X0 + peers.index(m.id) * width, width)
    return out


def base_y(place: str, height: float, water: bool, depth: float) -> float:
    """World y of an instance's bottom edge (constants.py "Layout"); `depth` 0 to 1 is a grid row's
    place down TOON_GROUND_BAND (0: one row, standing TOON_GROUND_FOOT_GAP over the band's foot)."""
    if place == "sky":
        return c.TOON_SKY_Y
    if place == "horizon":
        return (c.TOON_WATER_Y if water else c.TOON_HORIZON_Y) + c.TOON_HORIZON_LIFT
    if place == "in_water":
        return c.TOON_WATER_Y + c.TOON_IN_WATER_GAP + height
    if place == "on_water":
        return c.TOON_WATER_Y + c.TOON_ON_WATER_SINK * height
    lo, hi = c.TOON_GROUND_BAND
    return lo + (hi - lo) * depth if depth else hi - c.TOON_GROUND_FOOT_GAP


def _hero_height(
    m: Member, place_h: float, cell: float, height: float, water: bool, top: float
) -> float:
    hero: float = min(place_h * c.TOON_HERO_SCALE, c.TOON_WIDTH_FILL * cell * m.sprite.h / m.sprite.w)
    step = (height - hero) / (c.TOON_HERO_TRIES - 1)
    for k in range(c.TOON_HERO_TRIES):
        h = hero + step * k
        bottom = base_y(m.place, h, water, 0.0)
        if top <= bottom - h and bottom <= c.TOON_SUBJECT_BOTTOM:
            return max(height, h)
    return height


def _spots(
    m: Member, x0: float, span: float, place_h: float, rng: random.Random
) -> tuple[float, list[tuple[float, float]]]:
    """The instances' height before depth scaling, and their (x, depth)."""
    aspect = m.sprite.w / m.sprite.h
    n = m.count
    if n <= c.TOON_ROW_MAX:
        cell = span / n
        height = min(place_h, c.TOON_WIDTH_FILL * cell / aspect)
        return height, [(x0 + cell * (k + 0.5), 0.0) for k in range(n)]
    cols = math.ceil(math.sqrt(n * c.TOON_GRID_ASPECT))
    rows = math.ceil(n / cols)
    cell = span / cols
    height = min(place_h * c.TOON_GRID_HEIGHT, c.TOON_GRID_CELL_FILL * cell / aspect)
    jitter = c.TOON_GRID_JITTER
    return height, [
        (x0 + cell * (k % cols + 0.5 + rng.uniform(-jitter, jitter)), (k // cols + 0.5) / rows)
        for k in range(n)
    ]


def _place(
    m: Member, room: tuple[float, float], place_h: float, alone: bool, water: bool,
    rng: random.Random, top: float,
) -> None:
    x0, span = room
    span *= 1 - c.TOON_SLIDE_ROOM if m.slides else 1
    if not alone:
        max_h, max_w = _max_size()
        place_h = min(place_h, max_h, max_w * m.sprite.h / m.sprite.w)
    height, spots = _spots(m, x0, span, place_h, rng)
    if alone and m.count == 1:
        height = _hero_height(m, place_h, span, height, water, top)
    m.insts = []
    for x, depth in spots:
        back = c.TOON_GRID_BACK_SCALE
        scale = back + (1 - back) * depth if m.count > c.TOON_ROW_MAX else 1.0
        m.insts.append(Inst(x, base_y(m.place, height, water, depth), height * scale, rng.random()))
    m.insts.sort(key=lambda i: i.y)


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
    room = spans(members, right)
    pair = staggered(members)
    pair_h = max(c.TOON_PLACE_HEIGHT[m.place] for m in members) if pair else 0
    for m in members:
        place_h = (pair_h or c.TOON_PLACE_HEIGHT[m.place]) * size
        _place(m, room[m.id], place_h, len(members) == 1, water, rng, top)
    if pair:
        up, low = sorted(members, key=lambda m: m.place not in c.TOON_UPPER)
        dy = max(i.y for i in up.insts) + c.TOON_STAGGER_GAP - min(i.y - i.height for i in low.insts)
        for i in low.insts:
            i.y += dy


def _extent(members: list[Member]) -> Rect:
    """Box of every laid-out instance, at rest, in world px."""
    return union([
        body_rect(m, i, State(i.x, i.y, 1.0, 0.0, "plain", 0, None), HOME)
        for m in members for i in m.insts
    ])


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
    lo, hi = region
    layout(members, water, rng, lo, right=right)
    size, box = 1.0, _extent(members)
    for _ in range(c.TOON_FIT_TRIES):
        min_size, max_size = c.TOON_FIT_SIZE
        want = min(max_size, max(min_size, size * c.TOON_FIT_FILL * (hi - lo) / (box[3] - box[1])))
        if abs(want - size) < 0.01 * size:
            break
        layout(members, water, rng, lo, want, right)
        new = _extent(members)
        if abs((new[3] - new[1]) - (box[3] - box[1])) < 1:
            layout(members, water, rng, lo, size, right)
            box = _extent(members)
            break
        size, box = want, new
    x0, top, x1, bottom = box
    if bottom - top < c.TOON_FILL_MIN * (hi - lo) and x1 - x0 < c.TOON_FILL_MIN * (X1 - X0):
        ids = ", ".join(m.id for m in members)
        raise ToonError(f"{ids}: subjects fill under {c.TOON_FILL_MIN} of the region's height and width")
    shift = lo - top if bottom - top > hi - lo else (lo + hi) / 2 - (top + bottom) / 2
    return Cam(1.0, c.TOON_FOCUS[0], c.TOON_FOCUS[1] - shift)


def slide_time(m: Member, t: float) -> float:
    """Seconds `m` has slid by `t`: the time inside its TOON_SLIDES segments, a shove starting
    TOON_CRACK_GROW_S late (once its ice has cracked)."""
    total = 0.0
    for k, (ts, motion, _) in enumerate(m.segs):
        te = m.segs[k + 1][0] if k + 1 < len(m.segs) else math.inf
        if motion == "shove":
            ts = min(te, ts + c.TOON_CRACK_GROW_S)
        if motion in c.TOON_SLIDES and t > ts:
            total += min(t, te) - ts
    return total


def set_speed(m: Member, end: float) -> None:
    """Set a slider's speed so the instance closest to the right end has its front edge TOON_EDGE_PX
    inside TOON_X_RANGE at `end` (the scene's end); 0 when it has no room or never slides."""
    moving_s = slide_time(m, end)
    if moving_s > 0:
        room = min(X1 - c.TOON_EDGE_PX - m.width(i) / 2 - i.x for i in m.insts)
        m.speed = max(0.0, room) / moving_s


def tap_knocks(t0: float, t1: float, count: int | None) -> list[float]:
    """Knock times of a tap segment from the cue `t0` to the next beat `t1`: `count` knocks (1 when None,
    capped at TOON_TAP_KNOCKS_MAX) TOON_TAP_S apart from t0, dropping any at or after t1. The scene
    passes the counter value of a "counter" scene when it is a whole number from 1 up, else None."""
    times = (t0 + k * c.TOON_TAP_S for k in range(min(count or 1, c.TOON_TAP_KNOCKS_MAX)))
    return [t for t in times if t < t1]


def _wave(u: float, period: float, phase: float) -> float:
    return math.sin(2 * math.pi * (u / period + phase))


def _bump(u: float, duration: float) -> float:
    return math.sin(math.pi * min(1.0, u / duration))


def _animate(m: Member, inst: Inst, s: State, motion: str, u: float, taps: list[float]) -> None:
    """Apply `motion`, `u` seconds into its segment, to the at-rest state `s`."""
    ph = inst.phase
    if motion == "appear":
        s.scale = ease(u / c.TOON_APPEAR_S) * (1 + c.TOON_APPEAR_OVERSHOOT * _bump(u, c.TOON_APPEAR_S))
    elif motion == "colour":
        s.scale = 1 + c.TOON_COLOUR_POP * _bump(u, c.TOON_COLOUR_S)
    elif motion == "drift":
        amp, period = c.TOON_DRIFT
        room = min(inst.x - X0, X1 - inst.x) - m.width(inst) / 2
        s.x += max(0.0, min(amp * inst.height, room)) * _wave(u, period, ph)
    elif motion == "bob":
        s.y += c.TOON_BOB[0] * _wave(u, c.TOON_BOB[1], ph)
        s.rot = c.TOON_BOB_TILT[0] * _wave(u, c.TOON_BOB_TILT[1], ph)
    elif motion == "fall":
        s.y -= (1 - ease(u / c.TOON_ENTERS["fall"])) * c.TOON_FALL_PX
    elif motion == "rise":
        s.y += (1 - ease(u / c.TOON_ENTERS["rise"])) * c.TOON_RISE_PX
    elif motion == "pulse":
        s.scale = 1 + c.TOON_PULSE[0] * _wave(u, c.TOON_PULSE[1], ph)
    elif motion == "shake":
        s.x += c.TOON_SHAKE_PX * math.sin(2 * math.pi * (c.TOON_SHAKE_HZ * u + ph))
        s.y += c.TOON_SHAKE_Y_PX * math.sin(2 * math.pi * (c.TOON_SHAKE_Y_HZ * u + ph))
    elif motion == "sway":
        s.rot = c.TOON_SWAY[0] * _wave(u, c.TOON_SWAY[1], ph)
    elif motion == "crack":
        s.crack = min(c.SPRITE_CRACK_STEPS, math.ceil(c.SPRITE_CRACK_STEPS * u / c.TOON_CRACK_GROW_S))
        if u >= c.TOON_CRACK_GROW_S:
            v = ease((u - c.TOON_CRACK_GROW_S) / c.TOON_CRACK_DROP_S)
            s.piece = (c.TOON_CRACK_TILT * v, v * min(inst.height * c.TOON_CRACK_DROP, m.drop_max))
    elif motion == "tap" and taps:
        gap = min(abs(u - knock) for knock in taps)
        s.rot = c.TOON_TAP_TILT * ease(1 - gap / c.TOON_TAP_HALF_S)
    elif motion == "spin":
        s.rot = 2 * math.pi * u / c.TOON_SPIN_S
        half = inst.height * s.scale / 2
        s.x -= half * math.sin(s.rot)
        s.y += half * (math.cos(s.rot) - 1)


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
    if m.kind == "character" and any(seg[1] == "colour" for seg in m.segs):
        raise ToonError(f"{m.id}: colour on a character")
    inst = m.insts[k]
    if t < m.hidden_until or t >= m.gone_at or any(a <= t < b for a, b in inst.off):
        return None
    coloured = any(seg[1] == "colour" and seg[0] <= t for seg in m.segs)
    accent = t >= m.fill_at[k] if m.fill_at else m.accent
    out = State(inst.x + m.speed * slide_time(m, t), inst.y, 1.0, 0.0,
                "accent" if accent or coloured else "plain", 0, None)
    seg = m.seg_at(t)
    if seg is not None:
        ts, motion, frame = seg
        if frame == "theory":
            out.tone = "ghost"
        _animate(m, inst, out, motion, t - ts, [knock - ts for knock in m.taps])
    x0, _, x1, _ = union(silhouette(m, inst, out, HOME))
    out.x += max(0.0, X0 - x0) - max(0.0, x1 - X1)
    return out


def _box(points: list[tuple[float, float]], cam: Cam) -> Rect:
    return union([(x, y, x, y) for x, y in (cam(*p) for p in points)])


def body_rect(m: Member, inst: Inst, s: State, cam: Cam) -> Rect:
    """Screen box of the sprite at state `s`, turned with it, without its crack piece."""
    w, h = m.width(inst) * s.scale, inst.height * s.scale
    cos, sin = math.cos(s.rot), math.sin(s.rot)
    corners = [(dx, dy) for dx in (-w / 2, w / 2) for dy in (-h, 0.0)]
    return _box([(s.x + dx * cos - dy * sin, s.y + dx * sin + dy * cos) for dx, dy in corners], cam)


def piece_rect(m: Member, inst: Inst, s: State, cam: Cam) -> Rect:
    """Screen box of the crack piece at state `s` (s.piece set), tilted about the sprite's pivot_x on its
    bottom row and dropped."""
    assert s.piece is not None
    sp, (tilt, drop) = m.sprite, s.piece
    size = inst.height * s.scale / sp.h
    off = (sp.pivot_x - sp.w / 2) * size
    ox, oy = s.x + off * math.cos(s.rot), s.y + off * math.sin(s.rot) + drop
    cos, sin = math.cos(s.rot + tilt) * size, math.sin(s.rot + tilt) * size
    corners = [(x - sp.pivot_x, y - sp.h) for x in (sp.piece_x0, sp.w) for y in (0.0, sp.h)]
    return _box([(ox + dx * cos - dy * sin, oy + dx * sin + dy * cos) for dx, dy in corners], cam)


def silhouette(m: Member, inst: Inst, s: State, cam: Cam) -> list[Rect]:
    """`body_rect`, plus `piece_rect` when the state has a piece."""
    piece = [piece_rect(m, inst, s, cam)] if s.piece else []
    return [body_rect(m, inst, s, cam), *piece]


def entering(m: Member, t: float) -> bool:
    """Whether `m` is still coming in from off frame: inside the first TOON_ENTERS seconds of a fall or
    rise segment."""
    seg = m.seg_at(t)
    return seg is not None and seg[1] in c.TOON_ENTERS and t - seg[0] < c.TOON_ENTERS[seg[1]]


def _busy(m: Member, t: float) -> bool:
    """A segment that moves without changing the state: spread rings, a shove's cracking ice."""
    seg = m.seg_at(t)
    if seg is None or state(m, 0, t) is None:
        return False
    return seg[1] == "spread" or (seg[1] == "shove" and t - seg[0] < c.TOON_CRACK_GROW_S)


def _changes(a: State | None, b: State | None) -> bool:
    if a is None or b is None:
        return (a is None) != (b is None)
    return max(abs(p - q) for p, q in zip(a.key(), b.key(), strict=True)) > c.TOON_MOVE_EPS


def moving(m: Member, t: float, dt: float = TOON_MOVE_DT) -> bool:
    """Whether any instance changes over [t, t + dt]: a spread segment, a shove still cracking, shown
    becoming hidden or back, or two of 5 even samples whose keys differ by over TOON_MOVE_EPS."""
    if _busy(m, t) or _busy(m, t + dt):
        return True
    for k in range(len(m.insts)):
        samples = [state(m, k, t + dt * j / 4) for j in range(5)]
        if any(_changes(a, b) for a, b in zip(samples, samples[1:], strict=False)):
            return True
    return False


def subject_box(m: Member, k: int, t: float) -> Rect | None:
    """World box of instance `k`'s silhouette at `t`; None while hidden or entering."""
    s = state(m, k, t)
    if s is None or entering(m, t):
        return None
    return union(silhouette(m, m.insts[k], s, HOME))


def may_leave_out(m: Member, i: int, shot: "Shot", times: list[float], ghost: bool) -> bool:
    """Whether `shot` may leave out instance `i` of `m`: never a member cued inside the shot (not its
    target), and never a ghost instance unless the shot's subject is a ghost (`ghost`)."""
    cued = m is not shot.target and any(shot.t0 <= seg[0] < shot.t1 for seg in m.segs)
    if cued:
        return False
    return ghost or all((s := state(m, i, t)) is None or s.tone != "ghost" for t in times)


@dataclass
class Shot:
    """One camera shot over [t0, t1): kind in TOON_CAMERAS or "globe", its target (None for the globe),
    and `auto` for a shot the renderer added in a long gap."""

    t0: float
    t1: float
    kind: str
    target: Member | None
    auto: bool


Mark = tuple[float, str, Member | None]


def _marks(
    members: list[Member], beats: list[tuple[float, str, str]], a: float, b: float,
    globe_span: tuple[float, float] | None,
) -> list[Mark]:
    by_id = {m.id: m for m in members}
    first = next((m for m in members if m.accent), members[0])
    marks: list[Mark] = [(a, "wide", first)]
    marks += [(t, camera, by_id[subject]) for t, camera, subject in beats]
    if globe_span:
        g0, g1 = globe_span
        resume = [mk for mk in sorted(marks, key=lambda mk: mk[0]) if mk[0] < g1][-1]
        marks = [mk for mk in marks if not g0 <= mk[0] < g1] + [(g0, "globe", None)]
        if g1 < b:
            marks.append((g1, resume[1], resume[2]))
    marks.sort(key=lambda mk: mk[0])
    return [mk for k, mk in enumerate(marks) if k + 1 == len(marks) or marks[k + 1][0] > mk[0]]


def _auto_shot(
    members: list[Member], target: Member | None, prev: str, s0: float, s1: float
) -> Shot:
    mid = (s0 + s1) / 2
    if target and moving(target, mid):
        subject: Member | None = target
    else:
        subject = next((m for m in members if moving(m, mid)), None)
    if subject is None:
        still = target or next((m for m in members if m.accent), members[0])
        shown = any(state(still, i, s0) is not None for i in range(len(still.insts)))
        return Shot(s0, s1, "detail" if prev == "wide" and shown else "wide", still, True)
    cycle = ["detail", "pull_out", "follow"]
    kind = cycle[(cycle.index(prev) + 1) % len(cycle)] if prev in cycle else "detail"
    return Shot(s0, s1, kind, subject, True)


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
    marks = _marks(members, beats, a, b, globe_span)
    out: list[Shot] = []
    for k, (t0, kind, target) in enumerate(marks):
        t1 = marks[k + 1][0] if k + 1 < len(marks) else b
        if t1 <= t0:
            continue
        n = 1 if kind == "globe" else max(1, math.ceil((t1 - t0) / c.TOON_SHOT_MAX_S - 1e-9))
        out.append(Shot(t0, t0 + (t1 - t0) / n, kind, target, False))
        for j in range(1, n):
            s0, s1 = t0 + (t1 - t0) * j / n, t0 + (t1 - t0) * (j + 1) / n
            out.append(_auto_shot(members, target, out[-1].kind, s0, s1))
    return out


def fit_z(z: float, boxes: list[Rect], region: tuple[float, float]) -> float:
    """`z`, lowered so the widest and tallest of `boxes` fit TOON_X_RANGE's width and the region's height;
    never under 1."""
    w = max(b[2] - b[0] for b in boxes)
    h = max(b[3] - b[1] for b in boxes)
    return max(1.0, min(z, (X1 - X0) / w, (region[1] - region[0]) / h))


def aimed(z: float, box: Rect, region: tuple[float, float]) -> Cam:
    """Zoom `z` with the box's centre on the screen at the region's middle height (x on TOON_FOCUS)."""
    px, py = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    return Cam(z, px, py - ((region[0] + region[1]) / 2 - c.TOON_FOCUS[1]) / z)


def _pull_out_cams(
    shot: Shot, m: Member, boxes: dict[int, Rect | None], z: float, region: tuple[float, float],
    home: Cam,
) -> dict[int, Cam]:
    out: dict[int, Cam] = {}
    box = next(b for b in boxes.values() if b)
    zs = fit_z(z, [b for b in boxes.values() if b], region)
    progress = 0.0
    for k, now in boxes.items():
        box = now or box
        if moving(m, (k - 1) / FPS, 1 / FPS):
            progress += 1 / FPS
        out[k] = blend(aimed(zs, box, region), home, ease(progress / min(c.TOON_PULL_S, shot.t1 - shot.t0)))
    return out


def _follow_cams(
    boxes: dict[int, Rect | None], z: float, region: tuple[float, float],
) -> dict[int, Cam]:
    out: dict[int, Cam] = {}
    damped: Cam | None = None
    box = next(b for b in boxes.values() if b)
    w = 1 - math.exp(-1 / (FPS * c.TOON_FOLLOW_TAU))
    for k, now in boxes.items():
        box = now or box
        aim = aimed(fit_z(z, [box], region), box, region)
        damped = aim if damped is None else blend(damped, aim, w)
        zk = min(damped.z, aim.z)
        half = (X1 - X0) / 2 / zk
        out[k] = Cam(zk, min(max(damped.cx, box[2] - half), box[0] + half), damped.cy)
    return out


def shot_cams(
    shot: Shot, k_i: int, frames: list[int], z: float, region: tuple[float, float], home: Cam,
) -> dict[int, Cam]:
    """The cameras of a detail, pull_out or follow shot on instance `k_i` of its target, per frame index
    (time = index / FPS), at most zoom `z`. A detail holds one camera on the instance's whole path; a
    pull_out starts on it and eases home over TOON_PULL_S, advancing only in frames where the target
    moves; a follow tracks it, damped by TOON_FOLLOW_TAU, never zoomed past what its box allows now and
    shifted so the box stays inside TOON_X_RANGE's width. `home` for every frame when the box never
    shows."""
    m = shot.target
    assert m is not None
    boxes = {k: subject_box(m, k_i, k / FPS) for k in frames}
    seen = [b for b in boxes.values() if b]
    if not seen:
        return dict.fromkeys(frames, home)
    if shot.kind == "detail":
        whole = union(seen)
        return dict.fromkeys(frames, aimed(fit_z(z, [whole], region), whole, region))
    if shot.kind == "follow":
        return _follow_cams(boxes, z, region)
    return _pull_out_cams(shot, m, boxes, z, region, home)


def settle(
    shot: Shot, k_i: int, frames: list[int], region: tuple[float, float], home: Cam,
    keeps: Callable[[dict[int, Cam]], bool],
) -> dict[int, Cam]:
    """The shot's clamped cameras at the largest zoom (TOON_FOLLOW_Z for a follow, else TOON_DETAIL_Z,
    retrying TOON_ZOOM_STEP below the widest camera of the last try) for which `keeps` (the scene's
    whole-and-clear test, which may record leave-outs) is true; `home` for every frame when no zoom over
    1 passes."""
    z = c.TOON_FOLLOW_Z if shot.kind == "follow" else c.TOON_DETAIL_Z
    while z > 1.0 + 1e-3:
        cams = {k: cam.clamped() for k, cam in shot_cams(shot, k_i, frames, z, region, home).items()}
        if keeps(cams):
            return cams
        z = min(z, max(cam.z for cam in cams.values())) * c.TOON_ZOOM_STEP
    return dict.fromkeys(frames, home)

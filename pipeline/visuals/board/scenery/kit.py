"""Shared parts of the scenery sets: where a set puts things, a sketch that collects its marks, and the
pen that draws them on. Drawing numbers are module-level here because constants.py is outside this task's
paths_allowed (as in figure.py and props.py); the Architect may move them.

The layout, in shares of the box, for every set (docs/DESIGN.md: three depths, room for the subject):
  - a free box in each station, FREE_W wide and FREE_H high, stands just above the ground line;
  - outlined things go only in the two margins beside each free box, in the band above the free boxes and
    below the ground line. Behind a free box there are plain fills only;
  - the right margin of the first station carries the name surface, so it fits a set of one station.
"""

import math
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass

import numpy as np

from pipeline import constants as c
from pipeline.visuals.board import ink
from pipeline.visuals.board.types import Box, Lettering, Mark, Points, Rgb, reveal

DEPTHS = 4
FREE_W, FREE_H, FREE_GAP, GROUND_AT = 0.42, 0.43, 0.03, 0.78
EDGE = 14.0  # lines keep this far from a box edge and from a free box: wobble moves a point up to 6.6 px
RAMP_PX = 4 * EDGE  # a roll at a box's side edge dies away over this
SLOT_PX = 300.0  # a margin's usable width in the standard 1080 x 1500 station
FILL_PEN_PX = 120.0  # the pen time a fill with no outline takes, as drawn length
NAME_FIT, NAME_PITCH, NAME_PEN = 0.9, 1.4, 0.115  # of the frame lettered; line pitch and pen, of the size

INK = c.BOARD_INK
Pts = Sequence[tuple[float, float]] | Points


def pal(name: str) -> Rgb:
    return c.BOARD_PALETTE[name]


@dataclass(frozen=True)
class Plan:
    """The geometry every set shares for one `box` of `stations` columns."""

    box: Box
    stations: int
    ground: float
    free: tuple[Box, ...]
    scale: float

    @property
    def sw(self) -> float:
        return (self.box[2] - self.box[0]) / self.stations

    @property
    def band(self) -> tuple[float, float]:
        """The y range above the free boxes where a line may run across the whole width."""
        return self.box[1] + EDGE, self.free[0][1] - EDGE

    @property
    def below(self) -> tuple[float, float]:
        """The y range under the ground line, across the whole width."""
        return self.ground + EDGE, self.box[3] - EDGE

    def margin(self, station: int, side: int) -> tuple[float, float]:
        """The x range of the margin left (-1) or right (+1) of a station's free box."""
        x0 = self.box[0] + station * self.sw
        free = self.free[station]
        return (free[2] + EDGE, x0 + self.sw - EDGE) if side > 0 else (x0 + EDGE, free[0] - EDGE)

    def slots(self) -> Iterator[tuple[int, int, float, float]]:
        """Every margin but the one that carries the name: station, side, x0, x1."""
        for i in range(self.stations):
            for side in (-1, 1):
                if (i, side) != (0, 1):
                    yield (i, side, *self.margin(i, side))


def plan(box: Box, stations: int) -> Plan:
    x0, y0, x1, y1 = box
    sw, h = (x1 - x0) / stations, y1 - y0
    ground = y0 + GROUND_AT * h
    top, bottom = ground - (FREE_GAP + FREE_H) * h, ground - FREE_GAP * h
    free = tuple((x0 + (i + 0.5) * sw - FREE_W * sw / 2, top, x0 + (i + 0.5) * sw + FREE_W * sw / 2, bottom)
                 for i in range(stations))
    return Plan(box, stations, ground, free, min(sw / 1080, h / 1500))


def ring(cx: float, cy: float, rx: float, ry: float | None = None, n: int = 16,
         start: float = -math.pi / 2) -> Points:
    a = np.linspace(start, start + 2 * math.pi, n, endpoint=False)
    return np.asarray(np.c_[cx + rx * np.cos(a), cy + (rx if ry is None else ry) * np.sin(a)], np.float64)


def rect(x0: float, y0: float, x1: float, y1: float) -> Points:
    return np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], np.float64)


def rot(pts: Sequence[tuple[float, float]] | Points, ang: float) -> Points:
    a = np.asarray(pts, np.float64)
    co, si = math.cos(ang), math.sin(ang)
    return np.asarray(np.c_[a[:, 0] * co - a[:, 1] * si, a[:, 0] * si + a[:, 1] * co], np.float64)


def wave(x0: float, x1: float, y: float, amp: float, length: float, phase: float,
         step: float = 30.0) -> Points:
    xs = np.linspace(x0, x1, max(2, int((x1 - x0) / step) + 1))
    return np.asarray(np.c_[xs, y + amp * np.sin(xs / length + phase)], np.float64)


def swing(t: float, lo: float, hi: float, period: float, phase: float = 0.0) -> tuple[float, float]:
    """A position that goes back and forth between `lo` and `hi`, and the way it faces: 1 and -1 at
    full speed, easing through 0 at each turn, so a fish narrows to a sliver and comes round."""
    a = 2 * math.pi * t / period + phase
    return (lo + hi) / 2 + (hi - lo) / 2 * math.sin(a), math.tanh(3 * math.cos(a))


def loop(t: float, lo: float, hi: float, period: float, phase: float = 0.0) -> float:
    """A position that rises from `lo` to `hi` and starts again."""
    return lo + (hi - lo) * ((t / period + phase) % 1.0)


Step = tuple[int, Mark | None, Mark | None]


class Sketch:
    """The steps of one set at one moment: (depth, fill shown once its outline is whole, outline). The pen
    takes them depth by depth, in the order they were added."""

    def __init__(self, seed: int, t: float, print_name: bool) -> None:
        self.seed, self.t, self.print_name = seed, t, print_name
        self.rng = np.random.default_rng(seed)
        self.steps: list[Step] = []
        self.letterings: list[Lettering] = []
        self._hands = 0

    def _hand(self, pts: Points, amp: float) -> Points:
        if amp == 0:
            return pts
        self._hands += 1
        return ink.wobble(pts, self.seed * 100_003 + self._hands, amp)

    def fill(self, depth: int, pts: Pts, rgb: Rgb) -> None:
        self.steps.append((depth, Mark("fill", (np.asarray(pts, np.float64),), rgb), None))

    def fills(self, depth: int, rings: Sequence[Points], rgb: Rgb) -> None:
        """Several separate shapes of one colour as one fill (the rings must not overlap)."""
        self.steps.append((depth, Mark("fill", tuple(rings), rgb), None))

    def blob(self, depth: int, pts: Pts, rgb: Rgb, width: float = 6.0, amp: float = 1.0) -> None:
        """A flat colour with an inked edge."""
        ring_ = np.asarray(pts, np.float64)
        edge = self._hand(np.vstack([ring_, ring_[:1]]), amp)
        self.steps.append((depth, Mark("fill", (ring_,), rgb), Mark("line", (edge,), INK, width)))

    def line(self, depth: int, pts: Pts, rgb: Rgb = INK, width: float = 5.0, amp: float = 1.0) -> None:
        path = self._hand(np.asarray(pts, np.float64), amp)
        self.steps.append((depth, None, Mark("line", (path,), rgb, width)))

    def lines(self, depth: int, paths: Sequence[Points], rgb: Rgb, width: float) -> None:
        """Many short strokes (speckles, grass) drawn as one, never shaken."""
        self.steps.append((depth, None, Mark("line", tuple(paths), rgb, width)))

    def thick(self, depth: int, pts: Pts, rgb: Rgb, width: float, edge: float = 4.0) -> None:
        """A stem or limb: a body of `width` in `rgb` inside an ink outline `edge` thick on both sides."""
        path = np.asarray(pts, np.float64)
        self.steps.append((depth, None, Mark("body", (path,), INK, width + 2 * edge)))
        self.steps.append((depth, None, Mark("body", (path,), rgb, width)))

    def plate(self, depth: int, frame: Box) -> Box:
        """The clear patch of a surface the name stands on: with `print_name` the three words are lettered
        in it, all one size, one line each. Called right after the surface's own marks, so nothing of the
        set is drawn over the letters. Takes no randomness, so the surface is the same with or without."""
        if self.print_name:
            x0, y0, x1, y1 = frame
            words = c.CHANNEL_PRINT
            size = min(ink.fit_size(w, (x1 - x0) * NAME_FIT, (y1 - y0) * NAME_FIT / (len(words) * NAME_PITCH))
                       for w in words)
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            for k, word in enumerate(words):
                y = cy + (k - (len(words) - 1) / 2) * size * NAME_PITCH
                half = ink.text_width(word, size) / 2
                self.steps.append((depth, None, Mark("line", tuple(ink.letters(word, cx, y, size)), INK,
                                                     NAME_PEN * size)))
                self.letterings.append(Lettering(word, (cx - half, y - size / 2, cx + half, y + size / 2),
                                                 size, frame))
        return frame

    def depths(self, share: float) -> tuple[tuple[Mark, ...], ...]:
        """The marks after the pen has used `share` of the total length, one step after the other."""
        steps = sorted(self.steps, key=lambda s: s[0])
        sizes = [_size(line) if line else FILL_PEN_PX for _, _, line in steps]
        left = share * sum(sizes)
        out: list[list[Mark]] = [[] for _ in range(DEPTHS)]
        for (depth, under, line), size in zip(steps, sizes, strict=True):
            taken = 1.0 if share >= 1 else min(max(left / size, 0.0), 1.0)
            if under and taken >= 1:
                out[depth].append(under)
            if line:
                out[depth] += ink.draw_on(line.paths, taken, line.rgb, line.width, line.kind)  # type: ignore[arg-type]
            left -= size
        return tuple(tuple(d) for d in out)


def _size(mark: Mark) -> float:
    return sum(float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum()) for p in mark.paths)


def share_at(t: float, length: float) -> float:
    """How much of the pen's work is done at `t`: 0 to 1, and 1 as soon as the reveal is over."""
    done = reveal(t, length) / c.BOARD_REVEAL_S
    return 1.0 if done > 1 - 1e-9 else max(done, 0.0)


@dataclass(frozen=True)
class Spot:
    """A place on the ground where a thing stands, drawn in local units: x right, y up as negative, 0 at the
    ground. `k` scales it and `flip` -1 mirrors it."""

    sk: Sketch
    x: float
    y: float
    k: float = 1.0
    flip: float = 1.0

    def at(self, pts: Sequence[tuple[float, float]] | Points) -> Points:
        return np.asarray(pts, np.float64) * (self.flip * self.k, self.k) + (self.x, self.y)

    def blob(self, depth: int, pts: Sequence[tuple[float, float]] | Points, rgb: Rgb, width: float = 6.0,
             amp: float = 1.0) -> None:
        self.sk.blob(depth, self.at(pts), rgb, width * max(self.k, 0.6), amp)

    def line(self, depth: int, pts: Sequence[tuple[float, float]] | Points, rgb: Rgb = INK,
             width: float = 5.0, amp: float = 1.0) -> None:
        self.sk.line(depth, self.at(pts), rgb, width * max(self.k, 0.6), amp)

    def thick(self, depth: int, pts: Sequence[tuple[float, float]] | Points, rgb: Rgb, width: float,
              edge: float = 4.0) -> None:
        self.sk.thick(depth, self.at(pts), rgb, width * self.k, edge * self.k)

    def fill(self, depth: int, pts: Sequence[tuple[float, float]] | Points, rgb: Rgb) -> None:
        self.sk.fill(depth, self.at(pts), rgb)

    def dot(self, depth: int, x: float, y: float, r: float, rgb: Rgb = INK) -> None:
        """A small solid dot, drawn as a fill with its own outline."""
        self.sk.blob(depth, self.at(ring(x, y, r, n=8)), rgb, 2.0, 0.0)


def edge_ease(xs: np.ndarray, x0: float, x1: float) -> np.ndarray:
    """0 at the box's side edges, rising to 1 over RAMP_PX: a roll scaled by it meets `ground` at both
    ends, so the ground lines of two neighbouring sets join."""
    u = np.clip(np.minimum(xs - x0, x1 - xs) / RAMP_PX, 0.0, 1.0)
    return np.asarray(u * u * (3 - 2 * u), np.float64)


VALLEY_STEP = 20.0


def _valley_spans(p: Plan, ramp: float) -> list[tuple[float, float]]:
    return [(fx0 - ramp, fx1 + ramp) for fx0, _, fx1, _ in p.free]


def valley_top(p: Plan, top: Points, ramp: float) -> Points:
    """The top edge of a far backdrop (left to right) parted around each free box: from `ramp` px beside
    the free box (at most a margin, about 313 px) it falls in a smooth S (no vertical edge) to the ground
    and stays there across the free box's width, so the free box's upper half and its middle column are
    sky, whatever the camera's resting zoom. The line is the same outside every valley."""
    spans = _valley_spans(p, ramp)
    xs = np.unique(np.concatenate([top[:, 0], *(np.arange(a, b + 1e-6, VALLEY_STEP) for a, b in spans)]))
    xs = xs[(xs >= top[0, 0]) & (xs <= top[-1, 0])]
    ys = np.interp(xs, top[:, 0], top[:, 1])
    for a, b in spans:
        u = np.clip(np.minimum(xs - a, b - xs) / ramp, 0.0, 1.0)
        ys = ys + (p.ground - ys) * u * u * (3 - 2 * u)
    return np.asarray(np.c_[xs, ys], np.float64)


def beside_free(p: Plan, line: Points) -> list[Points]:
    """The runs of a backdrop's top line (valley_top) to ink: the points EDGE px inside the box's sides and
    EDGE px outside every free box's width, so the outline follows each flank down to the foot of its
    valley and never enters a free box."""
    keep = (line[:, 0] >= p.box[0] + EDGE) & (line[:, 0] <= p.box[2] - EDGE)
    for fx0, _, fx1, _ in p.free:
        keep &= (line[:, 0] <= fx0 - EDGE) | (line[:, 0] >= fx1 + EDGE)
    idx = np.flatnonzero(keep)
    return [line[run] for run in np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1) if len(run) >= 2]


def earth(sk: Sketch, p: Plan, depth: int, rgb: Rgb, dark: Rgb, amp: float = 10.0) -> None:
    """The ground: a flat colour under a slightly rolling contour (never under `ground`, kept below the free
    boxes, flat at the box's side edges), a darker line deeper down and speckles."""
    x0, _, x1, y1 = p.box
    xs = np.r_[x0, np.arange(x0 + EDGE, x1 - EDGE + 1, 40.0), x1]
    contour = np.c_[xs, p.ground - amp * (1 + np.sin(xs / 130)) / 2 * edge_ease(xs, x0, x1)]
    sk.fill(depth, np.vstack([contour, [(x1, y1), (x0, y1)]]), rgb)
    sk.line(depth, contour, INK, 8, 1.0)
    deep = p.ground + 0.55 * (y1 - p.ground)
    sk.line(depth, wave(x0 + EDGE, x1 - EDGE, deep, 8, 90, 0.5, 60), dark, 4, 1.0)
    n = int((x1 - x0) / 22)
    sx = sk.rng.uniform(x0 + EDGE, x1 - EDGE - 14, n)
    sy = sk.rng.uniform(p.ground + 40, y1 - EDGE - 8, n)
    jx, jy = sk.rng.uniform(4, 12, n), sk.rng.uniform(-3, 3, n)
    specks = [np.array([(a, b), (a + dx, b + dy)]) for a, b, dx, dy in zip(sx, sy, jx, jy, strict=True)]
    sk.lines(depth, specks, dark, 5)


def slab(sp: Spot, depth: int, rgb: Rgb, crown: Sequence[tuple[float, float]], half: float = 140.0) -> Box:
    """A big flat-faced surface standing on the ground (a rock, a hull, a wall): straight sides up to y -300
    and the `crown` over them, every crown point above y -312 between the sides. Its lower face from y -300
    to -60 is left clear for the name and returned as the frame."""
    sp.blob(depth, [(-half, 10), (-half, -300), *crown, (half, -300), (half, 10)], rgb, 8, 2.0)
    a, b = sp.at([(-0.91 * half, -300), (0.91 * half, -60)])
    return sp.sk.plate(depth, (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])))


def decorate(sk: Sketch, p: Plan, decors: Sequence[Callable[[Spot], None]]) -> None:
    """One decor in every margin but the name's, picked and mirrored by station, side and seed."""
    for i, side, a, b in p.slots():
        flip = 1 if (i + side + sk.seed) % 2 == 0 else -1
        decor = decors[(2 * i + (side > 0) + sk.seed) % len(decors)]
        decor(Spot(sk, (a + b) / 2, p.ground, (b - a) / SLOT_PX, flip))


def circle(cx: float, cy: float, r: float, n: int = 10) -> Points:
    """A closed ring as a line: the first point comes again at the end."""
    pts = ring(cx, cy, r, n=n)
    return np.vstack([pts, pts[:1]])

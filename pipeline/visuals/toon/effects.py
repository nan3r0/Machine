"""Toon effects: drawing primitives, backdrop lines, particles, rings, the flip calendar and ice.

The spike's render.py at e2c22e7 (lines 181 to 207 and 811 to 1144) and the drawing helpers of its
sprites.py (fmt, poly, smooth, circle_pts, stroke), with every number from constants.py ("Effects")
and no Scene: the scene passes cut boxes, ring sources, a placed calendar and a slide offset in.
Deltas from the spike (owner T3, 2026-12-11):
- a zoom-scaled line is at most TOON_LINE_MAX_PX wide (`line_w`), backdrop, ice and glints alike;
- `line_cuts` cuts a full-width band down to the headline's lowest box, not only the text boxes, so
  no backdrop line shows beside the headline at any zoom;
- no slide trail and no trail layer.

Drawings are ASS drawing strings in frame px, numbers rounded to whole px ("%.0f"). An event is one
over.ass or under.ass Dialogue line (pipeline.visuals.ass_kit.dialogue). Random draws follow the
spike's order exactly, since the golden plans replay its seeds: each docstring names the order.
"""

import bisect
import math
import random
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from pipeline import constants as K
from pipeline.visuals.ass_kit import CARD_STYLE, ass_colour, dialogue
from pipeline.visuals.toon.layout import Member
from pipeline.visuals.toon.types import Cam, Pt, Rect

Ell = tuple[float, float, float, float]  # cx, cy, rx, ry
Ring = tuple[float, float, float, float, int]  # screen cx, cy, rx, ry, index into TOON_RING_FADES
Source = tuple[Pt, float, float, float]  # screen centre, wanted largest x radius, inner x radius, progress
Particles = Callable[[float], tuple[list[list[Pt]], list[Ell]]]


# Drawing primitives ------------------------------------------------------------------------------

def _fmt(p: Pt) -> str:
    return f"{p[0]:.0f} {p[1]:.0f}"


def poly(pts: list[Pt]) -> str:
    """A closed polygon: "m x y l x y x y ... " (one trailing space)."""
    return f"m {_fmt(pts[0])} l " + " ".join(_fmt(p) for p in pts[1:]) + " "


def smooth(pts: list[Pt]) -> str:
    """A closed Catmull-Rom curve through `pts` as cubic beziers: "m p0 " then, for each point i, "b c1
    c2 p(i+1) " with c1 = p(i) + (p(i+1) - p(i-1)) / 6 and c2 = p(i+1) - (p(i+2) - p(i)) / 6, indices
    wrapping."""
    n, out = len(pts), f"m {_fmt(pts[0])} "
    for i in range(n):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        out += f"b {_fmt(c1)} {_fmt(c2)} {_fmt(p2)} "
    return out


def circle_pts(cx: float, cy: float, rx: float, ry: float | None = None, n: int = 10) -> list[Pt]:
    """`n` points on the ellipse, the first at angle 0 (cx + rx, cy), counter-clockwise in maths terms
    (y grows down the screen). `ry` defaults to `rx`."""
    ry = rx if ry is None else ry
    angles = [2 * math.pi * k / n for k in range(n)]
    return [(cx + rx * math.cos(a), cy + ry * math.sin(a)) for a in angles]


def stroke(pts: list[Pt], w: float) -> str:
    """An open polyline `w` px wide as one `poly` quad per segment, offset w / 2 along each segment's
    normal; a zero-length segment is a zero-width quad. One point gives ""."""
    out = ""
    for (x0, y0), (x1, y1) in zip(pts, pts[1:], strict=False):
        d = math.hypot(x1 - x0, y1 - y0) or 1.0
        nx, ny = -(y1 - y0) / d * w / 2, (x1 - x0) / d * w / 2
        out += poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)])
    return out


def line_w(w: float, z: float) -> float:
    """A line `w` px wide at home seen at zoom `z`: w x z, at most TOON_LINE_MAX_PX (owner T3)."""
    return min(w * z, K.TOON_LINE_MAX_PX)


def shape(
    start: float, end: float, layer: int, path: str, fill: str, line: str | None = None,
    bord: float = 0, alpha: str = "00", blur: float = 0,
) -> str:
    """A SHAPE_STYLE dialogue drawing `path` in frame px: override block "{\\an7\\pos(0,0)\\1c<fill>
    \\1a&H<alpha>&" then "\\3c<line>\\bord<bord>" (or "\\bord0" without a line), "\\blur<blur>" when
    blur, then "\\shad0\\p1}", the path and "{\\p0}". Colours are hex RGB through ass_colour; `alpha`
    is two hex digits (00 opaque); numbers print with "%g"."""
    edge = f"\\3c{ass_colour(line)}\\bord{bord:g}" if line else "\\bord0"
    edge += f"\\blur{blur:g}" if blur else ""
    block = f"{{\\an7\\pos(0,0)\\1c{ass_colour(fill)}\\1a&H{alpha}&{edge}\\shad0\\p1}}"
    return dialogue(start, end, layer, f"{block}{path}{{\\p0}}")


def outline(start: float, end: float, layer: int, path: str, rgb: str, px: float) -> str:
    """`shape` of `path` with a clear fill (alpha FF) and a `px` px `rgb` border."""
    return shape(start, end, layer, path, K.TOON_RGB["bg"], rgb, px, alpha="FF")


def frame_spans(t0: float, t1: float) -> list[tuple[int, float, float]]:
    """(frame k, event start, event end) for each frame shown in [t0, t1): k from ceil(t0 x FPS) to
    ceil(t1 x FPS) - 1 (1e-9 slack), the event (k -/+ 0.5) / FPS clamped into [t0, t1], so centisecond
    rounding never shows a frame twice or skips one."""
    first, last = math.ceil(t0 * K.FPS - 1e-9), math.ceil(t1 * K.FPS - 1e-9)
    return [(k, max(t0, (k - 0.5) / K.FPS), min(t1, (k + 0.5) / K.FPS)) for k in range(first, last)]


# Ground and particles (world px; the camera maps them) -------------------------------------------

def _water_shapes(rng: random.Random) -> list[list[Pt]]:
    rise, amp, period = K.TOON_SHORE
    out: list[list[Pt]] = [
        [(x, K.TOON_WATER_Y - rise + amp * math.sin(x / period)) for x in range(*K.TOON_SHORE_X)]
    ]
    amp, period = K.TOON_WAVE_SINE
    for y in range(K.TOON_WATER_Y + K.TOON_WAVES[0], K.TOON_WORLD_BOTTOM, K.TOON_WAVES[1]):
        x0 = int(rng.uniform(*K.TOON_WAVE_X0))
        xs = range(x0, x0 + K.TOON_WAVE_LEN, K.TOON_WAVE_STEP)
        out.append([(x, y + amp * math.sin(x / period)) for x in xs])
    return out


def ground_shapes(ground: str, rng: random.Random) -> list[list[Pt]]:
    """The backdrop polylines of a TOON_GROUNDS value, world px ("Ground" in constants.py).
    "none" and "sky": none. "water": the far shore (no draws), then per wave row one rng.uniform x0 in
    TOON_WAVE_X0, the row's x running range(int(x0), int(x0) + TOON_WAVE_LEN, TOON_WAVE_STEP).
    Land ("flat", "cracked", "ice"): the horizon line, then per mark rng.uniform x then y, and for a
    cracked mark per step rng.uniform x step then y step."""
    if ground in ("none", "sky"):
        return []
    if ground == "water":
        return _water_shapes(rng)
    cracked = ground == "cracked"
    horizon = K.TOON_HORIZON_Y
    out: list[list[Pt]] = [[(K.TOON_GROUND_X[0], horizon), (K.TOON_GROUND_X[1], horizon)]]
    steps, dx, dy = K.TOON_CRACK_MARK
    for _ in range(K.TOON_GROUND_MARKS[cracked]):
        x = rng.uniform(*K.TOON_MARK_X)
        y = rng.uniform(horizon + K.TOON_MARK_BAND[0], K.HEIGHT - K.TOON_MARK_BAND[1])
        pts = [(x, y)]
        if cracked:
            for _ in range(steps):
                pts.append((pts[-1][0] + rng.uniform(-dx, dx), pts[-1][1] + rng.uniform(*dy)))
        else:
            pts.append((x + K.TOON_MARK_LEN, y))
        out.append(pts)
    return out


def _wind(rng: random.Random, top: float) -> Particles:
    n, wrap, speeds, d0, d1, low = K.TOON_WIND
    ps = [(rng.uniform(0, wrap), rng.uniform(top, low), rng.uniform(*speeds)) for _ in range(n)]
    return lambda t: (
        [[((x + v * t) % wrap - d0, y), ((x + v * t) % wrap - d1, y)] for x, y, v in ps], [],
    )


def _flakes(kind: str, rng: random.Random, top: float, bottom: float) -> Particles:
    fall, side, r = K.TOON_FLAKES[kind]
    sway, rate, spread = K.TOON_FLAKE_SWAY
    ps = [(rng.uniform(0, K.WIDTH), rng.uniform(top, bottom), rng.random())
          for _ in range(K.TOON_FLAKE_COUNT)]
    span = bottom - top
    return lambda t: ([], [
        ((x + side * t + sway * math.sin(rate * t + spread * ph)) % K.WIDTH,
         top + (y - top + fall * t) % span, r, r)
        for x, y, ph in ps
    ])


def _bubbles(rng: random.Random, lo: float, bottom: float) -> Particles:
    n, radii, rise = K.TOON_BUBBLES
    sway, rate, spread = K.TOON_BUBBLE_SWAY
    ps = [(rng.uniform(*K.TOON_X_RANGE), rng.random(), rng.uniform(*radii)) for _ in range(n)]
    span = bottom - lo
    return lambda t: ([], [
        (x + sway * math.sin(rate * t + spread * ph), bottom - ((ph * span + rise * t) % span), r, r)
        for x, ph, r in ps
    ])


def particle_shapes(kind: str, rng: random.Random, water: bool) -> Particles:
    """A function from scene time (s) to (polylines, ellipses) in world px for a TOON_PARTICLES value
    ("Particles" in constants.py); "none" gives nothing. The draws happen here, not per call: wind per
    dash uniform x, y, speed; snow and dust per flake uniform x, y then random() phase; bubbles per
    bubble uniform x (TOON_X_RANGE), random() phase, uniform radius. The band runs from
    TOON_HEADLINE_BOTTOM + TOON_PART_PAD to HEIGHT - TOON_PART_PAD. Wind dashes start in the band down
    to TOON_WIND's lowest y, a dash at ((x + v t) mod wrap - dash from, y) to ((x + v t) mod wrap -
    dash to, y); flakes wrap across the frame width and down the
    band; bubbles rise from the band's bottom to the water line plus TOON_BUBBLE_FLOOR over water (else
    the band top) and wrap. "splash" is `splash(t, (WIDTH / 2, TOON_WATER_Y), Random(seed))` each
    call."""
    top, bottom = K.TOON_HEADLINE_BOTTOM + K.TOON_PART_PAD, K.HEIGHT - K.TOON_PART_PAD
    if kind == "wind":
        return _wind(rng, top)
    if kind in K.TOON_FLAKES:
        return _flakes(kind, rng, top, bottom)
    if kind == "bubbles":
        return _bubbles(rng, K.TOON_WATER_Y + K.TOON_BUBBLE_FLOOR if water else top, bottom)
    if kind == "splash":
        at = (K.WIDTH / 2, K.TOON_WATER_Y)
        return lambda t: ([], splash(t, at, random.Random(K.TOON_SPLASH[7])))
    return lambda t: ([], [])


def splash(u: float, at: Pt, rng: random.Random) -> list[Ell]:
    """Drops `u` s into a looping splash from `at`: per drop uniform spread share (-1 to 1), uniform
    speed, random() phase; w = ((u / cycle) + phase) mod 1 x cycle; a drop is at (x + share x spread x
    w, y - speed x w + gravity x w^2) and shows while no more than the allowed px below `at`."""
    drops, spread, speeds, cycle, gravity, below, r, _ = K.TOON_SPLASH
    out: list[Ell] = []
    for _ in range(drops):
        d, v, ph = rng.uniform(-1, 1), rng.uniform(*speeds), rng.random()
        w = ((u / cycle) + ph) % 1 * cycle
        x, y = at[0] + d * spread * w, at[1] - v * w + gravity * w * w
        if y <= at[1] + below:
            out.append((x, y, r, r))
    return out


# Cutting lines -----------------------------------------------------------------------------------

def inside(a: Pt, b: Pt, r: Rect) -> tuple[float, float]:
    """The part (u0, u1) of segment a-b inside `r` (Liang-Barsky); u0 >= u1 when it misses. A segment
    parallel to an edge and outside it misses. Infinite rect edges are allowed."""
    (ax, ay), dx, dy = a, b[0] - a[0], b[1] - a[1]
    u0, u1 = 0.0, 1.0
    for p, q in ((-dx, ax - r[0]), (dx, r[2] - ax), (-dy, ay - r[1]), (dy, r[3] - ay)):
        if p == 0:
            if q < 0:
                return 1.0, 0.0
        elif p < 0:
            u0 = max(u0, q / p)
        else:
            u1 = min(u1, q / p)
    return u0, u1


def _kept(a: Pt, b: Pt, rects: list[Rect]) -> list[tuple[float, float]]:
    """The parts (u0, u1) of segment a-b outside every rect."""
    keep, u = [], 0.0
    for h0, h1 in sorted(h for r in rects if (h := inside(a, b, r))[0] < h[1]):
        if h0 > u:
            keep.append((u, h0))
        u = max(u, h1)
    if u < 1.0:
        keep.append((u, 1.0))
    return keep


def cut(pts: list[Pt], rects: list[Rect]) -> list[list[Pt]]:
    """The pieces of a screen polyline outside every rect, cut exactly at the rect edges. Pieces that
    meet at a kept vertex stay one piece."""
    pieces: list[list[Pt]] = []
    for a, b in zip(pts, pts[1:], strict=False):
        for u0, u1 in _kept(a, b, rects):
            p = (a[0] + (b[0] - a[0]) * u0, a[1] + (b[1] - a[1]) * u0)
            q = b if u1 == 1.0 else (a[0] + (b[0] - a[0]) * u1, a[1] + (b[1] - a[1]) * u1)
            if pieces and u0 == 0.0 and pieces[-1][-1] == a:
                pieces[-1].append(q)
            else:
                pieces.append([p, q])
    return pieces


def line_cuts(head_rects: list[Rect], extra: list[Rect]) -> list[Rect]:
    """The screen boxes backdrop lines stop at: the caption band (full width, TOON_CAPTION_TOP to
    SAFE_BOTTOM_PX, TOON_LINE_CLEAR px either side), the headline band (full width, from -inf down to
    the lowest headline box's bottom + TOON_LINE_CLEAR; none without headline boxes), and each `extra`
    box (a counter label or number, the THEORY tag) padded TOON_LINE_CLEAR px. Owner T3: the band, not
    the text boxes, so a zoomed line never rises beside the headline."""
    k = K.TOON_LINE_CLEAR
    cuts: list[Rect] = [(-math.inf, K.TOON_CAPTION_TOP - k, math.inf, K.SAFE_BOTTOM_PX + k)]
    if head_rects:
        cuts.append((-math.inf, -math.inf, math.inf, max(r[3] for r in head_rects) + k))
    return cuts + [(x0 - k, y0 - k, x1 + k, y1 + k) for x0, y0, x1, y1 in extra]


def screen_lines(lines: list[list[Pt]], cam: Cam, cuts: list[Rect]) -> list[list[Pt]]:
    """World polylines through `cam`, then `cut` at `cuts`."""
    return [piece for pl in lines for piece in cut([cam(*p) for p in pl], cuts)]


def lines_path(lines: list[list[Pt]], cam: Cam, w: float, cuts: list[Rect]) -> str:
    """`screen_lines` stroked `line_w(w, cam.z)` px wide."""
    return "".join(stroke(pl, line_w(w, cam.z)) for pl in screen_lines(lines, cam, cuts))


def rings_path(ells: list[Ell], cam: Cam, w: float, cuts: list[Rect]) -> str:
    """World ellipses as closed TOON_RING_PTS-point polylines (first point repeated) through `cam`,
    cut at `cuts` and stroked `w` px wide (not zoom-scaled)."""
    rings = [circle_pts(x, y, rx, ry, K.TOON_RING_PTS) for x, y, rx, ry in ells]
    return "".join(stroke(pl, w) for pl in screen_lines([r + r[:1] for r in rings], cam, cuts))


def ellipses_path(ells: list[Ell], cam: Cam) -> str:
    """Filled world ellipses through `cam`: `smooth` of 10 `circle_pts`, radii x cam.z."""
    return "".join(smooth(circle_pts(*cam(x, y), rx * cam.z, ry * cam.z)) for x, y, rx, ry in ells)


# Rings ---------------------------------------------------------------------------------------------

def ring_room(c: Pt, ratio: float, boxes: list[Rect]) -> float:
    """The largest x radius an ellipse (y radius `ratio` x it) at screen point `c` may have and stay in
    the frame and off every box (a box's gap is max(x gap, y gap / ratio)), less TOON_RING_GAP and
    TOON_RING_W. Can be negative."""
    cx, cy = c
    room = min(cx, K.WIDTH - cx, cy / ratio, (K.HEIGHT - cy) / ratio)
    for r in boxes:
        gx, gy = max(r[0] - cx, cx - r[2], 0.0), max(r[1] - cy, cy - r[3], 0.0)
        room = min(room, max(gx, gy / ratio))
    return room - K.TOON_RING_GAP - K.TOON_RING_W


def fading_rings(sources: list[Source], ratio: float, boxes: list[Rect]) -> list[Ring]:
    """TOON_RING_N evenly spaced rings per source, each growing from the inner radius to the source's
    room and fading as it grows. Room: min(wanted, ring_room), and for each other source at most half
    the way to it (max(x gap, y gap / ratio) / 2) less TOON_RING_W. A source whose room is not over its
    inner radius has no rings. Ring j: v = (progress + j / TOON_RING_N) mod 1, rx = inner + (room -
    inner) x v, ry = rx x ratio, fade index min(len(TOON_RING_FADES) - 1, int(v x len))."""
    out: list[Ring] = []
    fades = len(K.TOON_RING_FADES)
    for c, most, inner, u in sources:
        room = min(most, ring_room(c, ratio, boxes))
        for d, _, _, _ in sources:
            if d != c:
                room = min(room, max(abs(d[0] - c[0]), abs(d[1] - c[1]) / ratio) / 2 - K.TOON_RING_W)
        if room <= inner:
            continue
        for j in range(K.TOON_RING_N):
            v = (u + j / K.TOON_RING_N) % 1
            rx = inner + (room - inner) * v
            out.append((c[0], c[1], rx, rx * ratio, min(fades - 1, int(v * fades))))
    return out


def ring_events(rings: list[Ring], t0: float, t1: float, rgb: str) -> list[str]:
    """One TOON_UNDER_LAYER["ring"] event per fade step that has rings: those rings as closed
    TOON_RING_PTS-point TOON_RING_W px strokes in `rgb` at that step's alpha."""
    evs = []
    for f, alpha in enumerate(K.TOON_RING_FADES):
        pls = [circle_pts(cx, cy, rx, ry, K.TOON_RING_PTS) for cx, cy, rx, ry, fade in rings if fade == f]
        path = "".join(stroke(pts + pts[:1], K.TOON_RING_W) for pts in pls)
        if path:
            evs.append(shape(t0, t1, K.TOON_UNDER_LAYER["ring"], path, rgb, alpha=alpha))
    return evs


# Flip calendar -------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Calendar:
    """A placed flip calendar (toon/scene.py places it): the page `rect` (frame px) at `scale`, shown
    `start` to `end`; `reveals`, when each page shows (`flip_times`); the spoken `year` and `month`
    (a TOON_MONTHS name, or "")."""

    rect: Rect
    scale: float
    start: float
    end: float
    year: str
    month: str
    reveals: tuple[float, ...]


def flip_times(a: float, t: float) -> list[float]:
    """When the pages show, the last at the word time `t` for a scene from `a`: step = max(2 / FPS,
    min(TOON_CAL_STEP_S, (t - a) / TOON_CAL_STEPS)), n = min(TOON_CAL_STEPS, int((t - a) / step +
    1e-9)), and the times t - (n - j) x step for j in 0..n."""
    step = max(2 / K.FPS, min(K.TOON_CAL_STEP_S, (t - a) / K.TOON_CAL_STEPS))
    n = min(K.TOON_CAL_STEPS, int((t - a) / step + 1e-9))
    return [t - (n - j) * step for j in range(n + 1)]


def calendar_steps(year: str, month: str, n: int) -> list[tuple[str, str]]:
    """The n + 1 pages (year, month) counting up to the spoken date: years for a bare year (month ""),
    else months across year ends, month names from TOON_MONTHS."""
    if not month:
        return [(str(int(year) - n + j), "") for j in range(n + 1)]
    end = int(year) * 12 + K.TOON_MONTHS.index(month)
    return [(str(k // 12), K.TOON_MONTHS[k % 12]) for k in range(end - n, end + 1)]


def _page(cal: Calendar, t0: float, t1: float, layer: int, height: float) -> list[str]:
    x0, top, x1, _ = cal.rect

    def rect(y1: float) -> str:
        return poly([(x0, top), (x1, top), (x1, y1), (x0, y1)])

    line, head = K.TOON_RGB["line"], min(K.TOON_CAL_HEAD * cal.scale, height)
    return [
        shape(t0, t1, layer, rect(top + height), K.TOON_RGB["bg"], line, K.TOON_LINE_PX),
        shape(t0, t1, layer, rect(top + head), K.TOON_RGB["accent"], line, K.TOON_LINE_PX),
    ]


def _date(cal: Calendar, t0: float, t1: float, layer: int, year: str, month: str) -> list[str]:
    x0, top, x1, bottom = cal.rect
    head = K.TOON_CAL_HEAD * cal.scale

    def text(y: float, size: float, rgb: str, s: str) -> str:
        block = (f"{{\\an5\\1c{ass_colour(rgb)}\\pos({(x0 + x1) / 2:g},{y:g})"
                 f"\\fs{round(size * cal.scale)}\\bord0\\shad0}}")
        return dialogue(t0, t1, layer, block + s, CARD_STYLE)

    evs = [text(top + (head + bottom - top) / 2, K.TOON_CAL_YEAR_SIZE, K.TOON_RGB["line"], year)]
    if month:
        evs.append(text(top + head / 2, K.TOON_CAL_MONTH_SIZE, K.TOON_RGB["bg"], month.upper()))
    return evs


def _flip(cal: Calendar, lift: float, gone: float) -> list[str]:
    """The page lifting off its hinge from `lift` to `gone`, one event per frame, only as far as still
    covers the next date: a blank falling page strobes."""
    h = cal.rect[3] - cal.rect[1]
    year_y = (K.TOON_CAL_HEAD * cal.scale + h) / 2
    lifted = year_y + K.TOON_CAL_YEAR_SIZE * cal.scale * K.TOON_CAP_LINE / 2 + K.TOON_LINE_PX
    evs = []
    for k, t0, t1 in frame_spans(lift, gone):
        u = min(1.0, ((k + 1) / K.FPS - lift) / (gone - lift))
        evs += _page(cal, t0, t1, K.TOON_OVER_LAYER["cal_flip"], h - (h - lifted) * u)
    return evs


def calendar_events(cal: Calendar) -> list[str]:
    """The calendar's over.ass events (TOON_OVER_LAYER "cal*"): the page (TOON_RGB bg, accent header
    TOON_CAL_HEAD x scale, TOON_LINE_PX line borders) all its time; each page's date (year centred in
    the body, upper-case month in the header, CARD_STYLE text in TOON_RGB line and bg) from the
    previous page's lift to its own; in each step's second half the page lifts off its hinge, its own
    date on it, one event per frame (`frame_spans`), lifting only as far as still covers the next
    date, so every frame shows one whole date; the two hinge holes on top all its time."""
    x0, top, x1, bottom = cal.rect
    layers = K.TOON_OVER_LAYER
    reveals = cal.reveals
    lifts = [a + (b - a) / 2 for a, b in zip(reveals, reveals[1:], strict=False)]
    evs = _page(cal, cal.start, cal.end, layers["cal"], bottom - top)
    for j, (year, month) in enumerate(calendar_steps(cal.year, cal.month, len(reveals) - 1)):
        shown = lifts[j - 1] if j else cal.start
        left = lifts[j] if j < len(lifts) else cal.end
        evs += _date(cal, shown, left, layers["cal_text"], year, month)
        if j < len(lifts):
            evs += _date(cal, left, reveals[j + 1], layers["cal_flip_text"], year, month)
            evs += _flip(cal, left, reveals[j + 1])
    radius, points = K.TOON_CAL_HOLE[0] * cal.scale, K.TOON_CAL_HOLE[1]
    holes = "".join(
        smooth(circle_pts((x0 + x1) / 2 + side * (x1 - x0) / 4, top, radius, radius, points))
        for side in (-1, 1)
    )
    evs.append(shape(cal.start, cal.end, layers["cal_rings"], holes,
                     K.TOON_RGB["bg"], K.TOON_RGB["line"], K.TOON_LINE_PX))
    return evs


# Ice -------------------------------------------------------------------------------------------------

def _ice_cuts(xs: list[float], widest: float) -> list[float]:
    pitch = max(K.TOON_ICE_PANEL_MIN, K.TOON_ICE_PITCH * widest)
    cuts = [(a + b) / 2 for a, b in zip(xs, xs[1:], strict=False) if b - a > K.TOON_ICE_CUT_GAP * widest]
    cuts += list(np.arange(xs[0] - pitch / 2, K.TOON_ICE_X[0], -pitch))
    cuts += list(np.arange(xs[-1] + pitch / 2, K.TOON_ICE_X[1], pitch))
    return sorted(float(x) for x in cuts)


def _moved(pts: list[Pt], dx: float) -> list[Pt]:
    return [(x + dx, y) for x, y in pts]


class Ice:
    """Ice ground: a translucent sheet over the ground, the ground members frozen into it. Cracks run
    between the ground instances (and every pitch out to TOON_ICE_X beyond them); they grow over
    TOON_CRACK_GROW_S from `crack_t` (the scene's first shove; None: never) and split the sheet into
    panels, and each panel moves with the instances in it: `dx(member, t)` is a member's slide offset
    in world px (the scene passes speed x layout.slide_time). Ice reads only a member's `place`, its
    instances' `x` and `width(inst)`.

    Attributes: `cuts` (sorted crack x), `cracks` (one TOON_ICE_CRACK_PTS-point polyline per cut, the
    horizon to TOON_WORLD_BOTTOM, x jittered by rng.uniform per point, cut order), `panels` (closed
    point lists between neighbouring edges, TOON_ICE_X ends included), `carriers` (per panel the ground
    members with an instance in it, bisect on `cuts`), `glints` ((panel, x, y), per panel TOON_GLINTS
    times rng.uniform x then y, only on panels wider than TOON_GLINT_MIN inside the frame)."""

    def __init__(
        self, members: list[Member], crack_t: float | None, rng: random.Random,
        dx: Callable[[Member, float], float],
    ) -> None:
        ground = [(m, i) for m in members if m.place == "ground" for i in m.insts]
        widest = max((m.width(i) for m, i in ground), default=K.TOON_ICE_PANEL_MIN)
        self.cuts = _ice_cuts(sorted(i.x for _, i in ground) or [K.WIDTH / 2], widest)
        top, steps = K.TOON_HORIZON_Y, K.TOON_ICE_CRACK_PTS - 1
        ys = [top + (K.TOON_WORLD_BOTTOM - top) * j / steps for j in range(steps + 1)]
        jitter = K.TOON_ICE_JITTER
        self.cracks = [[(x + rng.uniform(-jitter, jitter), y) for y in ys] for x in self.cuts]
        left, right = K.TOON_ICE_X
        edges = [[(left, ys[0]), (left, ys[-1])], *self.cracks, [(right, ys[0]), (right, ys[-1])]]
        self.panels = [a + b[::-1] for a, b in zip(edges, edges[1:], strict=False)]
        self.carriers: list[list[Member]] = [[] for _ in self.panels]
        for m, i in ground:
            self.carriers[bisect.bisect(self.cuts, i.x)].append(m)
        self.glints = self._glints(rng)
        self.crack_t = crack_t
        self._dx = dx

    def _glints(self, rng: random.Random) -> list[tuple[int, float, float]]:
        bounds = [K.TOON_ICE_X[0], *self.cuts, K.TOON_ICE_X[1]]
        from_left, from_right, under, over = K.TOON_GLINT_INSET
        out = []
        for p, (a, b) in enumerate(zip(bounds, bounds[1:], strict=False)):
            lo, hi = max(0, a), min(K.WIDTH, b)
            if hi - lo <= K.TOON_GLINT_MIN:
                continue
            for _ in range(K.TOON_GLINTS):
                x = rng.uniform(lo + from_left, hi - from_right)
                out.append((p, x, rng.uniform(K.TOON_HORIZON_Y + under, K.HEIGHT - over)))
        return out

    def panel_dx(self, p: int, t: float) -> float:
        """Panel p's offset at `t`: the largest `dx` of its carriers, 0 with none."""
        return max((self._dx(m, t) for m in self.carriers[p]), default=0.0)

    def _sheet(
        self, u: float, dxs: list[float], t0: float, t1: float, cam: Cam
    ) -> tuple[list[str], list[list[Pt]]]:
        """The fill events and the world edges to outline: the whole sheet, or the panels once cracked."""
        ice, alpha = K.TOON_RGB["ice"], K.TOON_ICE_ALPHA
        if u < K.TOON_CRACK_GROW_S:
            (left, right), top, low = K.TOON_ICE_X, K.TOON_HORIZON_Y, K.TOON_WORLD_BOTTOM
            whole: list[Pt] = [(left, top), (right, top), (right, low), (left, low)]
            path = poly([cam(*p) for p in whole])
            return [shape(t0, t1, K.TOON_UNDER_LAYER["ice"], path, ice, alpha=alpha)], [whole + whole[:1]]
        evs = []
        for layer, slid in (("ice", False), ("ice_moving", True)):
            path = "".join(
                poly([cam(*q) for q in _moved(pn, dxs[p])])
                for p, pn in enumerate(self.panels)
                if (dxs[p] != 0) == slid
            )
            if path:
                evs.append(shape(t0, t1, K.TOON_UNDER_LAYER[layer], path, ice, alpha=alpha))
        return evs, [_moved(pn + pn[:1], dxs[p]) for p, pn in enumerate(self.panels)]

    def events(self, t: float, t0: float, t1: float, cam: Cam, cuts: list[Rect]) -> list[str]:
        """The ice at `t`, events t0 to t1. Before the crack has grown: the whole sheet (TOON_UNDER_LAYER
        "ice", TOON_RGB ice at TOON_ICE_ALPHA, no border) and, from crack_t, the cracks drawn to
        max(2, ceil(points x u / TOON_CRACK_GROW_S)) points. After: the panels, still ones on "ice" and
        moved ones on "ice_moving". Then the sheet's or panels' edges and the cracks in TOON_RGB line,
        and the glints in TOON_ICE_GLINT, on "ice_line", `line_w` wide and cut at `cuts`."""
        u = -math.inf if self.crack_t is None else t - self.crack_t
        dxs = [self.panel_dx(p, t) if u >= 0 else 0.0 for p in range(len(self.panels))]
        evs, edges = self._sheet(u, dxs, t0, t1, cam)
        cracks: list[list[Pt]] = []
        if 0 <= u < K.TOON_CRACK_GROW_S:
            n = max(2, math.ceil(K.TOON_ICE_CRACK_PTS * u / K.TOON_CRACK_GROW_S))
            cracks = [crack[:n] for crack in self.cracks]
        dx, dy = K.TOON_GLINT_VEC
        glints = [[(x + dxs[p], y), (x + dxs[p] + dx, y + dy)] for p, x, y in self.glints]
        line = K.TOON_RGB["line"]
        for pls, rgb in ((cracks, line), (edges, line), (glints, K.TOON_ICE_GLINT)):
            path = lines_path(pls, cam, K.TOON_LINE_PX, cuts)
            if path:
                evs.append(shape(t0, t1, K.TOON_UNDER_LAYER["ice_line"], path, rgb))
        return evs

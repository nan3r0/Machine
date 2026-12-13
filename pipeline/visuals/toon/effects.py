"""Toon effects: drawing primitives, backdrop lines, particles, rings, the flip calendar and ice
(contract; p3g-effects implements it).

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

import random
from collections.abc import Callable
from dataclasses import dataclass

from pipeline.visuals.toon.layout import Member
from pipeline.visuals.toon.types import Cam, Pt, Rect

Ell = tuple[float, float, float, float]  # cx, cy, rx, ry
Ring = tuple[float, float, float, float, int]  # screen cx, cy, rx, ry, index into TOON_RING_FADES
Source = tuple[Pt, float, float, float]  # screen centre, wanted largest x radius, inner x radius, progress
Particles = Callable[[float], tuple[list[list[Pt]], list[Ell]]]


# Drawing primitives ------------------------------------------------------------------------------

def poly(pts: list[Pt]) -> str:
    """A closed polygon: "m x y l x y x y ... " (one trailing space)."""
    raise NotImplementedError("p3g-effects")


def smooth(pts: list[Pt]) -> str:
    """A closed Catmull-Rom curve through `pts` as cubic beziers: "m p0 " then, for each point i, "b c1
    c2 p(i+1) " with c1 = p(i) + (p(i+1) - p(i-1)) / 6 and c2 = p(i+1) - (p(i+2) - p(i)) / 6, indices
    wrapping."""
    raise NotImplementedError("p3g-effects")


def circle_pts(cx: float, cy: float, rx: float, ry: float | None = None, n: int = 10) -> list[Pt]:
    """`n` points on the ellipse, the first at angle 0 (cx + rx, cy), counter-clockwise in maths terms
    (y grows down the screen). `ry` defaults to `rx`."""
    raise NotImplementedError("p3g-effects")


def stroke(pts: list[Pt], w: float) -> str:
    """An open polyline `w` px wide as one `poly` quad per segment, offset w / 2 along each segment's
    normal; a zero-length segment is a zero-width quad. One point gives ""."""
    raise NotImplementedError("p3g-effects")


def line_w(w: float, z: float) -> float:
    """A line `w` px wide at home seen at zoom `z`: w x z, at most TOON_LINE_MAX_PX (owner T3)."""
    raise NotImplementedError("p3g-effects")


def shape(
    start: float, end: float, layer: int, path: str, fill: str, line: str | None = None,
    bord: float = 0, alpha: str = "00", blur: float = 0,
) -> str:
    """A SHAPE_STYLE dialogue drawing `path` in frame px: override block "{\\an7\\pos(0,0)\\1c<fill>
    \\1a&H<alpha>&" then "\\3c<line>\\bord<bord>" (or "\\bord0" without a line), "\\blur<blur>" when
    blur, then "\\shad0\\p1}", the path and "{\\p0}". Colours are hex RGB through ass_colour; `alpha`
    is two hex digits (00 opaque); numbers print with "%g"."""
    raise NotImplementedError("p3g-effects")


def outline(start: float, end: float, layer: int, path: str, rgb: str, px: float) -> str:
    """`shape` of `path` with a clear fill (alpha FF) and a `px` px `rgb` border."""
    raise NotImplementedError("p3g-effects")


def frame_spans(t0: float, t1: float) -> list[tuple[int, float, float]]:
    """(frame k, event start, event end) for each frame shown in [t0, t1): k from ceil(t0 x FPS) to
    ceil(t1 x FPS) - 1 (1e-9 slack), the event (k -/+ 0.5) / FPS clamped into [t0, t1], so centisecond
    rounding never shows a frame twice or skips one."""
    raise NotImplementedError("p3g-effects")


# Ground and particles (world px; the camera maps them) -------------------------------------------

def ground_shapes(ground: str, rng: random.Random) -> list[list[Pt]]:
    """The backdrop polylines of a TOON_GROUNDS value, world px ("Ground" in constants.py).
    "none" and "sky": none. "water": the far shore (no draws), then per wave row one rng.uniform x0 in
    TOON_WAVE_X0, the row's x running range(int(x0), int(x0) + TOON_WAVE_LEN, TOON_WAVE_STEP).
    Land ("plain", "cracked", "ice"): the horizon line, then per mark rng.uniform x then y, and for a
    cracked mark per step rng.uniform x step then y step."""
    raise NotImplementedError("p3g-effects")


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
    raise NotImplementedError("p3g-effects")


def splash(u: float, at: Pt, rng: random.Random) -> list[Ell]:
    """Drops `u` s into a looping splash from `at`: per drop uniform spread share (-1 to 1), uniform
    speed, random() phase; w = ((u / cycle) + phase) mod 1 x cycle; a drop is at (x + share x spread x
    w, y - speed x w + gravity x w^2) and shows while no more than the allowed px below `at`."""
    raise NotImplementedError("p3g-effects")


# Cutting lines -----------------------------------------------------------------------------------

def inside(a: Pt, b: Pt, r: Rect) -> tuple[float, float]:
    """The part (u0, u1) of segment a-b inside `r` (Liang-Barsky); u0 >= u1 when it misses. A segment
    parallel to an edge and outside it misses. Infinite rect edges are allowed."""
    raise NotImplementedError("p3g-effects")


def cut(pts: list[Pt], rects: list[Rect]) -> list[list[Pt]]:
    """The pieces of a screen polyline outside every rect, cut exactly at the rect edges. Pieces that
    meet at a kept vertex stay one piece."""
    raise NotImplementedError("p3g-effects")


def line_cuts(head_rects: list[Rect], extra: list[Rect]) -> list[Rect]:
    """The screen boxes backdrop lines stop at: the caption band (full width, TOON_CAPTION_TOP to
    SAFE_BOTTOM_PX, TOON_LINE_CLEAR px either side), the headline band (full width, from -inf down to
    the lowest headline box's bottom + TOON_LINE_CLEAR; none without headline boxes), and each `extra`
    box (a counter label or number, the THEORY tag) padded TOON_LINE_CLEAR px. Owner T3: the band, not
    the text boxes, so a zoomed line never rises beside the headline."""
    raise NotImplementedError("p3g-effects")


def screen_lines(lines: list[list[Pt]], cam: Cam, cuts: list[Rect]) -> list[list[Pt]]:
    """World polylines through `cam`, then `cut` at `cuts`."""
    raise NotImplementedError("p3g-effects")


def lines_path(lines: list[list[Pt]], cam: Cam, w: float, cuts: list[Rect]) -> str:
    """`screen_lines` stroked `line_w(w, cam.z)` px wide."""
    raise NotImplementedError("p3g-effects")


def rings_path(ells: list[Ell], cam: Cam, w: float, cuts: list[Rect]) -> str:
    """World ellipses as closed TOON_RING_PTS-point polylines (first point repeated) through `cam`,
    cut at `cuts` and stroked `w` px wide (not zoom-scaled)."""
    raise NotImplementedError("p3g-effects")


def ellipses_path(ells: list[Ell], cam: Cam) -> str:
    """Filled world ellipses through `cam`: `smooth` of 10 `circle_pts`, radii x cam.z."""
    raise NotImplementedError("p3g-effects")


# Rings ---------------------------------------------------------------------------------------------

def ring_room(c: Pt, ratio: float, boxes: list[Rect]) -> float:
    """The largest x radius an ellipse (y radius `ratio` x it) at screen point `c` may have and stay in
    the frame and off every box (a box's gap is max(x gap, y gap / ratio)), less TOON_RING_GAP and
    TOON_RING_W. Can be negative."""
    raise NotImplementedError("p3g-effects")


def fading_rings(sources: list[Source], ratio: float, boxes: list[Rect]) -> list[Ring]:
    """TOON_RING_N evenly spaced rings per source, each growing from the inner radius to the source's
    room and fading as it grows. Room: min(wanted, ring_room), and for each other source at most half
    the way to it (max(x gap, y gap / ratio) / 2) less TOON_RING_W. A source whose room is not over its
    inner radius has no rings. Ring j: v = (progress + j / TOON_RING_N) mod 1, rx = inner + (room -
    inner) x v, ry = rx x ratio, fade index min(len(TOON_RING_FADES) - 1, int(v x len))."""
    raise NotImplementedError("p3g-effects")


def ring_events(rings: list[Ring], t0: float, t1: float, rgb: str) -> list[str]:
    """One TOON_UNDER_LAYER["ring"] event per fade step that has rings: those rings as closed
    TOON_RING_PTS-point TOON_RING_W px strokes in `rgb` at that step's alpha."""
    raise NotImplementedError("p3g-effects")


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
    raise NotImplementedError("p3g-effects")


def calendar_steps(year: str, month: str, n: int) -> list[tuple[str, str]]:
    """The n + 1 pages (year, month) counting up to the spoken date: years for a bare year (month ""),
    else months across year ends, month names from TOON_MONTHS."""
    raise NotImplementedError("p3g-effects")


def calendar_events(cal: Calendar) -> list[str]:
    """The calendar's over.ass events (TOON_OVER_LAYER "cal*"): the page (TOON_RGB bg, accent header
    TOON_CAL_HEAD x scale, TOON_LINE_PX line borders) all its time; each page's date (year centred in
    the body, upper-case month in the header, CARD_STYLE text in TOON_RGB line and bg) from the
    previous page's lift to its own; in each step's second half the page lifts off its hinge, its own
    date on it, one event per frame (`frame_spans`), lifting only as far as still covers the next
    date, so every frame shows one whole date; the two hinge holes on top all its time."""
    raise NotImplementedError("p3g-effects")


# Ice -------------------------------------------------------------------------------------------------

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
        raise NotImplementedError("p3g-effects")

    def panel_dx(self, p: int, t: float) -> float:
        """Panel p's offset at `t`: the largest `dx` of its carriers, 0 with none."""
        raise NotImplementedError("p3g-effects")

    def events(self, t: float, t0: float, t1: float, cam: Cam, cuts: list[Rect]) -> list[str]:
        """The ice at `t`, events t0 to t1. Before the crack has grown: the whole sheet (TOON_UNDER_LAYER
        "ice", TOON_RGB ice at TOON_ICE_ALPHA, no border) and, from crack_t, the cracks drawn to
        max(2, ceil(points x u / TOON_CRACK_GROW_S)) points. After: the panels, still ones on "ice" and
        moved ones on "ice_moving". Then the sheet's or panels' edges and the cracks in TOON_RGB line,
        and the glints in TOON_ICE_GLINT, on "ice_line", `line_w` wide and cut at `cuts`."""
        raise NotImplementedError("p3g-effects")

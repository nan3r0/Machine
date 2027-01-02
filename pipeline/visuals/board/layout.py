"""Stations and the camera path from a board plan (Phase 3i, task p3i-layout). The director names things;
this module places them (.harness/handoffs/p3i-plan.md, "Canvas and camera"; docs/DESIGN.md). Contract:
signatures and docstrings are the Architect's.
"""

import math
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace

import numpy as np

from pipeline import constants as c
from pipeline.schema import (
    BoardCount,
    BoardDate,
    BoardFigure,
    BoardObject,
    BoardPlace,
    BoardThing,
    Script,
    WordTiming,
    board_cast_ids,
)
from pipeline.script import validate
from pipeline.visuals.board import figure, globe, ink, props, trace
from pipeline.visuals.board.camera import view_at
from pipeline.visuals.board.scenery import PRINTABLE, SetName, kit, scenery
from pipeline.visuals.board.types import (
    Box,
    Drawn,
    Key,
    Kind,
    Mark,
    Scene,
    Thing,
    Traced,
    View,
    done_at,
    reveal,
    seen,
)
from pipeline.visuals.toon.types import ToonError

# Drawing numbers of this module (constants.py is outside this task's paths_allowed, as in figure.py).
W, H = float(c.WIDTH), float(c.HEIGHT)
FX, FY = c.BOARD_FOCUS
SEEN_W, SEEN_H = float(c.SAFE_RIGHT_PX - c.SAFE_LEFT_PX), float(c.BOARD_CAPTION_TOP - c.SAFE_TOP_PX)
DRIFT = 1.03  # the camera's slow zoom between its arrival key and its leaving key
LIMIT = 0.97  # the share of the step limits a glide uses, so the frame grid cannot break them
EPS = 0.01  # px kept between the view and the paper's edge
SLACK = 0.06  # share of each view range kept off its ends
OPEN_BOTTOM = 1300.0  # where the last beat's things end, from its station's top, when it has no figure
FRAMED = 0.97  # the share of the tallest span a resting camera can frame that a station's things use
FIG_ALONE, FIG_SHARED, FIG_WITH_PLACE = 0.55, 0.4, 0.3  # a figure's height over the room from top to ground
FIG_SWEEP_S, FIG_SWEEP_MAX, FIG_GROW = 0.25, 40, 0.03  # a figure's target: its boxes swept over the beat
PAD_X, PAD_Y = 20.0, 12.0
GLOBE_FIT = 0.97  # the share of its slot a globe's disc fills
PLACE_SLOT = 2 * 1.05 * c.BOARD_PLACE_MIN_PX / 1.4 / GLOBE_FIT + 2 * PAD_Y  # a slot for a globe of r 120 px
PLACE_REST = 2 * PAD_Y + 120.0  # the least slot the other things keep beside a place's larger one
UNSPOKEN_SPREAD = 0.25  # the share of the rest of the beat between two unspoken cues
COPIES_TOL_STEP = 1.4
NAME_SLACK_S = 0.15  # the name is held this much longer than BOARD_NAME_HOLD_S, for the frame grid
MIN_GLIDE = 3


def layout(script: Script, timings: Sequence[WordTiming], drawings: Mapping[str, Traced],
           duration: float) -> Scene:
    """The built scene of `script`, which has a `board`, voiced with `timings` (one a narration word) and
    `duration` seconds long. `drawings` holds the traced painting of every cast id the plan draws.

    Beats: plan beat i runs from the start of its first word (0 for beat 0) to the start of the next
    beat's first word; the last plan beat ends where the loop line's first word starts, and the loop
    beat runs from there to `duration`.

    Stations: one box a plan beat, WIDTH x HEIGHT world px, with no gaps, laid out in two rows: the first
    ceil(n / 2) beats left to right, the rest right to left in the row below, ending under station 0, so
    the loop's return is one short move. With an odd count the cell under the last upper station holds
    no beat; the set of the first lower beat also covers it (one more column, its free box empty, counted
    as a station of that set), so the diagonal move there shows no bare paper. Neighbouring beats in a
    row with the same set share one scenery Thing over their stations (at most BOARD_SET_STATIONS_MAX a
    set; a longer run starts a new set), its `free` box i holding beat i's things. The camera's zoom is
    never under 1, so screen(view) always lies inside the sets' boxes: no bare paper at any edge. Every
    scenery Thing is cued at 0, its `length` the end of its first beat, so a set is drawn before the
    camera reaches it.

    Things: every thing but a figure lies inside its station's free box. A beat's things are stacked in
    it, and no object's slot is above the slot of a date, count or place of its beat: an object stands
    on its slot's bottom, so above one it reads as standing on it (p3i-look-land: antikythera's
    shipwreck stood on the 60 BC calendar; checks.py, rule stack). Only the slots are reordered; cues
    keep the plan's order. A date, place or count is cued
    on the start time of the word it is spoken on
    (validate.spoken_at; a place on its `said` when set); other things in order through the beat, the
    first when the camera has arrived at the beat's station (not before the beat starts). A beat is
    revisited, not drawn again, only when every thing it names equals one already drawn (same kind and
    fields; a figure never does), all in one earlier station, and the camera can get there within the
    step limits; then Scene.shows lists those things for it and the beat adds no Thing. Otherwise all its
    things are drawn in its own station. A date is one calendar of
    validate.timeline_years(start, end), start above end. Objects and copies are ink.draw_object of the
    traced drawing in the plan's tint. A count with a subject is props.copies of its traced drawing, all
    copies inside the station, `count` from the plan's number; when the copies would hold over
    BOARD_POINTS_MAX points the drawing's rings are thinned with trace.thin at a rising tolerance, rings
    left with under 3 points dropped, until they fit (not trace.simplify, which cuts the corners of a
    traced ring). The traced bronze-gear (730 px wide, 2,408 points) fits 35 copies at a tolerance of
    about 24 px; raises ToonError when a tolerance of the drawing's width / 20 still does not fit. The
    count's number is the n whose validate.number_words(str(n)) equals number_words of the plan's
    number. A count over SHOT_MANY_MAX or with no subject is props.numeral
    (validate.board_problems refuses a director plan with a subject over SHOT_MANY_MAX; lettering it
    is the fallback for a plan that never went through board_problems, such as a fixture). A figure
    is figure.figure with its x inside the free box, standing on the set's
    ground (sky: on the free box's bottom, since the sky's ground is its box's bottom edge, which the
    picture area never shows without bare paper). A swimming figure (action swim, seabed only:
    board_problems refuses it elsewhere, since the sea set's free box is above its water line and the
    diver swam in the air) swims inside the free box, its feet above the sand. Every
    place, alone in its beat or not, is shown at least BOARD_PLACE_MIN_PX across on screen before the
    cue of the next thing drawn after it (checks.py, rule place), and at types.judged_at of its beat
    (p3i-look-land: the critic frame of antikythera's beat 2 showed Greece 19 px across). The globe does
    the zoom (globe.globe: its map zooms in on the place over the last BOARD_PLACE_ZOOM_S of its reveal,
    so the place is grown by `done`), not the camera: a place's globe
    has a radius of at least 1.05 x BOARD_PLACE_MIN_PX / 1.4 (120 px; a place's slot is made taller than
    an equal share of the free box when needed: antikythera's beat 2 globe was r 89 under a date and
    over a figure), the next thing's cue comes at or after the place's done + BOARD_PLACE_ZOOM_S, a
    hold on the grown place (an unspoken next thing is cued later when needed; types.Thing pins the
    globe's length to its beat's end, so its reveal is never shortened), and the camera keeps the
    whole globe in view at a zoom of at least 1 until then (p3i-look-contracts, ruling (a): Greece
    was a 190 px globe with a black smudge; a camera zoom to 160 px needed 15x, about 70 frames in
    and out, where the beat had 15).

    Channel name: on at most BOARD_NAME_MAX_SURFACES sets of the video, each in PRINTABLE, lettered by
    the set (print_name), and the camera frames it for at least BOARD_NAME_HOLD_S at a zoom where its
    letters are at least BOARD_NAME_MIN_PX high on screen. A set carries it only where that hold fits
    its beats within the step limits and every other rule here (a one-station set at a row's end needs
    a zoom of about 3.4 to show its right margin); none when no set allows it.

    Camera: a key at every cue, arriving at the cue, so that the thing's `focus` when set, else its box,
    lies inside seen(view) from its cue to its cue + done (when the next cue comes sooner, the view
    frames both). At types.judged_at(scene, i) every thing of Scene.shows[i] (its focus when set, else
    its box) lies inside seen(view), so the critic's frame of a beat shows what it names. Travel between
    stations takes the end of the beat before and, when the next beat's first thing is not spoken (so it is
    cued on the camera's arrival), may run into that beat. When a beat's first thing is spoken, the camera
    stays on the station before until it can leave and arrive by that word's start, so it never waits in
    an empty set for a late word (p3i-look-contracts; checks.py, rule empty). While the camera rests in a
    beat (from its arrival key to its leaving key, so also at types.judged_at), screen(view) lies inside
    that beat's set box: a resting view never shows a neighbouring set, a set's edge, or the row below;
    only a glide between stations may, and neighbouring sets meet without a seam (scenery.scenery: fills
    to every box edge, the ground line reaching each side edge at `ground`), so the glide crosses an
    unbroken floor line and never bare paper (docs/DESIGN.md: ground and sky run past the screen edge
    at every zoom). In an outdoor set the top of a resting screen(view) lies above the vertical middle
    of the beat's free box, where scenery.scenery keeps the sky (p3i-look-land: a land beat at zoom
    1.55 was flat green). Between keys the camera drifts, so no two consecutive keys are the same view.
    From frame to frame the centre moves at most BOARD_STEP_MAX of seen(view)'s width and the zoom
    changes by at most a factor BOARD_ZOOM_STEP_MAX. The loop beat goes back to beat 0's first view
    and ends on exactly the view of the first frame.

    Raises toon.types.ToonError when the script has no board, a drawing is missing, or the timings are
    not the script's words."""
    return _Layout(script, timings, drawings, duration).scene()


Rect = tuple[float, float, float, float]
"""The x0, x1, y0, y1 range of the view points that frame some boxes."""


@dataclass(frozen=True)
class _Trip:
    """A camera trip: its leaving key and arrival key, and `via`, the corner of a trip across rows."""

    left: Key
    arrive: Key
    via: Key | None = None

    @property
    def keys(self) -> list[Key]:
        return [self.left, *([self.via] if self.via else []), self.arrive]


@dataclass(frozen=True)
class _Frame:
    zoom: float
    rect: Rect


def _union(boxes: Sequence[Box]) -> Box:
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes),
            max(b[3] for b in boxes))


def _meets(a: Box, b: Box) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _bounds(marks: Sequence[Mark]) -> Box:
    pts = np.concatenate([p for m in marks for p in m.paths])
    lo, hi = pts.min(axis=0), pts.max(axis=0)
    return (float(lo[0]), float(lo[1]), float(hi[0]), float(hi[1]))


def _rect(box: Box, zoom: float, paper: Box) -> Rect | None:
    """Where the view point may stand at `zoom` (and at its drifted zoom) so `box` is in seen(view) and
    screen(view) is on the paper, a little off the ends; None when it cannot."""
    lo_x, hi_x, lo_y, hi_y = -math.inf, math.inf, -math.inf, math.inf
    for k in (zoom, zoom * DRIFT):
        lo_x = max(lo_x, box[2] - (c.SAFE_RIGHT_PX - FX) / k, paper[0] + FX / k + EPS)
        hi_x = min(hi_x, box[0] + (FX - c.SAFE_LEFT_PX) / k, paper[2] - (W - FX) / k - EPS)
        lo_y = max(lo_y, box[3] - (c.BOARD_CAPTION_TOP - FY) / k, paper[1] + FY / k + EPS)
        hi_y = min(hi_y, box[1] + (FY - c.SAFE_TOP_PX) / k, paper[3] - (H - FY) / k - EPS)
    if lo_x > hi_x or lo_y > hi_y:
        return None
    dx, dy = SLACK * (hi_x - lo_x), SLACK * (hi_y - lo_y)
    return lo_x + dx, hi_x - dx, lo_y + dy, hi_y - dy


def _frame(boxes: Sequence[Box], zmin: float, paper: Box) -> _Frame | None:
    """The least zoom from `zmin` (never under 1) at which `boxes` can be framed, with its view range."""
    box = _union(boxes)
    cap = min(SEEN_W / max(box[2] - box[0], 1e-9), SEEN_H / max(box[3] - box[1], 1e-9))
    zoom = max(1.0, zmin)
    while zoom <= cap:
        rect = _rect(box, zoom, paper)
        if rect:
            return _Frame(zoom, rect)
        zoom *= 1.01
    return None


def _centred(boxes: Sequence[Box], zmin: float, paper: Box) -> _Frame:
    """The frame when none fits: the boxes' middle at zoom `zmin`, pulled onto the paper (the checks
    report the box that is then cut off)."""
    x0, y0, x1, y1 = _union(boxes)
    zoom = max(1.0, zmin)
    off = ((c.SAFE_LEFT_PX - FX) + (c.SAFE_RIGHT_PX - FX)) / 2
    x = min(max((x0 + x1) / 2 - off / zoom, paper[0] + FX / zoom), paper[2] - (W - FX) / zoom)
    y = min(max((y0 + y1) / 2, paper[1] + FY / zoom), paper[3] - (H - FY) / zoom)
    return _Frame(zoom, (x, x, y, y))


def _near(a: tuple[float, float], b: tuple[float, float]) -> tuple[float, float]:
    """The point of range `a` nearest to range `b`."""
    if a[1] < b[0]:
        return a[1], a[1]
    if b[1] < a[0]:
        return a[0], a[0]
    mid = (max(a[0], b[0]) + min(a[1], b[1])) / 2
    return mid, mid


def _between(a: Rect, b: Rect) -> tuple[tuple[float, float], tuple[float, float]]:
    """The nearest points of two view ranges, one in each."""
    xa, xb = _near(a[:2], b[:2])[0], _near(b[:2], a[:2])[0]
    ya, yb = _near(a[2:], b[2:])[0], _near(b[2:], a[2:])[0]
    return (xa, ya), (xb, yb)


def _lerp(a: View, b: View, u: float) -> View:
    ease = u * u * (3 - 2 * u)
    return View(a.x + (b.x - a.x) * ease, a.y + (b.y - a.y) * ease, a.zoom * (b.zoom / a.zoom) ** ease)


def _glide_ok(a: View, b: View, n: int) -> bool:
    prev = a
    for k in range(1, n + 1):
        v = _lerp(a, b, k / n)
        box = seen(prev)
        if math.hypot(v.x - prev.x, v.y - prev.y) > LIMIT * c.BOARD_STEP_MAX * (box[2] - box[0]):
            return False
        if max(v.zoom / prev.zoom, prev.zoom / v.zoom) > 1 + LIMIT * (c.BOARD_ZOOM_STEP_MAX - 1):
            return False
        prev = v
    return True


def _glide_s(a: View, b: View) -> float:
    """The least seconds a smoothstep from `a` to `b` takes within the camera's step limits."""
    hi = MIN_GLIDE
    while not _glide_ok(a, b, hi):
        hi *= 2
    lo = hi // 2 if hi > MIN_GLIDE else MIN_GLIDE - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (lo, mid) if _glide_ok(a, b, mid) else (mid, hi)
    return hi / c.FPS


def _corner(a: View, b: View) -> View | None:
    """Where a trip across rows turns: along the upper row, whose stations are all drawn, then up or down
    at the lower station's column, so the camera never sweeps empty paper between the rows. None for a
    trip within a row or of at most a station sideways."""
    if abs(b.y - a.y) < H / 2 or abs(b.x - a.x) <= W:
        return None
    zoom = min(a.zoom, b.zoom)
    return View(b.x, a.y, zoom) if b.y > a.y else View(a.x, b.y, zoom)


def _done_frame(cue: float, length: float) -> float:
    """The first frame more than 1 ms after the reveal of a thing cued at `cue` is over (checks.RULES)."""
    return (math.floor((cue + done_at(length) + 0.001) * c.FPS) + 1) / c.FPS


_UNITS = {validate.number_words(str(n))[0]: n for n in range(20)}
_TENS = {validate.number_words(str(n))[0]: n for n in range(20, 100, 10)}
_SCALES = {"thousand": 10**3, "million": 10**6, "billion": 10**9, "trillion": 10**12}


def _count_value(number: str) -> int | None:
    """The count a plan's `number` says, in digits (commas allowed) or in words; None when it is neither."""
    if re.fullmatch(r"\d[\d,]*", number):
        return int(number.replace(",", ""))
    total = part = 0
    for word in validate.number_words(number):
        if word in _UNITS:
            part += _UNITS[word]
        elif word in _TENS:
            part += _TENS[word]
        elif word == "hundred":
            part *= 100
        elif word in _SCALES:
            total, part = total + part * _SCALES[word], 0
        else:
            return None
    return total + part


# Things: one spec a thing of the plan, its place and its drawing, before the timeline gives it a cue.

Make = Callable[[float, float], Callable[[float], Drawn]]


@dataclass(frozen=True)
class _Spec:
    id: int
    beat: int
    kind: Kind
    key: str
    word: int | None
    target: Box
    make: Make
    count: int = 0
    cell: int = 0
    said: str = ""
    pose: Callable[[float, float], Callable[[float], dict[str, tuple[float, float]]]] | None = None
    height: float = 0.0
    focus: Box | None = None


FULL = 3 * c.BOARD_REVEAL_S  # a time at which every reveal is over


def _slots(things: Sequence[BoardThing], free: Box, ground: float, top: float) -> list[Box]:
    """A box a thing, stacked in the free box from `top`; a figure's slot stands on `ground` and is as
    high as the figure. A place's slot is at least PLACE_SLOT high (r 120 px) when the others can keep
    PLACE_REST. Objects take the lowest slots (an object stands on its slot's bottom, so one above a date,
    count or place would stand on it); the boxes come back in the order of `things`."""
    rest = [t for t in things if not isinstance(t, BoardFigure)]
    places = sum(isinstance(t, BoardPlace) for t in rest)
    x0, x1 = free[0] + PAD_X, free[2] - PAD_X
    share = FIG_ALONE if not rest else FIG_WITH_PLACE if places else FIG_SHARED
    height = share * (ground - top)
    bottom = ground - 1.2 * height - 2 * PAD_Y if len(rest) < len(things) else free[3]
    each = (bottom - top) / max(len(rest), 1)
    big = small = each
    if 0 < places < len(rest) and each < PLACE_SLOT:
        left = (bottom - top - places * PLACE_SLOT) / (len(rest) - places)
        if left >= PLACE_REST:
            big, small = PLACE_SLOT, left
    slots: list[Box] = [(0.0, 0.0, 0.0, 0.0)] * len(things)
    y = top
    for i in sorted(range(len(things)), key=lambda i: isinstance(things[i], BoardObject)):
        t = things[i]
        if isinstance(t, BoardFigure):
            slots[i] = (x0, ground - height, x1, ground)
        else:
            each = big if isinstance(t, BoardPlace) else small
            slots[i] = (x0, y + PAD_Y, x1, y + each - PAD_Y)
            y += each
    return slots


def _thinned(rings: Sequence[np.ndarray], tol: float) -> tuple[np.ndarray, ...]:
    kept = (trace.thin(r, tol) if tol else r for r in rings)
    return tuple(r for r in kept if len(r) >= 3)


def _cell(traced: Traced, rgb: tuple[int, int, int], count: int) -> list[Mark]:
    """One copy's marks, its rings thinned (trace.thin keeps their corners) at a rising tolerance, rings
    left under 3 points dropped, until `count` copies fit BOARD_POINTS_MAX."""
    tol = 0.0
    while True:
        shape = Traced(traced.w, traced.h, _thinned(traced.silhouette, tol), _thinned(traced.ink, tol),
                       traced.match)
        marks = ink.draw_object(shape, 1.0, rgb)
        if count * sum(len(p) for m in marks for p in m.paths) <= c.BOARD_POINTS_MAX:
            return marks
        tol = tol * COPIES_TOL_STEP if tol else 1.0
        if tol > traced.w / 20:
            raise ToonError(f"{count} copies of a drawing {traced.w:g} px wide do not fit the point budget")


@dataclass(frozen=True)
class _Set:
    """A scenery set: the plan beats standing in it (by index), its box and number of columns, its kit
    plan, and `lead`, the beat in its first column (the name's surface is in that column)."""

    name: SetName
    beats: tuple[int, ...]
    box: Box
    cols: int
    plan: kit.Plan
    lead: int


@dataclass
class _Run:
    keys: list[Key]
    cues: dict[int, float]
    shows: list[list[int]]


class _Layout:
    def __init__(self, script: Script, timings: Sequence[WordTiming], drawings: Mapping[str, Traced],
                 duration: float) -> None:
        if script.board is None:
            raise ToonError("a script with no board plan cannot be laid out")
        if [t.word for t in timings] != script.narration_words():
            raise ToonError("the timings are not the script's narration words")
        self.script, self.board, self.timings = script, script.board, timings
        missing = sorted({k for k in board_cast_ids(self.board) if k not in drawings})
        if missing:
            raise ToonError(f"no traced drawing for {missing}")
        self.drawings, self.duration = drawings, duration
        self.bt = validate.beats(script)
        if len(self.bt) != len(self.board.beats):
            raise ToonError(f"the plan has {len(self.board.beats)} beats, the script {len(self.bt)}")
        self.n = len(self.bt)
        starts = [0.0] + [timings[b.lo].start for b in self.bt[1:]]
        last = self.bt[-1].hi
        stop = timings[last].start if last < len(timings) else duration
        self.windows = list(zip(starts, [*starts[1:], stop], strict=True))
        self._grid()
        self.specs: list[_Spec] = []
        self.by_beat = [self._beat_specs(i) for i in range(self.n)]
        self.names: dict[int, tuple[list[Box], float]] = {}

    def _grid(self) -> None:
        """Station cells and sets: the first ceil(n / 2) beats in row 0, the rest right to left in row 1; an
        odd count leaves the cell under the last upper station to the first lower set."""
        n, top = self.n, math.ceil(self.n / 2)
        odd = n % 2 == 1
        self.cells = [(i, 0) if i < top else (n - 1 - i, 1) for i in range(n)]
        self.stations: list[Box] = [(x * W, y * H, (x + 1) * W, (y + 1) * H) for x, y in self.cells]
        scenes = [b.scenery for b in self.board.beats]
        self.sets: list[_Set] = []
        self.where: list[tuple[int, int]] = [(0, 0)] * n
        for row, idx in ((0, range(top)), (1, range(top, n))):
            groups: list[list[int]] = []
            for i in idx:
                corner = row == 1 and odd and len(groups) == 1
                room = c.BOARD_SET_STATIONS_MAX - (1 if corner else 0)
                if groups and scenes[groups[-1][0]] == scenes[i] and len(groups[-1]) < room:
                    groups[-1].append(i)
                else:
                    groups.append([i])
            for k, group in enumerate(groups):
                cols = [self.cells[i][0] for i in group]
                x0 = min(cols)
                count = max(cols) - x0 + 1 + (1 if row == 1 and odd and k == 0 else 0)
                box: Box = (x0 * W, row * H, (x0 + count) * W, (row + 1) * H)
                lead = next(i for i in group if self.cells[i][0] == x0)
                for i in group:
                    self.where[i] = (len(self.sets), self.cells[i][0] - x0)
                self.sets.append(_Set(scenes[group[0]], tuple(group), box, count, kit.plan(box, count), lead))

    # things

    def _word(self, beat: int, said: str, date: bool = False) -> int:
        try:
            return validate.spoken_at(self.script, self.bt[beat], said, date)
        except ValueError as e:
            raise ToonError(str(e)) from e

    def _beat_specs(self, i: int) -> list[_Spec]:
        s, col = self.where[i]
        st = self.sets[s]
        free = st.plan.free[col]
        things = self.board.beats[i].things
        if i == self.n - 1 and not any(isinstance(t, BoardFigure) for t in things):
            # The camera must get back to beat 0 within the loop line, which a short one leaves little time
            # for: things that end high let it rest at a zoom near 1, so its trip is about a fifth faster.
            free = (free[0], free[1], free[2], min(free[3], self.stations[i][1] + OPEN_BOTTOM))
        swims = any(isinstance(t, BoardFigure) and t.action == "swim" for t in things)
        ground = free[3] if st.name == "sky" or swims else st.plan.ground
        # A resting view stays inside the set, so the lower the things reach in it the more the camera must
        # zoom to see them (1.44 for a sole on the ground) and the less height it frames: `span`.
        standing = not swims and any(isinstance(t, BoardFigure) for t in things)
        bottom = ground + FIG_GROW * FIG_ALONE * (ground - free[1]) if standing else free[3] - PAD_Y
        span = FRAMED * SEEN_H * (self.stations[i][3] - bottom) / (DRIFT * (H - c.BOARD_CAPTION_TOP))
        top = max(bottom - span, free[1] + PAD_Y)
        return [self._spec(i, t, slot, ground) for t, slot in zip(things, _slots(things, free, ground, top),
                                                                   strict=True)]

    def _spec(self, beat: int, thing: BoardThing, slot: Box, ground: float) -> _Spec:
        sid = len(self.specs)
        key = "" if isinstance(thing, BoardFigure) else thing.model_dump_json()
        x, y = (slot[0] + slot[2]) / 2, (slot[1] + slot[3]) / 2
        w, h = slot[2] - slot[0], slot[3] - slot[1]
        if isinstance(thing, BoardDate):
            spec = self._date(sid, beat, key, thing, slot)
        elif isinstance(thing, BoardPlace):
            r = min(w, h) / 2 * GLOBE_FIT
            place = thing.place
            full = globe.globe(place, x, y, r, FULL, 1.0)
            spec = _Spec(sid, beat, "place", key, self._word(beat, thing.said or place), full.box,
                         lambda cue, length: lambda t: globe.globe(place, x, y, r, t - cue, length),
                         said=place, focus=full.focus)
        elif isinstance(thing, BoardCount):
            spec = self._count(sid, beat, key, thing, slot)
        elif isinstance(thing, BoardObject):
            spec = self._object(sid, beat, key, thing.subject, slot)
        else:
            spec = self._figure(sid, beat, thing, slot, ground)
        self.specs.append(spec)
        return spec

    def _date(self, sid: int, beat: int, key: str, thing: BoardDate, slot: Box) -> _Spec:
        try:
            labels = [y.label for y in validate.timeline_years(thing.start, thing.end)]
        except ValueError as e:
            raise ToonError(str(e)) from e
        x, y = (slot[0] + slot[2]) / 2, (slot[1] + slot[3]) / 2
        w = slot[2] - slot[0]
        for _ in range(8):
            box = props.calendar(labels, x, y, w, FULL, 1.0).box
            fit = min((slot[2] - slot[0]) / (box[2] - box[0]), (slot[3] - slot[1]) / (box[3] - box[1]))
            if fit >= 1:
                break
            w *= 0.98 * fit
        return _Spec(sid, beat, "date", key, self._word(beat, thing.start, True), box,
                     lambda cue, length: lambda t: props.calendar(labels, x, y, w, t - cue, length),
                     said=" ".join(labels))

    def _count(self, sid: int, beat: int, key: str, thing: BoardCount, slot: Box) -> _Spec:
        n = _count_value(thing.number)
        if n is None:
            raise ToonError(f"cannot read {thing.number!r} as a count")
        word = self._word(beat, thing.number)
        if thing.subject is not None and n <= c.SHOT_MANY_MAX:
            traced = self.drawings[thing.subject]
            cell = _cell(traced, self._rgb(thing.subject), n)
            cb: Box = (-traced.w / 2, -traced.h, traced.w / 2, 0.0)
            box = props.copies(cell, cb, n, slot, FULL, 1.0).box
            return _Spec(sid, beat, "count", key, word, box,
                         lambda cue, length: lambda t: props.copies(cell, cb, n, slot, t - cue, length),
                         count=n, cell=len(cell), said=str(n))
        text = f"{n:,}"
        x, y = (slot[0] + slot[2]) / 2, (slot[1] + slot[3]) / 2
        size = ink.fit_size(text, (slot[2] - slot[0]) * 0.9, min((slot[3] - slot[1]) * 0.5, 260.0))
        box = props.numeral(text, x, y, size, FULL, 1.0).box
        return _Spec(sid, beat, "count", key, word, box,
                     lambda cue, length: lambda t: props.numeral(text, x, y, size, t - cue, length),
                     count=n, said=text)

    def _rgb(self, subject: str) -> tuple[int, int, int]:
        return c.BOARD_PALETTE[self.board.tints[subject]]

    def _object(self, sid: int, beat: int, key: str, subject: str, slot: Box) -> _Spec:
        traced, rgb = self.drawings[subject], self._rgb(subject)
        scale = min(2.0, 0.94 * min((slot[2] - slot[0]) / traced.w, (slot[3] - slot[1]) / traced.h))
        x, y = (slot[0] + slot[2]) / 2, slot[3]
        box = _bounds(ink.place(ink.draw_object(traced, 1.0, rgb), x, y, scale))

        def make(cue: float, length: float) -> Callable[[float], Drawn]:
            def draw(t: float) -> Drawn:
                share = min(reveal(t - cue, length) / c.BOARD_REVEAL_S, 1.0) if t > cue else 0.0
                marks = ink.place(ink.draw_object(traced, share, rgb), x, y, scale)
                return Drawn(tuple(marks), box, done_at(length))
            return draw

        return _Spec(sid, beat, "object", key, None, box, make, said=subject)

    def _figure(self, sid: int, beat: int, thing: BoardFigure, slot: Box, ground: float) -> _Spec:
        height, x = slot[3] - slot[1], (slot[0] + slot[2]) / 2
        g = FIG_GROW * height
        actor = figure.Actor(thing.outfit, thing.action, x, ground, height, thing.face, 1, beat)
        swept = self._swept(actor, beat)
        if thing.action == "swim" and swept[3] + g > ground - PAD_Y:
            # a swimmer's feet kick below its ground: lift it so they stay in the free box
            actor = replace(actor, ground=ground - (swept[3] + g - ground + PAD_Y))
            swept = self._swept(actor, beat)
        return _Spec(
            sid, beat, "figure", "", None, (swept[0] - g, swept[1] - g, swept[2] + g, swept[3] + g),
            lambda cue, length: lambda t: figure.figure(actor, max(t - cue, 0.0), length),
            pose=lambda cue, length: lambda t: figure.joints(actor, max(t - cue, 0.0), length).joints,
            height=height)

    def _swept(self, actor: figure.Actor, beat: int) -> Box:
        """The union of the figure's boxes over its beat."""
        start, end = self.windows[beat]
        step = max(FIG_SWEEP_S, (end - start) / FIG_SWEEP_MAX)
        return _union([figure.figure(actor, k * step, end - start).box
                       for k in range(int((end - start) / step) + 1)])

    # camera and cues

    def _revisit(self, i: int, drawn: Mapping[str, int]) -> list[int] | None:
        """The drawn specs beat `i` names again when all are in one earlier station, else None."""
        things = self.board.beats[i].things
        if any(isinstance(t, BoardFigure) for t in things):
            return None
        ids = [drawn.get(t.model_dump_json(), -1) for t in things]
        if -1 in ids or len({self.specs[k].beat for k in ids}) != 1:
            return None
        return ids

    def _name(self, s: int) -> tuple[list[Box], float]:
        """The boxes of the channel name on set `s` and the least zoom that makes its letters readable."""
        if s not in self.names:
            st = self.sets[s]
            lets = scenery(st.name, st.box, st.cols, FULL, 1.0, s, True).letterings
            self.names[s] = ([lt.box for lt in lets], c.BOARD_NAME_MIN_PX / min(lt.size for lt in lets))
        return self.names[s]

    @staticmethod
    def _travel(prev: tuple[_Frame, float], fr: _Frame, by: float) -> _Trip:
        """From the leaving of the beat before: the camera leaves at its earliest time or, when the glide
        is short, so that it arrives at `by`."""
        p, q = _between(prev[0].rect, fr.rect)
        left, arrive = View(p[0], p[1], prev[0].zoom * DRIFT), View(q[0], q[1], fr.zoom)
        corner = _corner(left, arrive)
        if corner is None:
            glide = _glide_s(left, arrive)
            depart = max(prev[1], by - glide)
            return _Trip(Key(depart, left), Key(depart + glide, arrive))
        first, second = _glide_s(left, corner), _glide_s(corner, arrive)
        depart = max(prev[1], by - first - second)
        return _Trip(Key(depart, left), Key(depart + first + second, arrive), Key(depart + first, corner))

    def _due(self, own: Sequence[_Spec], start: float) -> float:
        """When the camera must have arrived at a beat: the start of its earliest spoken word when its
        first thing is spoken (it stays on the station before until then, so no set waits empty for a
        late word), else the beat's start."""
        if own[0].word is None:
            return start
        return min(self.timings[s.word].start for s in own if s.word is not None)

    def _arrive(self, boxes: Sequence[Box], zmin: float, named: bool, paper: Box,
                prev: tuple[_Frame, float] | None, by: float) -> tuple[_Frame, _Trip | None] | None:
        """The frame the camera holds for a beat inside the set `paper` and its trip there (None for the
        first beat); None when a name's surface cannot be framed."""
        fr = _frame(boxes, zmin, paper)
        if fr is None:
            if named:
                return None
            fr = _centred(boxes, zmin, paper)
        return fr, self._travel(prev, fr, by) if prev else None

    def _late(self, own: Sequence[_Spec], arrived: float) -> bool:
        """True when a spoken thing's word comes before the camera has arrived."""
        return any(s.word is not None and self.timings[s.word].start < arrived - 1 / c.FPS for s in own)

    def _covers(self, s: int) -> bool:
        """True when a thing of set `s` may be drawn over the lettering of the channel name on it."""
        names = self._name(s)[0]
        return any(_meets(spec.target, box) for b in self.sets[s].beats for spec in self.by_beat[b]
                   for box in names)

    def _run(self, names: Sequence[int]) -> _Run | None:
        """The cues and camera keys with the channel name on the sets `names`; None when a name's hold
        does not fit."""
        lead = {self.sets[s].lead: s for s in names}
        keys: list[Key] = []
        cues: dict[int, float] = {}
        shows: list[list[int]] = []
        drawn: dict[str, int] = {}
        prev: tuple[_Frame, float] | None = None
        for i, (start, end) in enumerate(self.windows):
            judged = start + c.CRITIC_FRAME_AT * (end - start)
            rev = None if i in lead else self._revisit(i, drawn)
            fr = _frame([self.specs[k].target for k in rev], 1.0, self._paper(self.specs[rev[0]].beat)
                        ) if rev and prev else None
            if fr and prev:
                back = self._travel(prev, fr, start)
                if back.arrive.t + MIN_GLIDE / c.FPS < judged:
                    keys += back.keys
                    shows.append(rev or [])
                    prev = (fr, judged)
                    continue
            own = self.by_beat[i]
            boxes, zmin = [s.target for s in own], 1.0
            if i in lead:
                boxes, zmin = boxes + self._name(lead[i])[0], self._name(lead[i])[1]
            framed = self._arrive(boxes, zmin, i in lead, self._paper(i), prev, self._due(own, start))
            if framed is None:
                return None
            fr, trip = framed
            if trip is None:
                r = fr.rect
                a = 0.0
                keys.append(Key(a, View((r[0] + r[1]) / 2, (r[2] + r[3]) / 2, fr.zoom)))
            else:
                a = trip.arrive.t
                keys += trip.keys
            leave, held = self._cue(own, start, end, a, cues, keys)
            leave = max(leave, min(held, self._latest(i, fr, keys[0].view)))
            if i in lead and (leave - a < c.BOARD_NAME_HOLD_S + NAME_SLACK_S or self._late(own, a)
                              or self._covers(lead[i])):
                return None
            shows.append([s.id for s in own])
            drawn.update({s.key: s.id for s in own if s.key and s.key not in drawn})
            prev = (fr, leave)
        assert prev is not None
        self._return(prev, keys)
        return _Run(keys, cues, shows)

    def _paper(self, beat: int) -> Box:
        """The box of the set that holds a beat's station: a resting view stays inside it."""
        return self.sets[self.where[beat][0]].box

    def _latest(self, i: int, fr: _Frame, first: View) -> float:
        """The latest time the camera may stay in beat `i`: for the last beat, the time that still lets it
        get back to beat 0 before the loop beat's critic frame (see `_return`)."""
        if i < self.n - 1:
            return math.inf
        left, home = self._back(fr, first)
        loop = self.windows[-1][1]
        return loop + c.CRITIC_FRAME_AT * (self.duration - loop) - _glide_s(left, home)

    @staticmethod
    def _back(fr: _Frame, first: View) -> tuple[View, View]:
        """The views the camera leaves a beat's frame by and reaches beat 0's first view by, both drifted."""
        p, _ = _between(fr.rect, (first.x, first.x, first.y, first.y))
        return View(p[0], p[1], fr.zoom * DRIFT), View(first.x, first.y, first.zoom * DRIFT)

    def _return(self, prev: tuple[_Frame, float], keys: list[Key]) -> None:
        """The loop: glide back to beat 0's first view, reaching it (zoomed in by the drift) before the loop
        beat's critic frame, so that beat rests inside beat 0's set, then ease out to exactly the first view
        at the video's end."""
        first = keys[0].view
        left, home = self._back(prev[0], first)
        if prev[1] < self.duration - 1e-3:
            keys.append(Key(prev[1], left))
            back = prev[1] + _glide_s(left, home)
            if back + MIN_GLIDE / c.FPS < self.duration:
                keys.append(Key(back, home))
        keys.append(Key(self.duration, first))

    @staticmethod
    def _framed(box: Box, cue: float, arrived: float, keys: Sequence[Key]) -> bool:
        """True when `box` is in seen(view) in every frame from the first one after `cue` to `arrived`."""
        frame = math.floor(cue * c.FPS) + 1
        while frame / c.FPS <= arrived:
            b = seen(view_at(keys, frame / c.FPS))
            if not (b[0] <= box[0] and box[2] <= b[2] and b[1] <= box[1] and box[3] <= b[3]):
                return False
            frame += 1
        return True

    def _cue(self, own: Sequence[_Spec], start: float, end: float, arrived: float,
             cues: dict[int, float], keys: Sequence[Key]) -> tuple[float, float]:
        """Cue beat's things (spoken on their word, the rest in order from the camera's arrival) and give the
        time the camera may leave: when every reveal is over in a frame and the critic's frame is shown. A
        spoken thing whose word comes while the camera is still on its way, and whose box is off screen
        then (the glide is longer than the gap and no frame holds the old beat and the new thing), is cued
        on the arrival instead, so nothing is drawn off screen. Also gives the time the camera should stay
        until, so a place's map zoom is over (0 when the beat has no place)."""
        first = max(start, arrived)
        slow = [s for s in own if s.word is None]
        for s in own:
            cue = self.timings[s.word].start if s.word is not None else first + (
                slow.index(s) * UNSPOKEN_SPREAD * (end - first))
            if s.word is not None and not self._framed(s.target, cue, arrived, keys):
                cue = arrived
            cues[s.id] = min(cue, end - 1 / c.FPS)
        zoomed = self._after_places(own, end, cues)
        ends = [cues[s.id] + done_at(end - cues[s.id]) for s in own]
        frames = [_done_frame(cues[s.id], end - cues[s.id]) for s in own]
        judged = max([start + c.CRITIC_FRAME_AT * (end - start), *ends])
        return max(judged, *frames, arrived + MIN_GLIDE / c.FPS), max(zoomed, default=0.0)

    @staticmethod
    def _after_places(own: Sequence[_Spec], end: float, cues: dict[int, float]) -> list[float]:
        """A place's globe zooms in on the place inside its reveal, so BOARD_PLACE_ZOOM_S after the reveal
        is a hold: nothing else is drawn until it is over (an unspoken thing cued later in the beat moves
        later; a spoken one stays on its word). Returns when each hold is over: the camera does not leave
        before."""
        zoomed = []
        for p in (s for s in own if s.kind == "place"):
            ready = cues[p.id] + done_at(end - cues[p.id]) + c.BOARD_PLACE_ZOOM_S
            zoomed.append(ready)
            for s in own:
                if s.word is None and cues[s.id] > cues[p.id]:
                    cues[s.id] = min(max(cues[s.id], ready), end - 1 / c.FPS)
        return zoomed

    def _pick_names(self) -> list[int]:
        chosen: list[int] = []
        for s, st in enumerate(self.sets):
            if st.name in PRINTABLE and len(chosen) < c.BOARD_NAME_MAX_SURFACES and self._run([*chosen, s]):
                chosen.append(s)
        return chosen

    # the scene

    def scene(self) -> Scene:
        names = self._pick_names()
        run = self._run(names)
        if run is None:
            raise ToonError("the camera cannot follow the plan")
        things: list[Thing] = []
        for s, st in enumerate(self.sets):
            length = self.windows[st.beats[0]][1]
            draw = self._set_draw(st, s, length, s in names)
            things.append(Thing(st.beats[0], "scenery", 0.0, length, draw, st.box))
        index: dict[int, int] = {}
        for spec in sorted((s for own in self.by_beat for s in own if s.id in run.cues),
                           key=lambda s: run.cues[s.id]):
            cue = run.cues[spec.id]
            length = self.windows[spec.beat][1] - cue
            index[spec.id] = len(things)
            things.append(Thing(spec.beat, spec.kind, cue, length, spec.make(cue, length),
                                self.stations[spec.beat], spec.count, spec.cell, spec.said,
                                spec.pose(cue, length) if spec.pose else None, spec.height))
        shows = tuple(tuple(sorted(index[k] for k in ids)) for ids in run.shows)
        beats = (*self.windows, (self.windows[-1][1], self.duration))
        return Scene(tuple(things), tuple(run.keys), beats, tuple(self.stations), self.duration, shows)

    @staticmethod
    def _set_draw(st: _Set, seed: int, length: float, named: bool) -> Callable[[float], Drawn]:
        def draw(t: float) -> Drawn:
            sc = scenery(st.name, st.box, st.cols, t, length, seed, named)
            return Drawn(tuple(m for depth in sc.depths for m in depth), sc.box, sc.done, sc.letterings)
        return draw

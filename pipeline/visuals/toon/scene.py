"""Toon scene: one script scene assembled into its members, cameras and ASS events.

The spike's render.py at e2c22e7 (word_ranges, cue_times, Scene, cameras, shown_subjects, statement,
theory_tag, counter_label, text_of, text_rects, build), with every number from constants.py ("Scene",
and the layout and effects blocks). Layout, effects, globe and sprites do the work; the scene owns what
needs all of them: the region and home camera, the keep-out and leave-out rules, the cut boxes, the
counter, headline and THEORY tag, ripples and spreads, the globe window and mask, the ice collar, the
calendar placement and the grid. Deltas from the spike:
- no slide trail, no trail layer and no trail in `fits` (owner 2026-12-11);
- palette A only, no glow: the counter keeps overlays' OVERLAY_HALO_BLUR halo, so the number's box is
  2 px shorter and TOON_GRID_COUNTER_CLEAR_Y is 680, not the spike's 682 (a grid counter scene's top
  line and cells sit 2 px higher);
- `cuts_at` goes through `effects.line_cuts`, so lines stop at the full-width headline band (owner T3);
- no glyph fallback and no dropped members: every cast id has a keyed sprite (`sprites.load` raises
  first), so `build` takes the sprites and drops nothing;
- the counter's label and number cuts, the THEORY cut and the calendar keep-outs are unchanged;
- after `layout.fit` the scene's subjects fill TOON_FILL_MIN of the region (`fit` raises); a grid
  scene is never fitted, so it is not held to TOON_FILL_MIN;
- a tap segment's knock times (`layout.tap_knocks`) go into `Member.taps`, the count from a "counter"
  scene's whole-number value (digits of counter_value, commas dropped), else None.

Weather (wind, snow, dust) is drawn through types.HOME, so it stays on screen at any zoom; every other
particle and the rings go through the shot camera. A failed rule raises ToonError naming the scene
("scene <n>") and what failed; nothing is skipped silently.
"""

import math
import random
import re
from dataclasses import dataclass

import numpy as np

from pipeline import constants as c
from pipeline.render.captions_ass import escape_ass_text
from pipeline.schema import Script, ToonScene, WordTiming
from pipeline.visuals import diagram, overlays
from pipeline.visuals.ass_kit import CARD_STYLE, ass_colour, dialogue, header
from pipeline.visuals.toon import effects as E
from pipeline.visuals.toon import globe
from pipeline.visuals.toon import layout as L
from pipeline.visuals.toon.effects import Calendar, Ice, Ring
from pipeline.visuals.toon.globe import Place
from pipeline.visuals.toon.layout import Inst, Member, Shot, State
from pipeline.visuals.toon.sprites import Sprite
from pipeline.visuals.toon.types import HOME, Cam, Rect, ToonError, blend

_WEATHER = ("wind", "snow", "dust")
_ACCENT_PARTICLES = ("splash", "bubbles")
_PULL_BACK_STEPS = 10
_CRACK_DONE = 0.99
_SHOWN_SCALE = 0.01


@dataclass(frozen=True)
class CueTimes:
    """A scene's cue times in seconds: one per beat, in beat order; the counter's (its cue word, else
    None: the scene shows it TOON_COUNTER_DELAY_S in); the globe's locate cue (None without a locate);
    and each spoken date as (year, month or "", time)."""

    beats: list[float]
    counter: float | None
    locate: float | None
    dates: list[tuple[str, str, float]]


def word_ranges(script: Script) -> list[tuple[int, int]]:
    """[start, end) indexes into `script.narration_words()` per scene: the hook's words count in scene
    1 and the loop line's in the last scene."""
    counts = [len(s.narration.split()) for s in script.scenes]
    counts[0] += len(script.hook.split())
    counts[-1] += len(script.loop_line.split())
    out, lo = [], 0
    for n in counts:
        out.append((lo, lo + n))
        lo += n
    return out


def norm(word: str) -> str:
    """A word as cues are matched: lower case with only a to z and 0 to 9 kept ("3,219" is "3219")."""
    return re.sub(r"[^a-z0-9]", "", word.lower())


def _resolve(words: list[str], lo: int, hi: int, cue: str, where: str) -> int:
    key = norm(cue)
    for i in range(lo, hi):
        if words[i] == key:
            return i
    raise ToonError(f"{where}: cue {cue!r} is not spoken after the previous beat's cue")


def _is_year(word: str) -> bool:
    low, high = c.TOON_YEAR_RANGE
    match = re.fullmatch(r"(\d{4})\W*", word)
    return match is not None and low <= int(match[1]) <= high


def cue_times(spec: ToonScene, words: list[str], span: tuple[int, int], timings: list[WordTiming],
              where: str) -> CueTimes:
    """Cue times from the normed `words` inside `span`: a beat's cue is its first occurrence after the
    previous beat's word, the counter and locate cues the first in the span. A date is a spoken word
    (as timed, before norm) of four digits in TOON_YEAR_RANGE plus trailing punctuation at most, so
    "3,219" is not one, with the first TOON_MONTHS month among the three words before it, if any.
    Raises ToonError (`where`, the cue) for a cue not spoken in order."""
    lo, hi = span
    beats, after = [], lo
    for beat in spec.beats:
        i = _resolve(words, after, hi, beat.cue, where)
        beats.append(timings[i].start)
        after = i + 1

    def first(cue: str) -> float:
        return timings[_resolve(words, lo, hi, cue, where)].start

    dates = [
        (norm(timings[i].word),
         next((w for w in words[max(lo, i - 3):i] if w in c.TOON_MONTHS), ""),
         timings[i].start)
        for i in range(lo, hi)
        if _is_year(timings[i].word)
    ]
    return CueTimes(
        beats,
        first(spec.counter_cue) if spec.counter_cue else None,
        first(spec.locate.cue) if spec.locate else None,
        dates,
    )


def text_of(event: str) -> str:
    """The text an ASS Dialogue event shows, override blocks removed."""
    return re.sub(r"\{[^}]*\}", "", event.split(",", 9)[9])


def _tag_value(pattern: str, text: str, default: float) -> float:
    match = re.search(pattern, text)
    return float(match[1]) if match else default


def text_rects(event: str) -> list[Rect]:
    """Boxes of a positioned text event, one per \\pos or one at each end of a \\move: measured width
    (pipeline.visuals.diagram's width table, plus \\fsp letter spacing per letter), TOON_CAP_LINE x \\fs
    high, padded by its \\bord. Size defaults to CAPTION_FONT_SIZE, border and spacing to 0."""
    text = event.split(",", 9)[9]
    size = _tag_value(r"\\fs(\d+)", text, c.CAPTION_FONT_SIZE)
    bord = _tag_value(r"\\bord([\d.]+)", text, 0.0)
    space = _tag_value(r"\\fsp([\d.]+)", text, 0.0)
    shown = text_of(event)
    w = (diagram._px(shown, size) + space * len(shown)) / 2 + bord
    h = size * c.TOON_CAP_LINE / 2 + bord
    ends: list[tuple[str, str]] = []
    if pos := re.search(r"\\pos\(([\d.]+),([\d.]+)", text):
        ends = [(pos[1], pos[2])]
    elif move := re.search(r"\\move\(([\d.]+),([\d.]+),([\d.]+),([\d.]+)", text):
        ends = [(move[1], move[2]), (move[3], move[4])]
    return [(float(x) - w, float(y) - h, float(x) + w, float(y) + h) for x, y in ends]


def statement(text: str, a: float, b: float) -> list[str]:
    """The headline: diagram's statement events for `text` in capitals at up to TOON_HEADLINE_SIZE (down
    to DIAGRAM_STATEMENT_MIN_PX, at most DIAGRAM_STATEMENT_LINES lines), recoloured to TOON_RGB's line
    and accent, outlined TOON_HEAD_BORD px in its background colour. Raises ToonError when the text would
    be cut or any box ends under TOON_HEADLINE_BOTTOM. An empty text has no events."""
    evs = diagram._statement(
        text.upper(), a, b, (c.TOON_HEADLINE_SIZE, c.DIAGRAM_STATEMENT_MIN_PX),
        c.DIAGRAM_STATEMENT_LINES, diagram._STATEMENT_Y,
    )
    joined = "\n".join(evs)
    d3 = (ass_colour(c.DIAGRAM_TEXT_RGB), ass_colour(c.DIAGRAM_ACCENT_RGB))
    if evs and not (all(rgb in joined for rgb in d3) and joined.count("\\bord0\\shad0") == len(evs)):
        raise ToonError(f"headline colours or border changed upstream: {text}")
    if "..." in joined:
        raise ToonError(f"headline cut: {text}")
    edge = f"\\3c{ass_colour(c.TOON_RGB['bg'])}\\bord{c.TOON_HEAD_BORD}\\shad0"
    evs = [
        e.replace(ass_colour(c.DIAGRAM_TEXT_RGB), ass_colour(c.TOON_RGB["line"]))
        .replace(ass_colour(c.DIAGRAM_ACCENT_RGB), ass_colour(c.TOON_RGB["accent"]))
        .replace("\\bord0\\shad0", edge)
        for e in evs
    ]
    if any(r[3] > c.TOON_HEADLINE_BOTTOM for e in evs for r in text_rects(e)):
        raise ToonError(f"headline too low: {text}")
    return evs


def theory_tag(a: float, b: float) -> str:
    """"THEORY" in the ghost colour at TOON_THEORY_POS, TOON_THEORY_SIZE px, \\fsp TOON_THEORY_SPACING,
    no border, on ASS_LAYER_CARD in CARD_STYLE."""
    x, y = c.TOON_THEORY_POS
    ghost = ass_colour(c.TOON_RGB["ghost"])
    block = (f"{{\\an5\\pos({x},{y})\\fs{c.TOON_THEORY_SIZE}\\fsp{c.TOON_THEORY_SPACING}"
             f"\\1c{ghost}\\3c{ghost}\\bord0\\shad0}}")
    return dialogue(a, b, c.ASS_LAYER_CARD, block + "THEORY", CARD_STYLE)


def counter_label(spec: ToonScene, headline: list[str]) -> str:
    """The counter's label in capitals, or "" with no counter or when the headline (punctuation dropped)
    already shows the label as whole words (owner, round 8)."""
    label = spec.counter_label.upper() if spec.counter_kind != "none" else ""
    heads = re.sub(r"[^\w ]", "", " ".join(text_of(e) for e in headline))
    return "" if f" {label} " in f" {heads} " else label


def _pad(r: Rect, px: float) -> Rect:
    return r[0] - px, r[1] - px, r[2] + px, r[3] + px


def _overlaps(p: Rect, q: Rect) -> bool:
    return p[0] < q[2] and q[0] < p[2] and p[1] < q[3] and q[1] < p[3]


def _centre_box(r: Rect) -> Rect:
    w, h = (r[2] - r[0]) / 4, (r[3] - r[1]) / 4
    return r[0] + w, r[1] + h, r[2] - w, r[3] - h


def _in_safe_x(r: Rect) -> bool:
    """Inside TOON_X_RANGE (1 px of rounding), or wholly above or below the frame."""
    low, high = c.TOON_X_RANGE
    return (low - 1 <= r[0] and r[2] <= high + 1) or r[3] <= 0 or r[1] >= c.HEIGHT


_CAPTION_ZONE: Rect = (c.SAFE_LEFT_PX, c.TOON_CAPTION_TOP, c.SAFE_RIGHT_PX, c.SAFE_BOTTOM_PX)


def _camera_runs(
    frames: dict[int, tuple[Cam, list[Rect]]]
) -> list[tuple[int, int, tuple[Cam, list[Rect]]]]:
    """Consecutive frames with the same camera and cut boxes, as (first, last, (camera, cuts))."""
    runs: list[tuple[int, int, tuple[Cam, list[Rect]]]] = []
    for k in sorted(frames):
        if runs and runs[-1][1] == k - 1 and runs[-1][2] == frames[k]:
            runs[-1] = (runs[-1][0], k, runs[-1][2])
        else:
            runs.append((k, k, frames[k]))
    return runs


def _tap_count(spec: ToonScene) -> int | None:
    digits = spec.counter_value.replace(",", "")
    if spec.counter_kind != "counter" or not re.fullmatch(r"\d+", digits) or int(digits) < 1:
        return None
    return int(digits)


class Scene:
    """One script scene over [a, b). Built in the constructor, in the spike's order (the golden plans
    replay its seeds): members from `spec.members` (kind from `kinds`, sprite from `sprites`) with their
    beats as segments; the headline, counter label and events; the top line (TOON_COUNTER_CLEAR_Y,
    TOON_GRID_COUNTER_CLEAR_Y in a grid, else the headline's lowest box + TOON_HEAD_GAP) and the region
    (top line, + TOON_FIT_PAD in a counter scene, to TOON_FIT_BOTTOM); the THEORY box and the right edge
    (THEORY's left - TOON_HEAD_GAP when a beat is a theory); the grid or `layout.fit`; slider speeds;
    the ice; hidden and gone times (a theory member is gone at the next fact beat that does not show
    it); the globe span and window; dates (before the counter shows); shots; cameras; calendars, with a
    re-frame when one finds no room (spike `_make_room`); ground and particle shapes. `seed` seeds one
    random.Random used in that order; the ground's own Random is seeded with its TOON_GROUNDS index.

    Public state the checks and the sprite layer read: `a`, `b`, `spec`, `members`, `water`, `grid`,
    `cells` ((x, y, side) per grid cell), `counter`, `counter_t`, `head_rects`, `top_line`, `region`,
    `right`, `tag_rect`, `home`, `shots`, `cams` (a Cam per frame index of [a, b), frame_spans'
    rounding), `locate` ((Place, (g0, g1)) or None), `locate_t` (the locate cue's time or None),
    `globe_view` ((cx, cy, r0) or None), `dates` (the spoken dates shown as calendars: CueTimes.dates
    before the counter shows), `calendars` (one per date, None when no room was found even after the
    re-frame; p3g-wire reports those, as the spike's info did), `keep_out` ((start, end, rect) list),
    `ice`, `beat_times`, `headline`, `label` (counter_label's result) and `counter_events`."""

    a: float
    b: float
    spec: ToonScene
    members: list[Member]
    water: bool
    grid: int
    cells: list[tuple[float, float, float]]
    counter: bool
    counter_t: float
    head_rects: list[Rect]
    top_line: float
    region: tuple[float, float]
    right: float
    tag_rect: Rect | None
    home: Cam
    shots: list[Shot]
    cams: dict[int, Cam]
    locate: tuple[Place, tuple[float, float]] | None
    locate_t: float | None
    globe_view: tuple[float, float, float] | None
    dates: list[tuple[str, str, float]]
    calendars: list[Calendar | None]
    keep_out: list[tuple[float, float, Rect]]
    ice: Ice | None
    beat_times: list[float]
    headline: list[str]
    label: str
    counter_events: list[str]

    def __init__(self, spec: ToonScene, text: str, a: float, b: float, times: CueTimes,
                 sprites: dict[str, Sprite], kinds: dict[str, str], seed: int) -> None:
        self.spec, self.a, self.b = spec, a, b
        self.water = spec.ground == "water"
        self.beat_times = times.beats
        rng = random.Random(seed)
        self._set_members(sprites, kinds)
        self._set_text(text, times)
        self._set_subjects(rng)
        self._set_visibility()
        self._set_globe(times)
        self.dates = [d for d in times.dates if not self.counter or d[2] < self.counter_t]
        beats: list[tuple[float, str, str]] = [
            (t, bt.camera, bt.subject) for t, bt in zip(times.beats, spec.beats, strict=True)
        ]
        span = self.locate[1] if self.locate else None
        self.shots = L.shots_for(self.members, beats, a, b, span)
        self.keep_out = []
        self.cams = cameras(self.shots, self)
        self.calendars = [self._place_calendar(*d) for d in self.dates]
        if None in self.calendars:
            self._make_room()
        ground_rng = random.Random(c.TOON_GROUNDS.index(spec.ground))
        self._ground = E.ground_shapes(spec.ground, ground_rng)
        self._particles = E.particle_shapes(spec.particles, rng, self.water)

    def _set_members(self, sprites: dict[str, Sprite], kinds: dict[str, str]) -> None:
        self.members = [
            Member(m.id, m.place, m.count, m.accent, kinds[m.id], sprites[m.id]) for m in self.spec.members
        ]
        by_id = {m.id: m for m in self.members}
        ends = [*self.beat_times[1:], self.b]
        for t, t1, beat in zip(self.beat_times, ends, self.spec.beats, strict=True):
            member = by_id[beat.subject]
            member.segs.append((t, beat.motion, beat.frame))
            if beat.motion == "tap":
                member.taps += L.tap_knocks(t, t1, _tap_count(self.spec))

    def _set_text(self, text: str, times: CueTimes) -> None:
        spec = self.spec
        self.grid = spec.grid_rows or 0
        self.cells = []
        self.counter = spec.counter_kind != "none"
        self.counter_t = self.a + c.TOON_COUNTER_DELAY_S if times.counter is None else times.counter
        self.headline = statement(text, self.a, self.b)
        self.label = counter_label(spec, self.headline)
        self.counter_events = self._counter_events()
        self.head_rects = [r for e in self.headline for r in text_rects(e)]
        is_label = [bool(self.label) and text_of(e) == self.label for e in self.counter_events]
        self._counter_boxes = [
            r for e, lab in zip(self.counter_events, is_label, strict=True) if lab for r in text_rects(e)
        ]
        numbers = [r for e in self.counter_events if "\\move(" in e for r in text_rects(e)]
        if numbers:
            self._counter_boxes.append(L.union(numbers))
        if self.grid and self.counter:
            self.top_line = c.TOON_GRID_COUNTER_CLEAR_Y
        elif self.counter:
            self.top_line = c.TOON_COUNTER_CLEAR_Y
        else:
            self.top_line = max((r[3] for r in self.head_rects), default=0.0) + c.TOON_HEAD_GAP
        pad = c.TOON_FIT_PAD if self.counter else 0
        self.region = (self.top_line + pad, c.TOON_FIT_BOTTOM)
        theory = any(bt.frame == "theory" for bt in spec.beats)
        self.tag_rect = text_rects(theory_tag(self.a, self.b))[0] if theory else None
        self.right = self.tag_rect[0] - c.TOON_HEAD_GAP if self.tag_rect else c.TOON_X_RANGE[1]

    def _counter_events(self) -> list[str]:
        spec = self.spec
        if not self.counter:
            return []
        num_pos: tuple[float, float] = c.TOON_COUNTER_POS
        label_pos: tuple[float, float] = c.TOON_COUNTER_LABEL_POS
        size = 0
        if self.grid and self.label:
            num_pos, label_pos, size = self._counter_row()
        elif self.label:
            size = diagram._fit([self.label], c.TOON_COUNTER_LABEL_SIZE, c.TOON_COUNTER_LABEL_W)
        rgb = c.TOON_RGB
        evs = overlays.count_up_events(
            spec.counter_kind, spec.counter_value, self.counter_t, self.b, pos=num_pos,
            font_size=c.TOON_COUNTER_SIZE, palette=overlays.Palette(rgb["accent"], rgb["line"], rgb["bg"]),
        )
        if not self.label:
            return evs
        if size < c.DIAGRAM_LABEL_MIN_PX:
            raise ToonError(f"counter label too small: {self.label} at {size}px")
        x, y = label_pos
        block = (f"{{\\an5\\q2\\pos({x:g},{y:g})\\fs{size}\\1c{ass_colour(rgb['line'])}"
                 f"\\3c{ass_colour(rgb['bg'])}\\bord{c.TOON_LABEL_BORD}\\shad0}}")
        body = block + escape_ass_text(self.label)
        return [*evs, dialogue(self.counter_t, self.b, c.ASS_LAYER_CARD, body, CARD_STYLE)]

    def _counter_row(self) -> tuple[tuple[float, float], tuple[float, float], int]:
        """A grid scene's number and label side by side, TOON_ROW_GAP apart, the pair centred in the
        safe zone: (number position, label position, label size)."""
        left, right = c.SAFE_LEFT_PX, c.SAFE_RIGHT_PX
        num_w = diagram._px(self.spec.counter_value, c.TOON_COUNTER_SIZE) + 2 * c.OVERLAY_HALO_BLUR
        room = right - left - num_w - c.TOON_ROW_GAP - 2 * c.TOON_LABEL_BORD
        size = diagram._fit([self.label], c.TOON_COUNTER_LABEL_SIZE, room)
        label_w = diagram._px(self.label, size) + 2 * c.TOON_LABEL_BORD
        x0 = (left + right - num_w - c.TOON_ROW_GAP - label_w) / 2
        y = c.TOON_COUNTER_POS[1]
        return (x0 + num_w / 2, y), (x0 + num_w + c.TOON_ROW_GAP + label_w / 2, y), size

    def _set_subjects(self, rng: random.Random) -> None:
        self.home = HOME
        if self.grid:
            self._grid_layout(rng)
        else:
            self.home = L.fit(self.members, self.water, rng, self.region, self.right)
            self._limit_drops()
        for m in self.members:
            L.set_speed(m, self.b)
        self.ice = None
        if self.spec.ground == "ice":
            shoves = [t for t, bt in zip(self.beat_times, self.spec.beats, strict=True)
                      if bt.motion == "shove"]
            self.ice = Ice(self.members, min(shoves, default=None), rng,
                           lambda m, t: m.speed * L.slide_time(m, t))

    def _grid_layout(self, rng: random.Random) -> None:
        rows, cols, fill = self.grid, self.spec.grid_cols or 0, self.spec.grid_fill or 0
        m = self.members[0]
        top, bottom = self.top_line, c.TOON_SUBJECT_BOTTOM
        low, high = c.TOON_X_RANGE
        pitch = min((high - low) / cols, (bottom - top - c.TOON_GRID_ROOM_PX) / rows)
        side = pitch * c.TOON_GRID_CELL
        gx = c.TOON_FOCUS[0] - (pitch * (cols - 1) + side) / 2
        gy = (top + bottom - pitch * (rows - 1) - side) / 2
        icon = side * c.TOON_GRID_ICON
        height = min(icon, icon / (m.sprite.w / m.sprite.h))
        self.cells = [(gx + (k % cols) * pitch, gy + (k // cols) * pitch, side) for k in range(rows * cols)]
        m.insts = [Inst(x + side / 2, y + (side + height) / 2, height, 0.0) for x, y, _ in self.cells]
        order = rng.sample(range(rows * cols), fill)
        span = max(c.TOON_GRID_FILL_MIN_S, (self.b - self.counter_t) * c.TOON_GRID_FILL_SHARE)
        m.fill_at = [math.inf] * (rows * cols)
        for i, k in enumerate(order):
            m.fill_at[k] = self.counter_t + span * i / fill
        m.accent = False

    def _limit_drops(self) -> None:
        """A crack piece drops at most until, tilted all the way at the home camera, its box reaches
        TOON_FIT_BOTTOM, so the shard never falls onto the captions."""
        for m in self.members:
            if any(seg[1] == "crack" for seg in m.segs):
                piece = (c.TOON_CRACK_TILT, 0.0)
                low = max(
                    L.piece_rect(m, i, State(i.x, i.y, 1.0, 0.0, "plain", 0, piece), self.home)[3]
                    for i in m.insts
                )
                m.drop_max = max(0.0, (c.TOON_FIT_BOTTOM - low) / self.home.z)

    def _set_visibility(self) -> None:
        facts = [t for t, bt in zip(self.beat_times, self.spec.beats, strict=True) if bt.frame == "fact"]
        for m in self.members:
            if m.segs and (m.segs[0][1] == "appear" or m.segs[0][2] == "theory"):
                m.hidden_until = m.segs[0][0]
            theory_at = [s[0] for s in m.segs if s[2] == "theory"]
            if theory_at:
                later = [t for t in facts if t > theory_at[-1]]
                if later and not any(s[0] >= later[0] and s[2] == "fact" for s in m.segs):
                    m.gone_at = later[0]

    def _set_globe(self, times: CueTimes) -> None:
        self.locate, self.globe_view, self.locate_t = None, None, times.locate
        if self.spec.locate is None or times.locate is None:
            return
        place = globe.find(self.spec.locate.place)
        g0 = max(self.a, times.locate - globe.highlight_at(place))
        g1 = min(self.b, g0 + c.GLOBE_S)
        self.locate = (place, (g0, g1))
        above = list(self.head_rects)
        if self.counter and self.counter_t < g1:
            above += [_pad(r, c.TOON_LINE_CLEAR) for r in self._counter_boxes]
        top = max((r[3] for r in above), default=0.0) + c.TOON_LINE_CLEAR
        low = c.TOON_CAPTION_TOP - c.TOON_LINE_CLEAR
        r0 = min(c.GLOBE_R0, (low - top) / 2 - c.TOON_LINE_PX)
        self.globe_view = (c.TOON_FOCUS[0], (top + low) / 2, r0)

    def globe_on(self, t: float) -> bool:
        """Whether the globe shows at `t`: inside the locate span [g0, g1). The span opens
        `globe.highlight_at` before the locate cue (not before `a`) and lasts GLOBE_S (not past `b`)."""
        return self.locate is not None and self.locate[1][0] <= t < self.locate[1][1]

    def ghost_on(self, t: float) -> bool:
        """Whether any instance shows in the ghost tone at `t`."""
        return any(
            (s := L.state(m, k, t)) is not None and s.tone == "ghost"
            for m in self.members
            for k in range(len(m.insts))
        )

    def tag_on(self, t: float) -> bool:
        """Whether THEORY shows at `t`: the scene has a theory beat, a ghost shows and the globe does not."""
        return self.tag_rect is not None and self.ghost_on(t) and not self.globe_on(t)

    def cuts_at(self, t: float) -> list[Rect]:
        """`effects.line_cuts(head_rects, extra)` at `t`; extra holds the counter label's box and the union
        of the number's boxes from one frame before the counter shows, and THEORY's box while it shows."""
        extra = list(self._counter_boxes) if t >= self.counter_t - 1 / c.FPS else []
        if self.tag_rect is not None and self.tag_on(t):
            extra.append(self.tag_rect)
        return E.line_cuts(self.head_rects, extra)

    def keep_at(self, t: float) -> list[Rect]:
        """The keep-out boxes (placed calendars, padded TOON_CAL_GAP) live at `t`."""
        return [r for a, b, r in self.keep_out if a <= t < b]

    def fits(self, cam: Cam, t: float, m: Member, inst: Inst, s: State) -> bool:
        """Whether one shown instance is clear through `cam`: every silhouette box inside the safe x range,
        its body's centre box (the middle half of each side) out of the caption zone (SAFE_LEFT_PX,
        TOON_CAPTION_TOP, SAFE_RIGHT_PX, SAFE_BOTTOM_PX), in a counter scene its body under the top line,
        and no silhouette box on a headline box, THEORY (while it shows) or a keep-out box."""
        body = L.body_rect(m, inst, s, cam)
        parts = L.silhouette(m, inst, s, cam)
        tag = [self.tag_rect] if self.tag_rect is not None and self.tag_on(t) else []
        boxes = self.head_rects + tag + self.keep_at(t)
        return (
            all(_in_safe_x(p) for p in parts)
            and not _overlaps(_centre_box(body), _CAPTION_ZONE)
            and not (self.counter and _overlaps(body, (0.0, 0.0, c.WIDTH, self.top_line)))
            and not any(_overlaps(p, box) for p in parts for box in boxes)
        )

    def water_clear(self, cam: Cam, t: float) -> bool:
        """Whether, over water, the waterline (TOON_WATER_Y through `cam`) is inside no box of `cuts_at(t)`,
        bands included, so the waves are never cut at the surface."""
        if not self.water:
            return True
        y = cam(0, c.TOON_WATER_Y)[1]
        return not any(r[1] < y < r[3] for r in self.cuts_at(t))

    def clear(self, cam: Cam, t: float) -> bool:
        """`water_clear` and `fits` for every shown subject (`shown_subjects`)."""
        return self.water_clear(cam, t) and all(self.fits(cam, t, *x) for x in shown_subjects(self, t))

    def leave_out(self, shot: Shot, cams: dict[int, Cam], k_i: int) -> bool:
        """Whether `cams` keep the shot's subject (instance `k_i` of its target) whole and clear in every
        frame outside the globe once each other instance they would cut is left out for the whole shot;
        records those spans in `Inst.off` only when true. Never left out: the target, an instance
        `layout.may_leave_out` refuses, anything in a pull_out. The `keeps` callback of `layout.settle`."""
        assert shot.target is not None
        target = shot.target.insts[k_i]
        times = [k / c.FPS for k in cams if not self.globe_on(k / c.FPS)]
        ghost = all((s := L.state(shot.target, k_i, t)) is not None and s.tone == "ghost" for t in times)
        out: set[tuple[int, int]] = set()
        for t in times:
            cam = cams[round(t * c.FPS)]
            if not self.water_clear(cam, t):
                return False
            cut = self._cut_instances(cam, t, out)
            for n, i in cut:
                m = self.members[n]
                if (m.insts[i] is target or shot.kind == "pull_out"
                        or not L.may_leave_out(m, i, shot, times, ghost)):
                    return False
            out |= cut
        span = (min(cams) - 0.5) / c.FPS, (max(cams) + 0.5) / c.FPS
        for n, i in out:
            self.members[n].insts[i].off.append(span)
        return True

    def _cut_instances(self, cam: Cam, t: float, out: set[tuple[int, int]]) -> set[tuple[int, int]]:
        """(member index, instance index) of the shown instances, not already in `out`, that are not clear
        through `cam` at `t`."""
        cut = set()
        for n, m in enumerate(self.members):
            if L.entering(m, t):
                continue
            for i, inst in enumerate(m.insts):
                s = L.state(m, i, t)
                if s is None or s.scale <= _SHOWN_SCALE or (n, i) in out:
                    continue
                if not self.fits(cam, t, m, inst, s):
                    cut.add((n, i))
        return cut

    def pull_back(self, cam: Cam, t: float) -> Cam:
        """`cam` clamped, or blended toward `home` (bisected, 10 steps) only as far as `clear` needs."""
        if self.clear(cam.clamped(), t):
            return cam.clamped()
        lo, hi = 0.0, 1.0
        for _ in range(_PULL_BACK_STEPS):
            mid = (lo + hi) / 2
            lo, hi = (lo, mid) if self.clear(blend(cam, self.home, mid).clamped(), t) else (mid, hi)
        return blend(cam, self.home, hi).clamped()

    def crack_moving(self, t: float) -> bool:
        """Whether a crack piece still tilts (0 < tilt < 0.99 x TOON_CRACK_TILT) at `t`."""
        return any(
            (s := L.state(m, k, t)) is not None
            and s.piece is not None
            and 0 < s.piece[0] < c.TOON_CRACK_TILT * _CRACK_DONE
            for m in self.members
            for k in range(len(m.insts))
        )

    def shot_at(self, k: int) -> Shot:
        """The shot that draws frame `k` (frame_spans' rounding)."""
        return next(
            sh for sh in self.shots
            if math.ceil(sh.t0 * c.FPS - 1e-9) <= k < math.ceil(sh.t1 * c.FPS - 1e-9)
        )

    def _place_calendar(self, year: str, month: str, t: float) -> Calendar | None:
        """A spoken date's flip calendar, at the first free box at the largest scale, top down, right
        then left; None without room. It never shows past the scene, into its counter or over the globe."""
        reveals = E.flip_times(self.a, t)
        end = min(self.b, t + c.TOON_CAL_HOLD_S, self.counter_t if self.counter else math.inf)
        if self.locate and reveals[0] < self.locate[1][0]:
            end = min(end, self.locate[1][0])
        spans = E.frame_spans(reveals[0], end)
        if end <= t or any(self.globe_on(k / c.FPS) for k, _, _ in spans):
            return None
        keep = self._calendar_keep_out([k for k, _, _ in spans])
        top = max((r[3] for r in self.head_rects), default=0.0) + c.TOON_HEAD_GAP
        for scale in c.TOON_CAL_SCALES:
            w, h = c.TOON_CAL_SIZE[0] * scale, c.TOON_CAL_SIZE[1] * scale
            for y in np.arange(top, c.TOON_FIT_BOTTOM - h + 1e-6, c.TOON_CAL_Y_STEP):
                for x in (c.SAFE_RIGHT_PX - w, c.SAFE_LEFT_PX):
                    r = (float(x), float(y), float(x + w), float(y + h))
                    if not any(_overlaps(r, o) for o in keep):
                        return Calendar(r, scale, reveals[0], end, year, month, tuple(reveals))
        return None

    def _calendar_keep_out(self, frames: list[int]) -> list[Rect]:
        keep: list[Rect] = []
        for k in frames:
            cam, now = self.cams[k], k / c.FPS
            boxes = [r for m, i, s in shown_subjects(self, now) for r in L.silhouette(m, i, s, cam)]
            boxes += self.cuts_at(now)
            if self.tag_rect is not None and self.tag_on(now):
                boxes.append(self.tag_rect)
            keep += [_pad(r, c.TOON_CAL_GAP) for r in boxes]
        return keep

    def _make_room(self) -> None:
        """A close-up during a spoken date can leave its calendar no room. Such a calendar is placed as at
        the home camera, every shot is framed again to keep clear of it while it shows, and the calendars
        are placed again."""
        for m in self.members:
            for inst in m.insts:
                inst.off.clear()
        self.cams = dict.fromkeys(self.cams, self.home)
        for date, cal in zip(self.dates, self.calendars, strict=True):
            if cal is None and (home := self._place_calendar(*date)):
                self.keep_out.append((home.start, home.end, _pad(home.rect, c.TOON_CAL_GAP)))
        self.cams = cameras(self.shots, self)
        self.calendars = [self._place_calendar(*d) for d in self.dates]

    def rings_at(self, k: int) -> list[Ring]:
        """Frame `k`'s rings (screen px, `effects.fading_rings` against `cuts_at`): ripples on water with
        "ripples" particles, from the ends of each on_water body at TOON_WATER_Y (else TOON_RIPPLE_N spots),
        and spreads round each instance of a member in a spread segment. None while the globe shows."""
        return self._ripples(k) + self._spreads(k)

    def _ripples(self, k: int) -> list[Ring]:
        t, cam = k / c.FPS, self.cams[k]
        if self.globe_on(t) or self.spec.particles != "ripples":
            return []
        ends = [
            L.body_rect(m, inst, s, HOME)[side]
            for m in self.members
            if m.place == "on_water"
            for i, inst in enumerate(m.insts)
            if (s := L.state(m, i, t)) is not None
            for side in (0, 2)
        ]
        low, high = c.TOON_X_RANGE
        n = c.TOON_RIPPLE_N
        spots = ends or [low + (high - low) * (j + 0.5) / n for j in range(n)]
        u, rx = (t - self.a) / c.TOON_RIPPLE_S, c.TOON_RIPPLE_RX
        sources = [
            (cam(x, c.TOON_WATER_Y), rx * cam.z, c.TOON_RIPPLE_INNER * rx * cam.z,
             u + j * c.TOON_RIPPLE_PHASE)
            for j, x in enumerate(spots)
        ]
        return E.fading_rings(sources, c.TOON_RIPPLE_RY, self.cuts_at(t))

    def _spreads(self, k: int) -> list[Ring]:
        t, cam = k / c.FPS, self.cams[k]
        if self.globe_on(t):
            return []
        sources: list[E.Source] = []
        for m in self.members:
            seg = m.seg_at(t)
            if seg is None or seg[1] != "spread":
                continue
            for i, inst in enumerate(m.insts):
                if (s := L.state(m, i, t)) is not None:
                    r = L.body_rect(m, inst, s, cam)
                    inner = max(r[2] - r[0], r[3] - r[1]) / 4  # rings start behind the body
                    centre = ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)
                    u = (t - seg[0]) / c.TOON_SPREAD_S + inst.phase
                    sources.append((centre, c.TOON_SPREAD_R * inst.height * cam.z, inner, u))
        return E.fading_rings(sources, 1.0, self.cuts_at(t))

    def under_events(self) -> list[str]:
        """under.ass events: ground lines and grid outlines per camera run (split at the globe and at each
        change of `cuts_at`), then per frame ice and rings. Lines through `effects.lines_path`."""
        evs: list[str] = []
        layers, rgb = c.TOON_UNDER_LAYER, c.TOON_RGB
        runs = _camera_runs({
            k: (cam, self.cuts_at(k / c.FPS)) for k, cam in self.cams.items()
            if not self.globe_on(k / c.FPS)
        })
        for k0, k1, (cam, cuts) in runs:
            t0, t1 = max(self.a, (k0 - 0.5) / c.FPS), min(self.b, (k1 + 0.5) / c.FPS)
            if self._ground:
                path = E.lines_path(self._ground, cam, c.TOON_LINE_PX, cuts)
                evs.append(E.shape(t0, t1, layers["ground"], path, rgb["ground"]))
            if self.grid:  # through the camera, so auto detail shots keep the icons in their cells
                cells = [[(x, y), (x + s, y), (x + s, y + s), (x, y + s)] for x, y, s in self.cells]
                path = "".join(E.poly([cam(*q) for q in pts]) for pts in cells)
                evs.append(E.outline(t0, t1, layers["grid"], path, rgb["ground"], c.TOON_GRID_OUTLINE_PX))
        for k, t0, t1 in E.frame_spans(self.a, self.b):
            t = k / c.FPS
            if self.globe_on(t):
                continue
            if self.ice:
                evs += self.ice.events(t, t0, t1, self.cams[k], self.cuts_at(t))
            evs += E.ring_events(self._ripples(k), t0, t1, rgb["line"])
            evs += E.ring_events(self._spreads(k), t0, t1, rgb["accent"])
        return evs

    def over_events(self) -> list[str]:
        """over.ass events: per frame the globe (window, disc, marine caps, land, country and state, then
        the mask) or the ice collar, particles and splash drops; then THEORY, calendars, the headline and
        the counter."""
        evs: list[str] = []
        for k, t0, t1 in E.frame_spans(self.a, self.b):
            t = k / c.FPS
            if self.globe_on(t):
                evs += self._globe_events(t, t0, t1)
                continue
            cam = self.cams[k]
            if self.ice:
                evs += self._collar_events(t, t0, t1, cam)
            evs += self._particle_events(t, t0, t1, cam)
            drops = self._splash_drops(t)
            if drops:
                path = E.ellipses_path(drops, cam)
                evs.append(E.shape(t0, t1, c.TOON_OVER_LAYER["ring"], path, c.TOON_RGB["accent"]))
        evs += self._tag_events()
        evs += [e for cal in self.calendars if cal for e in E.calendar_events(cal)]
        return evs + self.headline + self.counter_events

    def _particle_events(self, t: float, t0: float, t1: float, cam: Cam) -> list[str]:
        kind = self.spec.particles
        rgb = c.TOON_RGB["accent" if kind in _ACCENT_PARTICLES else "line"]
        lines, ells = self._particles(t - self.a)
        cam = HOME if kind in _WEATHER else cam
        cuts = self.cuts_at(t)
        paths = [E.lines_path(lines, cam, c.TOON_LINE_PX, cuts)]
        if ells and kind == "bubbles":
            paths.append(E.rings_path(ells, cam, 2 * c.TOON_LINE_PX, cuts))
        elif ells:
            paths.append(E.ellipses_path(ells, cam))
        return [E.shape(t0, t1, c.TOON_OVER_LAYER["part"], p, rgb) for p in paths if p]

    def _collar_events(self, t: float, t0: float, t1: float, cam: Cam) -> list[str]:
        """On ice, a shallow ice lens over each ground instance's foot: frozen in, and carried along."""
        lenses = ""
        for m in self.members:
            if m.place != "ground":
                continue
            for i, inst in enumerate(m.insts):
                s = L.state(m, i, t)
                if s is not None and s.scale > _SHOWN_SCALE:
                    rx = c.TOON_COLLAR_RX * m.foot(inst) * s.scale
                    ry = c.TOON_ICE_COLLAR * inst.height * s.scale
                    centre = cam(s.x, s.y - c.TOON_COLLAR_LIFT * ry)
                    lenses += E.smooth(E.circle_pts(*centre, rx * cam.z, ry * cam.z, c.TOON_COLLAR_PTS))
        if not lenses:
            return []
        width = E.line_w(c.TOON_LINE_PX / 2, cam.z)
        return [E.shape(t0, t1, c.TOON_OVER_LAYER["part"], lenses, c.TOON_RGB["ice"], c.TOON_RGB["line"],
                        width, c.TOON_ICE_ALPHA)]

    def _splash_drops(self, t: float) -> list[E.Ell]:
        drops: list[E.Ell] = []
        if not self.water:
            return drops
        for m in self.members:
            seg = m.seg_at(t)
            if seg is None:
                continue
            u = t - seg[0] - c.TOON_CRACK_GROW_S
            for i, inst in enumerate(m.insts):
                s = L.state(m, i, t)
                if s is not None and s.piece is not None and s.piece[1] > 0 and u < c.TOON_SPLASH_S:
                    x = s.x + m.sprite.w * c.TOON_SPLASH_X * inst.height / m.sprite.h
                    drops += E.splash(u, (x, c.TOON_WATER_Y), random.Random(i))
        return drops

    def _globe_events(self, t: float, t0: float, t1: float) -> list[str]:
        """The globe in its window: it zooms inside the window's circle, and a mask over the rest of the
        frame, its edge the window's outline, keeps the zoom off the headline and captions."""
        assert self.locate is not None and self.globe_view is not None
        place, (g0, _) = self.locate
        cx, cy, r0 = self.globe_view
        frame = globe.paths(place, t - g0, (cx, cy), r0)
        rgb, layers = c.TOON_RGB, c.TOON_OVER_LAYER
        bg, line, accent = rgb["bg"], rgb["line"], rgb["accent"]
        w, h, pad = float(c.WIDTH), float(c.HEIGHT), c.TOON_GLOBE_MASK_PAD
        whole = E.poly([(0.0, 0.0), (w, 0.0), (w, h), (0.0, h)])
        evs = [
            E.shape(t0, t1, layers["globe_bg"], whole, bg),
            E.shape(t0, t1, layers["globe"], frame.disc, bg, line, c.TOON_LINE_PX),
        ]
        evs += [
            E.shape(t0, t1, layers["globe"], cap, accent, alpha=f"{c.GLOBE_MARINE_ALPHA:02X}",
                    blur=frame.marine_blur)
            for cap in frame.marine if cap
        ]
        edge = c.TOON_GLOBE_EDGE_PX
        evs.append(E.shape(t0, t1, layers["globe"], frame.land, bg, line, edge))
        for path, alpha in ((frame.country, frame.country_alpha), (frame.state, 0)):
            if path:
                evs.append(E.shape(t0, t1, layers["globe"], path, accent, line, edge, f"{alpha:02X}"))
        angles = np.linspace(0, 2 * math.pi, c.TOON_GLOBE_RIM_PTS, endpoint=False)
        rim = [(cx + r0 * math.cos(a), cy - r0 * math.sin(a)) for a in angles]
        outer = [(-pad, -pad), (w + pad, -pad), (w + pad, h + pad), (-pad, h + pad)]
        mask = E.poly(outer) + E.poly(rim)
        return [*evs, E.shape(t0, t1, layers["globe_mask"], mask, bg, line, c.TOON_LINE_PX)]

    def _tag_events(self) -> list[str]:
        """THEORY, fixed, while a theory subject is shown."""
        evs: list[str] = []
        on: float | None = None
        for k, t0, _ in E.frame_spans(self.a, self.b):
            shown = self.tag_on(k / c.FPS)
            if shown and on is None:
                on = t0
            if not shown and on is not None:
                evs.append(theory_tag(on, t0))
                on = None
        if on is not None:
            evs.append(theory_tag(on, self.b))
        return evs


def shown_subjects(scene: Scene, t: float) -> list[tuple[Member, Inst, State]]:
    """The instances shown at `t` (scale over 0.01), but not those still entering from off frame."""
    out = []
    for m in scene.members:
        if L.entering(m, t):
            continue
        out += [
            (m, inst, s) for i, inst in enumerate(m.insts)
            if (s := L.state(m, i, t)) is not None and s.scale > _SHOWN_SCALE
        ]
    return out


def _shot_frames(shot: Shot, scene: Scene) -> dict[int, Cam]:
    frames = [k for k, _, _ in E.frame_spans(shot.t0, shot.t1)]
    m = shot.target
    if m is None or shot.kind in ("wide", "globe") or scene.grid:
        return dict.fromkeys(frames, scene.home)
    k_i = next((i for i in range(len(m.insts)) if L.state(m, i, shot.t0) is not None), None)
    if k_i is None:
        return dict.fromkeys(frames, scene.home)
    found = k_i
    return L.settle(shot, found, frames, scene.region, scene.home,
                    lambda cams: scene.leave_out(shot, cams, found))


def cameras(shots: list[Shot], scene: Scene) -> dict[int, Cam]:
    """The camera for every frame of `shots`: home for wide and globe shots, in a grid scene or with no
    shown target instance, else `layout.settle` with `scene.leave_out`; TOON_CRACK_SHAKE while a crack
    piece moves; then `scene.pull_back`."""
    out: dict[int, Cam] = {}
    x_px, x_rate, y_px, y_rate = c.TOON_CRACK_SHAKE
    for shot in shots:
        for k, cam in _shot_frames(shot, scene).items():
            t = k / c.FPS
            if scene.crack_moving(t):
                cam = Cam(cam.z, cam.cx + x_px * math.sin(t * x_rate), cam.cy + y_px * math.sin(t * y_rate))
            out[k] = scene.pull_back(cam, t)
    return out


@dataclass(frozen=True)
class Build:
    """Every scene of a script, and the under.ass and over.ass documents (ass_kit.header plus events)."""

    scenes: list[Scene]
    under: str
    over: str


def build(script: Script, timings: list[WordTiming], windows: list[tuple[float, float]],
          sprites: dict[str, Sprite]) -> Build:
    """Every scene of a toon `script` (each scene's visual.data, a dict, read through
    `ToonScene.model_validate`) over its window, scene i (0-based)
    seeded i, kinds from `script.cast` (None counts as "object"). No checks run here: checks.py runs
    them on the result. Raises ToonError for a scene that cannot be built."""
    words = [norm(w) for w in script.narration_words()]
    kinds: dict[str, str] = {m.id: m.kind or "object" for m in script.cast}
    scenes: list[Scene] = []
    under: list[str] = []
    over: list[str] = []
    ranges = word_ranges(script)
    for i, (sc, (a, b)) in enumerate(zip(script.scenes, windows, strict=True)):
        where = f"scene {i + 1}"
        spec = ToonScene.model_validate(sc.visual.data)
        times = cue_times(spec, words, ranges[i], timings, where)
        try:
            scene = Scene(spec, sc.on_screen_text, a, b, times, sprites, kinds, seed=i)
            under += scene.under_events()
            over += scene.over_events()
        except ToonError as err:
            raise ToonError(f"{where}: {err}") from err
        scenes.append(scene)
    return Build(scenes, header() + "\n".join(under) + "\n", header() + "\n".join(over) + "\n")

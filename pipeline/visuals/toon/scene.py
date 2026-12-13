"""Toon scene: one script scene assembled into its members, cameras and ASS events (contract;
p3g-scene implements it).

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

from dataclasses import dataclass

from pipeline.schema import Script, ToonScene, WordTiming
from pipeline.visuals.toon.effects import Calendar, Ice, Ring
from pipeline.visuals.toon.globe import Place
from pipeline.visuals.toon.layout import Inst, Member, Shot, State
from pipeline.visuals.toon.sprites import Sprite
from pipeline.visuals.toon.types import Cam, Rect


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
    raise NotImplementedError("p3g-scene")


def norm(word: str) -> str:
    """A word as cues are matched: lower case with only a to z and 0 to 9 kept ("3,219" is "3219")."""
    raise NotImplementedError("p3g-scene")


def cue_times(spec: ToonScene, words: list[str], span: tuple[int, int], timings: list[WordTiming],
              where: str) -> CueTimes:
    """Cue times from the normed `words` inside `span`: a beat's cue is its first occurrence after the
    previous beat's word, the counter and locate cues the first in the span. A date is a spoken word
    (as timed, before norm) of four digits in TOON_YEAR_RANGE plus trailing punctuation at most, so
    "3,219" is not one, with the first TOON_MONTHS month among the three words before it, if any.
    Raises ToonError (`where`, the cue) for a cue not spoken in order."""
    raise NotImplementedError("p3g-scene")


def text_of(event: str) -> str:
    """The text an ASS Dialogue event shows, override blocks removed."""
    raise NotImplementedError("p3g-scene")


def text_rects(event: str) -> list[Rect]:
    """Boxes of a positioned text event, one per \\pos or one at each end of a \\move: measured width
    (pipeline.visuals.diagram's width table, plus \\fsp letter spacing per letter), TOON_CAP_LINE x \\fs
    high, padded by its \\bord. Size defaults to CAPTION_FONT_SIZE, border and spacing to 0."""
    raise NotImplementedError("p3g-scene")


def statement(text: str, a: float, b: float) -> list[str]:
    """The headline: diagram's statement events for `text` in capitals at up to TOON_HEADLINE_SIZE (down
    to DIAGRAM_STATEMENT_MIN_PX, at most DIAGRAM_STATEMENT_LINES lines), recoloured to TOON_RGB's line
    and accent, outlined TOON_HEAD_BORD px in its background colour. Raises ToonError when the text would
    be cut or any box ends under TOON_HEADLINE_BOTTOM. An empty text has no events."""
    raise NotImplementedError("p3g-scene")


def theory_tag(a: float, b: float) -> str:
    """"THEORY" in the ghost colour at TOON_THEORY_POS, TOON_THEORY_SIZE px, \\fsp TOON_THEORY_SPACING,
    no border, on ASS_LAYER_CARD in CARD_STYLE."""
    raise NotImplementedError("p3g-scene")


def counter_label(spec: ToonScene, headline: list[str]) -> str:
    """The counter's label in capitals, or "" with no counter or when the headline (punctuation dropped)
    already shows the label as whole words (owner, round 8)."""
    raise NotImplementedError("p3g-scene")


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
        raise NotImplementedError("p3g-scene")

    def globe_on(self, t: float) -> bool:
        """Whether the globe shows at `t`: inside the locate span [g0, g1). The span opens
        `globe.highlight_at` before the locate cue (not before `a`) and lasts GLOBE_S (not past `b`)."""
        raise NotImplementedError("p3g-scene")

    def ghost_on(self, t: float) -> bool:
        """Whether any instance shows in the ghost tone at `t`."""
        raise NotImplementedError("p3g-scene")

    def tag_on(self, t: float) -> bool:
        """Whether THEORY shows at `t`: the scene has a theory beat, a ghost shows and the globe does not."""
        raise NotImplementedError("p3g-scene")

    def cuts_at(self, t: float) -> list[Rect]:
        """`effects.line_cuts(head_rects, extra)` at `t`; extra holds the counter label's box and the union
        of the number's boxes from one frame before the counter shows, and THEORY's box while it shows."""
        raise NotImplementedError("p3g-scene")

    def keep_at(self, t: float) -> list[Rect]:
        """The keep-out boxes (placed calendars, padded TOON_CAL_GAP) live at `t`."""
        raise NotImplementedError("p3g-scene")

    def fits(self, cam: Cam, t: float, m: Member, inst: Inst, s: State) -> bool:
        """Whether one shown instance is clear through `cam`: every silhouette box inside the safe x range,
        its body's centre box (the middle half of each side) out of the caption zone (SAFE_LEFT_PX,
        TOON_CAPTION_TOP, SAFE_RIGHT_PX, SAFE_BOTTOM_PX), in a counter scene its body under the top line,
        and no silhouette box on a headline box, THEORY (while it shows) or a keep-out box."""
        raise NotImplementedError("p3g-scene")

    def water_clear(self, cam: Cam, t: float) -> bool:
        """Whether, over water, the waterline (TOON_WATER_Y through `cam`) is inside no box of `cuts_at(t)`,
        bands included, so the waves are never cut at the surface."""
        raise NotImplementedError("p3g-scene")

    def clear(self, cam: Cam, t: float) -> bool:
        """`water_clear` and `fits` for every shown subject (`shown_subjects`)."""
        raise NotImplementedError("p3g-scene")

    def leave_out(self, shot: Shot, cams: dict[int, Cam], k_i: int) -> bool:
        """Whether `cams` keep the shot's subject (instance `k_i` of its target) whole and clear in every
        frame outside the globe once each other instance they would cut is left out for the whole shot;
        records those spans in `Inst.off` only when true. Never left out: the target, an instance
        `layout.may_leave_out` refuses, anything in a pull_out. The `keeps` callback of `layout.settle`."""
        raise NotImplementedError("p3g-scene")

    def pull_back(self, cam: Cam, t: float) -> Cam:
        """`cam` clamped, or blended toward `home` (bisected, 10 steps) only as far as `clear` needs."""
        raise NotImplementedError("p3g-scene")

    def crack_moving(self, t: float) -> bool:
        """Whether a crack piece still tilts (0 < tilt < 0.99 x TOON_CRACK_TILT) at `t`."""
        raise NotImplementedError("p3g-scene")

    def shot_at(self, k: int) -> Shot:
        """The shot that draws frame `k` (frame_spans' rounding)."""
        raise NotImplementedError("p3g-scene")

    def rings_at(self, k: int) -> list[Ring]:
        """Frame `k`'s rings (screen px, `effects.fading_rings` against `cuts_at`): ripples on water with
        "ripples" particles, from the ends of each on_water body at TOON_WATER_Y (else TOON_RIPPLE_N spots),
        and spreads round each instance of a member in a spread segment. None while the globe shows."""
        raise NotImplementedError("p3g-scene")

    def under_events(self) -> list[str]:
        """under.ass events: ground lines and grid outlines per camera run (split at the globe and at each
        change of `cuts_at`), then per frame ice and rings. Lines through `effects.lines_path`."""
        raise NotImplementedError("p3g-scene")

    def over_events(self) -> list[str]:
        """over.ass events: per frame the globe (window, disc, marine caps, land, country and state, then
        the mask) or the ice collar, particles and splash drops; then THEORY, calendars, the headline and
        the counter."""
        raise NotImplementedError("p3g-scene")


def shown_subjects(scene: Scene, t: float) -> list[tuple[Member, Inst, State]]:
    """The instances shown at `t` (scale over 0.01), but not those still entering from off frame."""
    raise NotImplementedError("p3g-scene")


def cameras(shots: list[Shot], scene: Scene) -> dict[int, Cam]:
    """The camera for every frame of `shots`: home for wide and globe shots, in a grid scene or with no
    shown target instance, else `layout.settle` with `scene.leave_out`; TOON_CRACK_SHAKE while a crack
    piece moves; then `scene.pull_back`."""
    raise NotImplementedError("p3g-scene")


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
    raise NotImplementedError("p3g-scene")

"""Diagram scenes for "chart" and "steps" scripts, drawn as libass events (task p3c-diagram).

The look is D3 from p3c-diagram-spike, approved at G6 (2026-12-01): DIAGRAM_BG_RGB background, cream
lines and text, one amber accent, no particles, and real motion (step boxes slide in, arrows draw in,
fills and bars grow with the count-up). Events are ass_kit Dialogue lines for scenes.ass; compose burns
them under the captions, so a diagram video needs no image and no Flux call.

Rules the locked tests read (tests/visuals/test_diagram.py):
- Drawings (`\\p1`) use the Shape style's top-left alignment with absolute frame coordinates: a path
  point (x, y) shows at (px + x * sx, py + y * sy), where (px, py) is the `\\pos` or either end of the
  `\\move` and sx, sy are `\\fscx`, `\\fscy` / 100 (1 when absent). No `\\an` other than 7, no `\\org`,
  no rotation. Every drawing but the background lies inside DIAGRAM_AREA (outline included). The
  statement line above it is statement_events, a separate call, so a scene with no diagram (scene 1,
  or one holding the diagram before it) still shows its own statement.
- Text is ass_kit text events (Card style, centred unless an `\\an` tag says otherwise), escaped with
  ass_kit so model text never becomes a tag. Labels show as `label.upper()`; a steps value shows as
  given, as its own text in its box. Every text fits between SAFE_LEFT_PX and SAFE_RIGHT_PX by widths
  measured from the font, and labels sit at DIAGRAM_LABEL_FONT_SIZE or smaller, never under
  DIAGRAM_LABEL_MIN_PX.
- Numbers count up through `overlays.count_up_events` (called through the module) with
  DIAGRAM_PALETTE, from start + DIAGRAM_DELAY_S; there is no second counter. Fills and bars grow
  over the same count-up time (COUNTER_STEPS * COUNTER_STEP_S).
- "Accent shape": a drawing whose `\\1c` is DIAGRAM_ACCENT_RGB and whose `\\1a` is not &HFF&.
"""

from pipeline import constants as c
from pipeline.visuals import overlays

DIAGRAM_PALETTE = overlays.Palette(c.DIAGRAM_ACCENT_RGB, c.DIAGRAM_TEXT_RGB, c.DIAGRAM_BG_RGB)
BACKGROUND_LAYER = 0


def background_events(start: float, end: float) -> list[str]:
    """The whole frame in DIAGRAM_BG_RGB from `start` to `end`, on BACKGROUND_LAYER: one accent-free
    drawing covering (0, 0) to (WIDTH, HEIGHT)."""
    raise NotImplementedError("p3c-diagram")


def statement_events(text: str, start: float, end: float) -> list[str]:
    """A scene's on_screen_text across the top (the D3 statement line), inside [start, end], on a
    layer above BACKGROUND_LAYER. [] for empty or blank text.

    One ass_kit text event per line, at most DIAGRAM_STATEMENT_LINES lines, centred (no `\\an` or
    `\\an5`) on the middle of DIAGRAM_AREA's x, each line wholly inside DIAGRAM_STATEMENT_ZONE and
    between DIAGRAM_AREA's left and right by widths measured from the font. Shown as written (no
    case change), escaped through ass_kit; the last shown word is in DIAGRAM_ACCENT_RGB, the rest in
    DIAGRAM_TEXT_RGB. Lines break between words. Size: DIAGRAM_STATEMENT_FONT_SIZE, shrunk to fit,
    never under DIAGRAM_STATEMENT_MIN_PX, and the same for every line. Text that still does not fit
    is cut: the lines hold the longest fitting run of leading words (a single word too long for a
    line is cut at a character) and the last line ends in "...". When nothing is cut, the lines
    joined with spaces are the text with its runs of whitespace made single spaces. Deterministic.
    """
    raise NotImplementedError("p3c-diagram")


def diagram_events(kind: str, items: list[dict[str, str]], start: float, end: float) -> list[str]:
    """One scene's diagram as Dialogue lines inside [start, end], on layers above BACKGROUND_LAYER.

    `kind` is in DIAGRAM_KINDS and `items` ({"label", "value"} dicts) is valid for it (validate.py).
    At `end` the diagram has settled and holds; the router extends `end` over scenes with no diagram.
    Its settled drawings span at least DIAGRAM_FILL_MIN of DIAGRAM_AREA's height.
    - counter: the label, a container whose accent fill rises with the count-up of the value.
    - percent: the label, a 10 by 10 grid of cells; exactly round(value) cells light in order as the
      number counts, each lit cell one accent subpath (one `m`), and nothing else in the accent.
    - compare: both labels, one accent shape per item whose area follows its value, the ratio capped
      at DIAGRAM_COMPARE_MAX_RATIO (equal values, both 0 included, give equal areas); each value
      counts up. Item 0's shape comes first: top to bottom when the shapes are stacked, else left
      to right.
    - steps: 2 to 4 boxes appear in item order from start + DIAGRAM_DELAY_S, DIAGRAM_STEP_S apart
      (less in a short scene), each sliding in (at least 20 px, by `\\move`) with its label (and
      value, if any) inside it; a drawing between each box and the next is its arrow. While sliding,
      everything stays inside DIAGRAM_AREA and the safe zone.
    Deterministic. Raises ValueError for an unknown kind or a wrong item count.
    """
    raise NotImplementedError("p3c-diagram")

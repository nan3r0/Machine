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
  statement line above it is statement_events, a separate call; a scene with no diagram shows its
  statement large in the area instead, through big_statement_events.
- Text is ass_kit text events (Card style, centred unless an `\\an` tag says otherwise), escaped with
  ass_kit so model text never becomes a tag. Labels and values show as written; a steps value
  shows as its own text in its box. Every text fits between SAFE_LEFT_PX and SAFE_RIGHT_PX by widths
  measured from the font, and labels sit at DIAGRAM_LABEL_FONT_SIZE or smaller, never under
  DIAGRAM_LABEL_MIN_PX.
- Numbers count up through `overlays.count_up_events` (called through the module) with
  DIAGRAM_PALETTE, from start + DIAGRAM_DELAY_S; there is no second counter. Fills and bars grow
  over the same count-up time (COUNTER_STEPS * COUNTER_STEP_S).
- "Accent shape": a drawing whose `\\1c` is DIAGRAM_ACCENT_RGB and whose `\\1a` is not &HFF&.
"""

import math
import re
from collections.abc import Callable

from pipeline import constants as c
from pipeline.render.captions_ass import escape_ass_text
from pipeline.visuals import overlays
from pipeline.visuals.ass_kit import CARD_STYLE, ass_colour, dialogue

DIAGRAM_PALETTE = overlays.Palette(c.DIAGRAM_ACCENT_RGB, c.DIAGRAM_TEXT_RGB, c.DIAGRAM_BG_RGB)
BACKGROUND_LAYER = 0

# Layout in frame pixels, inside DIAGRAM_AREA. These are the p3c-diagram layout, judged by visual QA;
# constants.py holds only the area, sizes and timings they are built on.
_L, _T, _R, _B = c.DIAGRAM_AREA
_CX = (_L + _R) / 2
_LINE_LAYER, _FILL_LAYER, _TEXT_LAYER = BACKGROUND_LAYER + 1, BACKGROUND_LAYER + 2, c.ASS_LAYER_CARD
_LABEL_Y = 490
_FILL_ALPHA = "70"  # see-through accent for fills and bars, as in the spike
_THIN_PX, _TRACK_PX = 2, 3  # grid cell and bar track outlines; boxes use DIAGRAM_OUTLINE_PX
_COUNTER_BOX = (124, 540, 444, 1000)
_COUNTER_FULL = 0.75  # share of the box the fill rises to
_COUNTER_NUM = (680, 770)
_CELL, _PITCH, _GRID = 40, 46, (100, 540)
_PERCENT_NUM = (721, 767)
_BAR_TOPS, _BAR_PX, _BAR_RIGHT = (540, 810), 180, 560
_BAR_LABEL_ABOVE = 40
_COMPARE_NUM_X = (_BAR_RIGHT + _R) / 2 + 20
_STEPS_TOP, _STEPS_BOTTOM, _STEP_GAP, _SLIDE_PX = 530, 1000, 50, 40
_STATEMENT_Y = sum(c.DIAGRAM_STATEMENT_ZONE) / 2
_STATEMENT_SPREAD = 0.55  # statement lines sit twice this many sizes apart, the block centred
_MS = 1000


def _px(text: str, size: float) -> float:
    """Drawn width of `text` at `size`, read from the font overlays.py measures with."""
    return overlays._advance_em(text) * size / overlays._LIBASS_EM_SCALE


def _fit(texts: list[str], size: int, width: float) -> int:
    """`size`, or smaller so the widest of `texts` is at most `width` px."""
    widest = max(overlays._advance_em(t) for t in texts) / overlays._LIBASS_EM_SCALE
    return min(size, math.floor(width / widest)) if widest else size


def _rect(x0: float, y0: float, x1: float, y1: float) -> str:
    return f"m {x0:g} {y0:g} l {x1:g} {y0:g} {x1:g} {y1:g} {x0:g} {y1:g} "


def _shape(start: float, end: float, layer: int, path: str, fill: str, line: str | None = None,
           bord: float = 0, alpha: str = "00", tags: str = "") -> str:
    """A drawing in absolute frame coordinates: `\\an7` at (0, 0), or at the `\\move` in `tags`."""
    place = "" if "\\move" in tags else "\\pos(0,0)"
    edge = f"\\3c{ass_colour(line)}\\bord{bord:g}" if line else "\\bord0"
    block = f"{{\\an7{place}\\1c{ass_colour(fill)}\\1a&H{alpha}&{edge}\\shad0{tags}\\p1}}"
    return dialogue(start, end, layer, f"{block}{path}{{\\p0}}")


def _text(body: str, start: float, end: float, place: str, size: int, rgb: str = c.DIAGRAM_TEXT_RGB,
          tags: str = "") -> str:
    """A Card style text event; `body` is already escaped and `place` is a `\\pos` or `\\move` tag, so
    a sliding text never carries both (libass keeps the first)."""
    block = f"{{{place}\\q2\\fs{size}\\1c{ass_colour(rgb)}\\bord0\\shad0{tags}}}"
    return dialogue(start, end, _TEXT_LAYER, block + body, CARD_STYLE)


def _fade() -> str:
    return f"\\fad({round(c.OVERLAY_FADE_S * _MS)},0)"


def _ease(u: float) -> float:
    """The count-up's cubic ease-out, so fills keep pace with the number."""
    return 1 - (1 - min(max(u, 0.0), 1.0)) ** 3


def _count_s(c0: float, end: float) -> float:
    """How long count_up_events takes from `c0` in a scene ending at `end` (its own step maths)."""
    steps = max(2, min(c.COUNTER_STEPS, int((end - c0) / c.COUNTER_STEP_S + 1e-9)))
    return min(steps * min(c.COUNTER_STEP_S, (end - c0) / steps), end - c0)


def _grow(path_at: Callable[[float], str], c0: float, end: float) -> list[str]:
    """An accent fill drawn by `path_at(share)`: one event per frame while the count runs, then one
    settled event held to `end`."""
    done = c0 + _count_s(c0, end)
    evs = []
    for k in range(math.ceil(c0 * c.FPS - 1e-9), math.ceil(done * c.FPS - 1e-9)):
        a, b = max(c0, (k - 0.5) / c.FPS), min(done, (k + 0.5) / c.FPS)
        share = _ease((k / c.FPS - c0) / (done - c0))
        if share > 0 and b > a:
            evs.append(_shape(a, b, _FILL_LAYER, path_at(share), c.DIAGRAM_ACCENT_RGB, alpha=_FILL_ALPHA))
    return evs + [_shape(done, end, _FILL_LAYER, path_at(1.0), c.DIAGRAM_ACCENT_RGB, alpha=_FILL_ALPHA)]


def _count(kind: str, value: str, c0: float, end: float, pos: tuple[float, float]) -> list[str]:
    return overlays.count_up_events(kind, value, c0, end, pos=pos, font_size=c.OVERLAY_NUM_FONT_SIZE,
                                    palette=DIAGRAM_PALETTE)


def _label(label: str, start: float, end: float, pos: tuple[float, float], width: float,
           align: str = "") -> str:
    size = _fit([label], c.DIAGRAM_LABEL_FONT_SIZE, width)
    return _text(escape_ass_text(label), start, end, f"\\pos({pos[0]:g},{pos[1]:g})", size,
                 tags=align + _fade())


def _number(value: str) -> float:
    return float(re.sub(r"[^\d.]", "", value) or 0)


def background_events(start: float, end: float) -> list[str]:
    """The whole frame in DIAGRAM_BG_RGB from `start` to `end`, on BACKGROUND_LAYER: one accent-free
    drawing covering (0, 0) to (WIDTH, HEIGHT)."""
    return [_shape(start, end, BACKGROUND_LAYER, _rect(0, 0, c.WIDTH, c.HEIGHT), c.DIAGRAM_BG_RGB)]


def _wrap(words: list[str], size: int, most: int) -> list[str] | None:
    """`words` greedily in lines of the area's width at `size`; None past `most` lines or when a word
    alone is too wide."""
    lines: list[str] = []
    for word in words:
        if lines and _px(f"{lines[-1]} {word}", size) <= _R - _L:
            lines[-1] += f" {word}"
        elif _px(word, size) <= _R - _L:
            lines.append(word)
        else:
            return None
    return lines if len(lines) <= most else None


def _cut(words: list[str], size: int, most: int) -> list[str]:
    """The longest run of leading words that fits with "..." after it; a word too long for a line
    alone (or a first word that leaves no room for the dots) is cut at a character."""
    n = 0
    while n < len(words) and _wrap(words[:n] + [words[n] + "..."], size, most):
        n += 1
    if n < len(words) and (n == 0 or _px(words[n], size) > _R - _L):
        k = len(words[n])
        while k > 0 and not _wrap(words[:n] + [words[n][:k] + "..."], size, most):
            k -= 1
        if k:
            return _wrap(words[:n] + [words[n][:k] + "..."], size, most) or []
    return _wrap(words[:n - 1] + [words[n - 1] + "..."], size, most) or [] if n else ["..."]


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
    return _statement(text, start, end, (c.DIAGRAM_STATEMENT_FONT_SIZE, c.DIAGRAM_STATEMENT_MIN_PX),
                      c.DIAGRAM_STATEMENT_LINES, _STATEMENT_Y)


def big_statement_events(text: str, start: float, end: float) -> list[str]:
    """A scene's on_screen_text large and centred in DIAGRAM_AREA, for a scene with no diagram.

    The rules of statement_events, but at most DIAGRAM_BIG_STATEMENT_LINES lines, sized from
    DIAGRAM_BIG_STATEMENT_FONT_SIZE down to DIAGRAM_BIG_STATEMENT_MIN_PX, the block of lines centred
    on the middle of DIAGRAM_AREA's y and wholly inside the area.
    """
    return _statement(text, start, end, (c.DIAGRAM_BIG_STATEMENT_FONT_SIZE, c.DIAGRAM_BIG_STATEMENT_MIN_PX),
                      c.DIAGRAM_BIG_STATEMENT_LINES, (_T + _B) / 2)


def _statement(text: str, start: float, end: float, sizes: tuple[int, int], most: int,
               mid_y: float) -> list[str]:
    """`text` as up to `most` centred lines at the largest size in `sizes` (high, low) that fits,
    cut with "..." at the low size if it still does not; the block of lines is centred on `mid_y`."""
    words = text.split()
    if not words:
        return []
    high, low = sizes
    size, lines = low, None
    for size in range(high, low - 1, -1):
        lines = _wrap(words, size, most)
        if lines:
            break
    lines = lines or _cut(words, size, most)
    pitch = 2 * _STATEMENT_SPREAD * size
    out = []
    for k, line in enumerate(lines):
        head, _, last = line.rpartition(" ")
        body = escape_ass_text(head) + " " if head else ""
        body += f"{{\\1c{ass_colour(c.DIAGRAM_ACCENT_RGB)}}}" if k == len(lines) - 1 else ""
        body += escape_ass_text(last)
        y = mid_y + pitch * (k - (len(lines) - 1) / 2)
        out.append(_text(body, start, end, f"\\pos({_CX:g},{y:g})", size, tags=_fade()))
    return out


def _counter(its: list[dict[str, str]], start: float, end: float, c0: float) -> list[str]:
    x0, y0, x1, y1 = _COUNTER_BOX
    inset = c.DIAGRAM_OUTLINE_PX / 2
    top = y1 - (y1 - y0) * _COUNTER_FULL

    def fill(share: float) -> str:
        return _rect(x0 + inset, y1 - inset - (y1 - inset - top) * share, x1 - inset, y1 - inset)

    return ([_label(its[0]["label"], start, end, (_CX, _LABEL_Y), _R - _L),
             _shape(start, end, _LINE_LAYER, _rect(*_COUNTER_BOX), c.DIAGRAM_BG_RGB, c.DIAGRAM_LINE_RGB,
                    c.DIAGRAM_OUTLINE_PX, alpha="FF", tags=_fade())]
            + _grow(fill, c0, end) + _count("counter", its[0]["value"], c0, end, _COUNTER_NUM))


def _percent(its: list[dict[str, str]], start: float, end: float, c0: float) -> list[str]:
    value = its[0]["value"]
    lit = round(_number(value))
    cells = [(_GRID[0] + (k % 10) * _PITCH, _GRID[1] + (k // 10) * _PITCH) for k in range(100)]
    grid = "".join(_rect(x, y, x + _CELL, y + _CELL) for x, y in cells)
    evs = [_label(its[0]["label"], start, end, (_CX, _LABEL_Y), _R - _L),
           _shape(start, end, _LINE_LAYER, grid, c.DIAGRAM_BG_RGB, c.DIAGRAM_LINE_RGB, _THIN_PX,
                  alpha="FF", tags=_fade())]
    count_s = _count_s(c0, end)
    for k, (x, y) in enumerate(cells[:lit]):
        # cell k + 1 lights when the eased count reaches k + 1
        lights = c0 + count_s * (1 - (1 - (k + 1) / lit) ** (1 / 3))
        evs.append(_shape(min(lights, end), end, _FILL_LAYER, _rect(x, y, x + _CELL, y + _CELL),
                          c.DIAGRAM_ACCENT_RGB))
    return evs + _count("percent", value, c0, end, _PERCENT_NUM)


def _compare(its: list[dict[str, str]], start: float, end: float, c0: float) -> list[str]:
    values = [_number(item["value"]) for item in its]
    top = max(values)
    x0 = _L + c.DIAGRAM_OUTLINE_PX
    full = _BAR_RIGHT - x0
    evs: list[str] = []
    for item, v, y0 in zip(its, values, _BAR_TOPS, strict=True):
        length = full * (max(v / top, 1 / c.DIAGRAM_COMPARE_MAX_RATIO) if top else 1.0)
        y1 = y0 + _BAR_PX

        def bar(share: float, y0: float = y0, y1: float = y1, length: float = length) -> str:
            return _rect(x0, y0, x0 + length * share, y1)

        evs += [_label(item["label"], start, end, (x0, y0 - _BAR_LABEL_ABOVE), _R - x0, "\\an4"),
                _shape(start, end, _LINE_LAYER, _rect(x0, y0, _BAR_RIGHT, y1), c.DIAGRAM_BG_RGB,
                       c.DIAGRAM_LINE_RGB, _TRACK_PX, alpha="FF", tags=_fade())]
        evs += _grow(bar, c0, end) + _count("counter", item["value"], c0, end,
                                             (_COMPARE_NUM_X, (y0 + y1) / 2))
    return evs


def _steps(its: list[dict[str, str]], start: float, end: float, c0: float) -> list[str]:
    n = len(its)
    box_h = (_STEPS_BOTTOM - _STEPS_TOP - (n - 1) * _STEP_GAP) / n
    step_s = min(c.DIAGRAM_STEP_S, (end - c0) / n)
    x0, x1 = _L + c.DIAGRAM_OUTLINE_PX, _R - c.DIAGRAM_OUTLINE_PX
    room = x1 - x0 - 2 * c.DIAGRAM_OUTLINE_PX
    slide_ms = round(c.OVERLAY_FADE_S * _MS)
    evs: list[str] = []
    for k, item in enumerate(its):
        t = c0 + k * step_s
        y0 = _STEPS_TOP + k * (box_h + _STEP_GAP)
        slide = f"\\move(0,{-_SLIDE_PX},0,0,0,{slide_ms}){_fade()}"
        edge = c.DIAGRAM_ACCENT_RGB if k == n - 1 else c.DIAGRAM_LINE_RGB
        evs.append(_shape(t, end, _LINE_LAYER, _rect(x0, y0, x1, y0 + box_h), c.DIAGRAM_BG_RGB, edge,
                          c.DIAGRAM_OUTLINE_PX, alpha="FF", tags=slide))
        texts = [(item["label"], 0.5)] if not item["value"] else [
            (item["label"], 0.32), (item["value"], 0.72)]
        share = 0.6 if len(texts) == 1 else 0.4
        size = _fit([s for s, _ in texts], min(c.DIAGRAM_LABEL_FONT_SIZE, math.floor(box_h * share)), room)
        for shown, at in texts:
            y = y0 + box_h * at
            place = f"\\move({_CX:g},{y - _SLIDE_PX:g},{_CX:g},{y:g},0,{slide_ms})"
            evs.append(_text(escape_ass_text(shown), t, end, place, size, tags=_fade()))
        if k:
            ay0, ay1 = y0 - _STEP_GAP + 6, y0 - 6
            arrow = _rect(_CX - 3, ay0, _CX + 3, ay1 - 14) + _triangle(ay1 - 16, ay1)
            draw = (f"\\clip(0,{ay0:.0f},{c.WIDTH},{ay0:.0f})"
                    f"\\t(0,{slide_ms},\\clip(0,{ay0:.0f},{c.WIDTH},{ay1:.0f}))")
            evs.append(_shape(t, end, _LINE_LAYER, arrow, c.DIAGRAM_LINE_RGB, tags=draw))
    return evs


def _triangle(y0: float, y1: float) -> str:
    """A downward arrow head on the area's centre line."""
    return f"m {_CX - 14:g} {y0:g} l {_CX + 14:g} {y0:g} {_CX:g} {y1:g} "


_KINDS = {"counter": _counter, "percent": _percent, "compare": _compare, "steps": _steps}


def diagram_events(kind: str, items: list[dict[str, str]], start: float, end: float) -> list[str]:
    """One scene's diagram as Dialogue lines inside [start, end], on layers above BACKGROUND_LAYER.

    `kind` is in DIAGRAM_KINDS and `items` ({"label", "value"} dicts) is valid for it (validate.py).
    At `end` the diagram has settled and holds; the router passes the scene's own span.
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
    if kind not in c.DIAGRAM_KINDS:
        raise ValueError(f"unknown diagram kind {kind!r}")
    low, high = c.DIAGRAM_ITEMS[kind]
    if not low <= len(items) <= high:
        raise ValueError(f"{kind} takes {low} to {high} items, got {len(items)}")
    return _KINDS[kind](items, start, end, min(start + c.DIAGRAM_DELAY_S, end))

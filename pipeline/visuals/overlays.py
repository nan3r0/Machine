"""Art overlays: a counter, timer or percent as large type, no box and no ring (task p3c-overlays).

The look is O1 from p3c-motion-spike, approved at G2b: the number counts up in OVERLAY_NUM_RGB with a
soft dark halo, the label sits below it, both fade in, drift up OVERLAY_DRIFT_PX over the scene and
fade out. The O2 fog reveal for a percent is drawn by compose, not here. Events are ass_kit Dialogue
lines for scenes.ass; colours and sizes are set inline in each event, because the header is shared.
The halo is each event's own border (`\\3c` halo colour, `\\bord`, `\\blur` OVERLAY_HALO_BLUR), never a
second event, so one number shows at a time and the label is one event.
"""

import re
import struct
from functools import cache
from pathlib import Path
from typing import NamedTuple

from pipeline import constants as c
from pipeline.render.captions_ass import escape_ass_text
from pipeline.visuals.ass_kit import CARD_STYLE, ass_colour, dialogue

_FONT = Path(__file__).resolve().parents[2] / c.FONTS_DIR / "Montserrat-Bold.ttf"
_LIBASS_EM_SCALE = 1.219  # libass sizes a font so ascent + descent equals the font size
_NUMBER = re.compile(r"(\$?)([0-9][0-9,]*)(\.[0-9]+)?(.*)", re.DOTALL)
_MS = 1000


class Palette(NamedTuple):
    """RRGGBB colours of an overlay: the number, the label and the halo behind both."""

    number: str
    label: str
    halo: str


PAINT_PALETTE = Palette(c.OVERLAY_NUM_RGB, c.OVERLAY_LABEL_RGB, c.OVERLAY_HALO_RGB)


@cache
def _font_tables() -> tuple[bytes, dict[str, int]]:
    data = _FONT.read_bytes()
    count = struct.unpack(">H", data[4:6])[0]
    offsets = {}
    for i in range(count):
        tag, _, offset, _ = struct.unpack(">4sIII", data[12 + 16 * i:28 + 16 * i])
        offsets[tag.decode()] = offset
    return data, offsets


def _glyph(char: str) -> int:
    """Glyph id of `char` from the Windows Unicode BMP cmap (format 4); 0 when the font lacks it."""
    data, t = _font_tables()
    cmap = t["cmap"]
    sub = cmap
    for i in range(struct.unpack(">H", data[cmap + 2:cmap + 4])[0]):
        platform, encoding, offset = struct.unpack(">HHI", data[cmap + 4 + 8 * i:cmap + 12 + 8 * i])
        if (platform, encoding) == (3, 1):
            sub = cmap + offset
    seg2 = struct.unpack(">H", data[sub + 6:sub + 8])[0]
    n = seg2 // 2
    ends = struct.unpack(f">{n}H", data[sub + 14:sub + 14 + seg2])
    base = sub + 16 + seg2
    starts = struct.unpack(f">{n}H", data[base:base + seg2])
    deltas = struct.unpack(f">{n}h", data[base + seg2:base + 2 * seg2])
    range_base = base + 2 * seg2
    range_offsets = struct.unpack(f">{n}H", data[range_base:range_base + seg2])
    code = ord(char)
    for k in range(n):
        if starts[k] <= code <= ends[k]:
            if range_offsets[k] == 0:
                return int((code + deltas[k]) & 0xFFFF)
            at = range_base + 2 * k + range_offsets[k] + 2 * (code - starts[k])
            glyph = struct.unpack(">H", data[at:at + 2])[0]
            return (glyph + deltas[k]) & 0xFFFF if glyph else 0
    return 0


@cache
def _advance_em(text: str) -> float:
    """Sum of the advance widths of `text` in em, read from the committed font (lessons.md 2026-11-26)."""
    data, t = _font_tables()
    units = struct.unpack(">H", data[t["head"] + 18:t["head"] + 20])[0]
    metrics = struct.unpack(">H", data[t["hhea"] + 34:t["hhea"] + 36])[0]
    total = 0
    for char in text:
        glyph = min(_glyph(char), metrics - 1)
        total += struct.unpack(">H", data[t["hmtx"] + 4 * glyph:t["hmtx"] + 4 * glyph + 2])[0]
    return float(total / units)


def _fit_size(texts: list[str], size: int, x: float) -> int:
    """`size`, or smaller so the widest of `texts`, centred on `x`, stays between the safe edges."""
    room = 2 * min(x - c.SAFE_LEFT_PX, c.SAFE_RIGHT_PX - x)
    widest = max(_advance_em(text) for text in texts) / _LIBASS_EM_SCALE
    return min(size, int(room / widest))


def _frames(kind: str, value: str, steps: int) -> list[str]:
    """The `steps` shown texts of a count, from 0 up to the value (cubic ease-out)."""
    if kind == "timer":
        target, decimals, prefix, suffix = float(int(value)), 0, "", ""
    else:
        found = _NUMBER.fullmatch(value)
        if not found:
            raise ValueError(f"not a {kind} value: {value!r}")
        prefix, whole, fraction, suffix = found.groups(default="")
        target, decimals = float(whole.replace(",", "") + fraction), len(fraction) - 1 if fraction else 0
    last = steps - 1
    shown = []
    for k in range(steps):
        number = target * (1 - (1 - k / last) ** 3)
        if kind == "timer":
            shown.append(f"{int(round(number)) // 60}:{int(round(number)) % 60:02d}")
        else:
            shown.append(f"{prefix}{number:{',' if kind == 'counter' else ''}.{decimals}f}{suffix}")
    return shown


def _alpha(t: float, start: float, end: float) -> int:
    """ASS alpha (0 opaque, 255 clear) at `t` of an overlay shown over [start, end]."""
    fade = c.OVERLAY_FADE_S
    visible = min(max((t - start) / fade, 0), max((end - t) / fade, 0), 1)
    return round(255 * (1 - visible))


def _fade_tags(a: float, b: float, start: float, end: float) -> str:
    """Alpha of the event [a, b] of an overlay over [start, end]: faded in, held, faded out."""
    fade = c.OVERLAY_FADE_S
    tags = f"\\alpha&H{_alpha(a, start, end):02X}&"
    if a < start + fade:
        cut = min(b, start + fade)
        tags += f"\\t(0,{round((cut - a) * _MS)},\\alpha&H{_alpha(cut, start, end):02X}&)"
    if b > end - fade:
        tags += (f"\\t({round((max(a, end - fade) - a) * _MS)},{round((b - a) * _MS)},"
                 f"\\alpha&H{_alpha(b, start, end):02X}&)")
    return tags


def _event(text: str, a: float, b: float, span: tuple[float, float], pos: tuple[float, float],
           size: int, rgb: str, halo: str) -> str:
    """One text event over [a, b] of an overlay shown over `span`: centred, no wrap, halo, drift, fades."""
    start, end = span
    x, y = pos
    drift = c.OVERLAY_DRIFT_PX / (end - start)
    y_a, y_b = y - drift * (a - start), y - drift * (b - start)
    tags = (f"\\an5\\q2\\move({x:g},{y_a:.1f},{x:g},{y_b:.1f})\\fs{size}\\1c{ass_colour(rgb)}"
            f"\\3c{ass_colour(halo)}\\bord{c.OVERLAY_HALO_BLUR}\\blur{c.OVERLAY_HALO_BLUR}"
            f"{_fade_tags(a, b, start, end)}")
    return dialogue(a, b, c.ASS_LAYER_CARD, f"{{{tags}}}{text}", CARD_STYLE)


def count_up_events(kind: str, value: str, start: float, end: float, *, pos: tuple[float, float],
                    font_size: int, palette: Palette = PAINT_PALETTE) -> list[str]:
    """The number of an overlay counting up, as Dialogue lines centred on `pos`.

    `kind` is in OVERLAY_KINDS and `value` is valid for it (validate.py). The count runs
    COUNTER_STEPS steps of COUNTER_STEP_S from `start` with a cubic ease-out; the last step holds to
    `end`. Shown text: a counter keeps the value's `$` and unit and groups digits with commas
    ("3219" shows "3,219"), a timer shows m:ss ("72" shows "1:12"), a percent ends in `%`. Shown
    numbers never go down and the last one is the value. The font size is `font_size`, or smaller
    so the widest shown text fits between SAFE_LEFT_PX and SAFE_RIGHT_PX. Deterministic. p3c-diagram
    reuses this with its own palette.
    """
    if kind not in c.OVERLAY_KINDS:
        raise ValueError(f"unknown overlay kind {kind!r}")
    steps = max(2, min(c.COUNTER_STEPS, int((end - start) / c.COUNTER_STEP_S + 1e-9)))
    step = min(c.COUNTER_STEP_S, (end - start) / steps)
    runs: list[list[float | str]] = []  # [text, from]; equal neighbours merge into one longer event
    for k, text in enumerate(_frames(kind, value, steps)):
        if not runs or runs[-1][0] != text:
            runs.append([text, start + k * step])
    ends = [float(r[1]) for r in runs[1:]] + [end]
    size = _fit_size([str(r[0]) for r in runs], font_size, pos[0])
    return [_event(str(text), float(a), b, (start, end), pos, size, palette.number, palette.halo)
            for (text, a), b in zip(runs, ends, strict=True)]


def overlay_events(kind: str, label: str, value: str, start: float, end: float, *,
                   palette: Palette = PAINT_PALETTE) -> list[str]:
    """Number and label of one scene's overlay, as Dialogue lines inside [start, end].

    The number is count_up_events from start + OVERLAY_DELAY_S at OVERLAY_NUM_POS and
    OVERLAY_NUM_FONT_SIZE; the label is one event at OVERLAY_LABEL_POS and OVERLAY_LABEL_FONT_SIZE,
    shrunk to fit the safe width, its text escaped with ass_kit so model text never becomes an
    override tag. Both fade in and out over OVERLAY_FADE_S and drift up by at most
    OVERLAY_DRIFT_PX. Raises ValueError for an unknown kind.
    """
    shown_from = start + c.OVERLAY_DELAY_S
    number = count_up_events(kind, value, shown_from, end, pos=c.OVERLAY_NUM_POS,
                             font_size=c.OVERLAY_NUM_FONT_SIZE, palette=palette)
    size = _fit_size([label], c.OVERLAY_LABEL_FONT_SIZE, c.OVERLAY_LABEL_POS[0])
    return number + [_event(escape_ass_text(label), shown_from, end, (shown_from, end),
                            c.OVERLAY_LABEL_POS, size, palette.label, palette.halo)]

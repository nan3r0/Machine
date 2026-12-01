"""Text widths measured from the committed font file (lessons.md 2026-11-26), stdlib only.

libass sizes a font so ascent + descent (1.219 em for Montserrat Bold) equals the font size, so a
text drawn at `\\fs` f is advance_em(text) * f / LIBASS_EM_SCALE pixels wide.
"""

import struct
from functools import cache
from pathlib import Path

FONT = Path(__file__).resolve().parents[2] / "assets" / "fonts" / "Montserrat-Bold.ttf"
LIBASS_EM_SCALE = 1.219


@cache
def _tables() -> tuple[bytes, dict[str, int]]:
    data = FONT.read_bytes()
    count = struct.unpack(">H", data[4:6])[0]
    offsets = {}
    for i in range(count):
        tag, _, offset, _ = struct.unpack(">4sIII", data[12 + 16 * i:28 + 16 * i])
        offsets[tag.decode()] = offset
    return data, offsets


def _glyph(char: str) -> int:
    """Glyph id from the Windows Unicode BMP cmap (format 4)."""
    data, t = _tables()
    cmap = t["cmap"]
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
                return (code + deltas[k]) & 0xFFFF
            at = range_base + 2 * k + range_offsets[k] + 2 * (code - starts[k])
            glyph = struct.unpack(">H", data[at:at + 2])[0]
            return (glyph + deltas[k]) & 0xFFFF if glyph else 0
    return 0


@cache
def advance_em(text: str) -> float:
    """Sum of the advance widths of `text`, in em."""
    data, t = _tables()
    units = struct.unpack(">H", data[t["head"] + 18:t["head"] + 20])[0]
    metrics = struct.unpack(">H", data[t["hhea"] + 34:t["hhea"] + 36])[0]
    total = 0
    for char in text:
        glyph = min(_glyph(char), metrics - 1)
        total += struct.unpack(">H", data[t["hmtx"] + 4 * glyph:t["hmtx"] + 4 * glyph + 2])[0]
    return total / units


def drawn_px(text: str, font_size: float) -> float:
    return advance_em(text) * font_size / LIBASS_EM_SCALE

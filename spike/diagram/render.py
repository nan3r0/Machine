"""Throwaway p3c-diagram-spike (never merged): 2D diagram scenes computed per frame in Python and drawn as
libass vector events in one scenes.ass, burned by the production compose() on a solid background.

Usage: python -m spike.diagram.render OUT_DIR [--dry]
--dry uses fake word timings, writes every variant's .ass and runs the checks, with no FFmpeg, Kokoro or
alignment. The checks run in both modes, so a CI run cannot pass with a broken scenes.ass.

Kinds (from spike/diagram/demo.json, one per scene): title, counter, percent, compare, steps.
Variants, one compose call each:
  D1   Funcheta look: off-white, black lines, one orange accent, current captions
  D2   D1 with dark captions (dark fill, no outline, accent highlight)
  D3   painted palette: dark teal, cream lines, amber accent
  D1p  D1 with 3x the particles
  D1m  D1 with particles as 0.5 s straight \\move segments instead of one event per frame
  D1n  only if D1p took over half of RENDER_BUDGET_S: particles drawn by numpy into raw frames piped to
       FFmpeg under the libass layers
"""

import json
import math
import random
import re
import struct
import subprocess
import sys
import time
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from pipeline import constants
from pipeline.constants import FONTS_DIR, FPS, HEIGHT, RENDER_BUDGET_S, SAFE_LEFT_PX, SAFE_RIGHT_PX, WIDTH
from pipeline.render import compose
from pipeline.render.captions_ass import BLACK, HIGHLIGHT, WHITE, build_ass, escape_ass_text
from pipeline.schema import Script, WordTiming
from pipeline.visuals.ass_kit import CARD_STYLE, ass_colour, dialogue, header

HERE = Path(__file__).parent
ROOT = HERE.parent.parent
FONT = ROOT / FONTS_DIR / "Montserrat-Bold.ttf"
VOICE = "am_liam"  # provisional (G1b), set at runtime on pipeline.voice.kokoro as spike/p3c-voice did
VOICE_LANG = "a"
VOICE_SHA256 = "c82550757ddb31308b97f30040dda8c2d609a9e2de6135848d0a948368138518"
VOICE_SPEED = 0.75
FAKE_WORD_S = 0.42

PALETTES = {
    "light": {"bg": "F4F1EA", "line": "1A1A1A", "accent": "E8501E"},
    "teal": {"bg": "12302F", "line": "F1E6CF", "accent": "E3A332"},
}
DARK_CAPTION = "1A1A1A"
# tag, palette, captions, particle density, particle method
VARIANTS = [
    ("D1", "light", "current", 1, "frame"),
    ("D2", "light", "dark", 1, "frame"),
    ("D3", "teal", "current", 1, "frame"),
    ("D1p", "light", "current", 3, "frame"),
    ("D1m", "light", "current", 1, "move"),
]
D1N = ("D1n", "light", "current", 1, "numpy")

CX = (SAFE_LEFT_PX + SAFE_RIGHT_PX) / 2
AREA = (84, 500, 888, 980)  # diagram box: inside the safe zone, above CAPTION_BAND_TOP_PX
AREA_W = AREA[2] - AREA[0]
STATEMENT_Y, STATEMENT_SIZE = 400, 64
LABEL_SIZE, LABEL_MIN_PX = 44, 30
DELAY_S, COUNT_S, SEG_S = 0.4, 1.5, 0.5
RADIUS = 7
PER_GROUP = 24  # particles per scene at density 1
# Layers, back to front: particles, fills, outlines, text, statement.
L_PART, L_FILL, L_LINE, L_TEXT, L_STATE = 1, 2, 3, 5, 6


# ---------- font metrics (lessons.md 2026-11-26: measure, do not guess) ----------


def font_ems(path: Path) -> dict[str, float]:
    """Advance width in em of every printable ASCII character, from the TTF's cmap (format 4) and hmtx."""
    data = path.read_bytes()
    tables = {
        data[12 + 16 * i : 16 + 16 * i].decode("latin-1"): struct.unpack(
            ">I", data[20 + 16 * i : 24 + 16 * i]
        )[0]
        for i in range(struct.unpack(">H", data[4:6])[0])
    }
    upem = struct.unpack(">H", data[tables["head"] + 18 : tables["head"] + 20])[0]
    n_metrics = struct.unpack(">H", data[tables["hhea"] + 34 : tables["hhea"] + 36])[0]
    cmap = tables["cmap"]
    sub = None
    for i in range(struct.unpack(">H", data[cmap + 2 : cmap + 4])[0]):
        plat, enc, off = struct.unpack(">HHI", data[cmap + 4 + 8 * i : cmap + 12 + 8 * i])
        if plat == 3 and enc in (0, 1) and struct.unpack(">H", data[cmap + off : cmap + off + 2])[0] == 4:
            sub = cmap + off
    assert sub is not None, "no format 4 cmap"
    segs = struct.unpack(">H", data[sub + 6 : sub + 8])[0] // 2
    arr = [
        struct.unpack(f">{segs}H", data[sub + 14 + k * 2 * segs + (2 if k else 0) :][: 2 * segs])
        for k in range(4)
    ]
    ends, starts, deltas, ranges = arr
    ems = {}
    for code in range(32, 127):
        for s in range(segs):
            if starts[s] <= code <= ends[s]:
                if ranges[s] == 0:
                    glyph = (code + deltas[s]) & 0xFFFF
                else:
                    at = sub + 16 + 6 * segs + 2 * s + ranges[s] + 2 * (code - starts[s])
                    glyph = (struct.unpack(">H", data[at : at + 2])[0] + deltas[s]) & 0xFFFF
                rec = tables["hmtx"] + 4 * min(glyph, n_metrics - 1)
                ems[chr(code)] = struct.unpack(">H", data[rec : rec + 2])[0] / upem
                break
    return ems


EMS = font_ems(FONT)


def text_em(text: str) -> float:
    return sum(EMS.get(ch, max(EMS.values())) for ch in text)


def fit(text: str, size: int, width: float) -> int:
    """`size`, shrunk so `text` fits one line of `width` px, by advances measured from the font."""
    return max(1, min(size, int(width / max(text_em(text), 1e-6))))


# ---------- ASS helpers ----------


def rect(x0: float, y0: float, x1: float, y1: float) -> str:
    return f"m {x0:.1f} {y0:.1f} l {x1:.1f} {y0:.1f} {x1:.1f} {y1:.1f} {x0:.1f} {y1:.1f} "


def circle(cx: float, cy: float, r: float) -> str:
    k = 0.5523 * r
    return (
        f"m {cx + r:.1f} {cy:.1f} "
        f"b {cx + r:.1f} {cy + k:.1f} {cx + k:.1f} {cy + r:.1f} {cx:.1f} {cy + r:.1f} "
        f"b {cx - k:.1f} {cy + r:.1f} {cx - r:.1f} {cy + k:.1f} {cx - r:.1f} {cy:.1f} "
        f"b {cx - r:.1f} {cy - k:.1f} {cx - k:.1f} {cy - r:.1f} {cx:.1f} {cy - r:.1f} "
        f"b {cx + k:.1f} {cy - r:.1f} {cx + r:.1f} {cy - k:.1f} {cx + r:.1f} {cy:.1f} "
    )


def shape(
    start: float,
    end: float,
    layer: int,
    path: str,
    fill: str,
    line: str | None = None,
    bord: float = 0,
    alpha: str = "00",
    tags: str = "",
) -> str:
    """A drawing in absolute frame coordinates (\\an7 at (0,0)), or at a \\move given in `tags`."""
    place = "" if "\\move" in tags else "\\pos(0,0)"
    edge = f"\\3c{ass_colour(line)}\\bord{bord:g}" if line else "\\bord0"
    block = f"{{\\an7{place}\\1c{ass_colour(fill)}\\1a&H{alpha}&{edge}\\shad0{tags}\\p1}}"
    return dialogue(start, end, layer, f"{block}{path}{{\\p0}}")


def text(
    s: str,
    start: float,
    end: float,
    layer: int,
    pos: tuple[float, float],
    size: int,
    rgb: str,
    tags: str = "",
) -> str:
    block = f"{{\\pos({pos[0]:g},{pos[1]:g})\\fs{size}\\1c{ass_colour(rgb)}\\bord0\\shad0{tags}}}"
    return dialogue(start, end, layer, block + escape_ass_text(s), CARD_STYLE)


def statement(s: str, a: float, b: float, pal: dict[str, str]) -> str:
    """The scene's on-screen text on top, last word in the accent (the Funcheta statement line)."""
    *head, last = s.split()
    body = escape_ass_text(" ".join(head)) + (" " if head else "")
    body += f"{{\\1c{ass_colour(pal['accent'])}}}" + escape_ass_text(last)
    block = (
        f"{{\\an5\\pos({CX:g},{STATEMENT_Y})\\fs{STATEMENT_SIZE}\\1c{ass_colour(pal['line'])}"
        f"\\bord0\\shad0\\fad(150,0)}}"
    )
    return dialogue(a, b, L_STATE, block + body, CARD_STYLE)


def frame_spans(t0: float, t1: float) -> list[tuple[float, float, float]]:
    """(frame time, event start, event end) for each frame shown in [t0, t1). Each event is centred on its
    frame, so centisecond rounding never shows a frame twice or skips one."""
    first, last = math.ceil(t0 * FPS - 1e-9), math.ceil(t1 * FPS - 1e-9)
    return [(k / FPS, max(0.0, (k - 0.5) / FPS), (k + 0.5) / FPS) for k in range(first, last)]


def ease(u: float) -> float:
    u = min(max(u, 0.0), 1.0)
    return 1 - (1 - u) ** 3


_VALUE = re.compile(r"(\D*?)((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)(\D*)")


def count_texts(value: str, n: int) -> list[str]:
    """`n` texts counting up to `value` (prefix and suffix kept), non-decreasing, the last exactly `value`."""
    m = _VALUE.fullmatch(value)
    if not m or n < 2:
        return [value] * max(n, 1)
    pre, num, suf = m.groups()
    target = float(num.replace(",", ""))
    spec = f"{',' if ',' in num else ''}.{len(num.partition('.')[2])}f"
    shown = [f"{pre}{format(target * ease(k / (n - 1)), spec)}{suf}" for k in range(n - 1)] + [value]
    numbers = [float(_VALUE.fullmatch(s).group(2).replace(",", "")) for s in shown]  # type: ignore[union-attr]
    assert numbers == sorted(numbers) and shown[-1] == value, f"counter not monotone: {value}"
    return shown


def counter(
    value: str, c0: float, b: float, pos: tuple[float, float], size: int, rgb: str, an: str
) -> list[str]:
    """A per-frame count-up from c0 over COUNT_S; the last text holds to b."""
    spans = frame_spans(c0, min(c0 + COUNT_S, b))
    assert spans, f"no room to count {value} before {b}"
    spans[-1] = (spans[-1][0], spans[-1][1], b)
    shown = count_texts(value, len(spans))
    return [text(s, t0, t1, L_TEXT, pos, size, rgb, an) for s, (_, t0, t1) in zip(shown, spans, strict=True)]


# ---------- particles: one seeded simulation, three ways to draw it ----------


@dataclass(frozen=True)
class P:
    offset: float  # s, phase in its cycle at the group start
    period: float  # s, a multiple of SEG_S so cycle wraps land on \move segment boundaries
    x0: float
    y0: float
    x1: float
    y1: float
    fall: bool  # y eases in (gravity) instead of moving linearly


@dataclass(frozen=True)
class Group:
    start: float
    end: float
    parts: list[P]


def at(p: P, s: float) -> tuple[float, float]:
    """Position at local time s in [0, period]."""
    u = s / p.period
    return p.x0 + (p.x1 - p.x0) * u, p.y0 + (p.y1 - p.y0) * (u * u if p.fall else u)


def positions(g: Group, t: float) -> list[tuple[float, float]]:
    return [at(p, (t - g.start + p.offset) % p.period) for p in g.parts]


def make_group(
    rng: random.Random,
    n: int,
    start: float,
    end: float,
    period: float,
    fall: bool,
    spawn: tuple[float, float, float, float],
    move: tuple[float, float, float, float],
) -> Group:
    """n particles born uniformly in `spawn` (x0, y0, x1, y1), each travelling by a delta drawn from `move`
    (dx min, dx max, dy min, dy max) over one period."""
    parts = []
    for _ in range(n):
        x, y = rng.uniform(spawn[0], spawn[2]), rng.uniform(spawn[1], spawn[3])
        dx, dy = rng.uniform(move[0], move[1]), rng.uniform(move[2], move[3])
        parts.append(P(rng.uniform(0, period), period, x, y, x + dx, y + dy, fall))
    return Group(start, end, parts)


def per_frame_events(groups: list[Group], rgb: str) -> list[str]:
    """One event per frame per group, every particle of the group in one path."""
    evs = []
    for g in groups:
        for t, t0, t1 in frame_spans(g.start, g.end):
            path = "".join(circle(x, y, RADIUS) for x, y in positions(g, t))
            evs.append(shape(t0, t1, L_PART, path, rgb))
    return evs


def move_events(groups: list[Group], rgb: str) -> list[str]:
    """One event per particle per SEG_S, a straight \\move between the simulated end points."""
    dot = circle(RADIUS, RADIUS, RADIUS)  # drawn from (0,0), so the \move point is its top-left
    evs = []
    for g in groups:
        for p in g.parts:
            j = math.floor(p.offset / SEG_S)
            while (seg0 := g.start - p.offset + j * SEG_S) < g.end:
                t0, t1 = max(seg0, g.start), min(seg0 + SEG_S, g.end)
                local = j * SEG_S - math.floor(j * SEG_S / p.period + 1e-9) * p.period
                (ax, ay), (bx, by) = at(p, local + t0 - seg0), at(p, local + t1 - seg0)
                if t1 > t0:
                    move = f"\\move({ax - RADIUS:.1f},{ay - RADIUS:.1f},{bx - RADIUS:.1f},{by - RADIUS:.1f})"
                    evs.append(shape(t0, t1, L_PART, dot, rgb, tags=move))
                j += 1
    return evs


# ---------- the five kinds: (events, particle groups) for one scene window ----------


def kind_title(items: list[dict], a: float, b: float, pal: dict, rng: random.Random, n: int):
    label = items[0]["label"]
    size = fit(label, 120, AREA_W)
    y = 720
    width = text_em(label) * size
    x0, x1, uy = CX - width / 2, CX + width / 2, y + size * 0.62
    top, bottom = f"{uy - 10:.0f}", f"{uy + 20:.0f}"
    grow = f"\\clip({x0:.0f},{top},{x0:.0f},{bottom})\\t(300,900,\\clip({x0:.0f},{top},{x1:.0f},{bottom}))"
    evs = [
        text(label, a, b, L_TEXT, (CX, y), size, pal["accent"], "\\an5\\fad(200,0)"),
        shape(a, b, L_LINE, rect(x0, uy, x1, uy + 10), pal["line"], tags=grow),
    ]
    group = make_group(rng, n, a, b, 3.0, False, AREA, (-40, 40, -160, -100))
    return evs, [group]


def kind_counter(items: list[dict], a: float, b: float, pal: dict, rng: random.Random, n: int):
    label, value = items[0]["label"], items[0]["value"]
    box = (124, 600, 444, 970)
    c0 = a + DELAY_S
    evs = [
        text(label, a, b, L_TEXT, (CX, 540), fit(label, LABEL_SIZE, AREA_W), pal["line"], "\\an5"),
        shape(a, b, L_LINE, rect(*box), pal["bg"], pal["line"], 6, alpha="FF"),
    ]
    full = (box[3] - box[1]) * 0.75
    for t, t0, t1 in frame_spans(c0, b):
        level = full * ease((t - c0) / COUNT_S)
        if level > 0.5:
            evs.append(
                shape(t0, t1, L_FILL, rect(box[0], box[3] - level, box[2], box[3]), pal["accent"], alpha="70")
            )
    evs += counter(value, c0, b, (670, 785), fit(value, 150, 400), pal["accent"], "\\an5")
    spawn = (box[0] + 20, box[1] - 60, box[2] - 20, box[1] - 30)
    return evs, [make_group(rng, n, a, b, 1.5, True, spawn, (-10, 10, 300, 360))]


def kind_percent(items: list[dict], a: float, b: float, pal: dict, rng: random.Random, n: int):
    label, value = items[0]["label"], items[0]["value"]
    lit = round(float(value.rstrip("%")))
    cell, gap, gx, gy = 34, 6, 104, 580
    cells = [(gx + (k % 10) * (cell + gap), gy + (k // 10) * (cell + gap)) for k in range(100)]
    grid = "".join(rect(x, y, x + cell, y + cell) for x, y in cells)
    c0 = a + DELAY_S
    evs = [
        text(label, a, b, L_TEXT, (CX, 540), fit(label, LABEL_SIZE, AREA_W), pal["line"], "\\an5"),
        shape(a, b, L_LINE, grid, pal["bg"], pal["line"], 2, alpha="FF"),
    ]
    for k in range(lit):
        x, y = cells[k]
        evs.append(
            shape(
                min(c0 + COUNT_S * k / max(lit, 1), b),
                b,
                L_FILL,
                rect(x, y, x + cell, y + cell),
                pal["accent"],
                tags="\\fad(80,0)",
            )
        )
    evs += counter(value, c0, b, (700, 780), fit(value, 150, 330), pal["accent"], "\\an5")
    lit_events = sum(e.startswith(f"Dialogue: {L_FILL},") for e in evs)
    assert lit_events == lit, f"percent lit {lit_events} cells, wanted {lit}"
    return evs, []


def kind_compare(items: list[dict], a: float, b: float, pal: dict, rng: random.Random, n: int):
    values = [float(i["value"].replace(",", "")) for i in items]
    top = max(values) or 1.0
    full = AREA_W - 200
    c0 = a + DELAY_S
    evs, groups = [], []
    for k, (item, v) in enumerate(zip(items, values, strict=True)):
        y0 = 520 + k * 240
        length = full * max(v / top, 0.2)  # capped ratio: the small one stays visible
        by0, by1 = y0 + 60, y0 + 140
        evs.append(
            text(
                item["label"],
                a,
                b,
                L_TEXT,
                (AREA[0], y0 + 20),
                fit(item["label"], LABEL_SIZE, AREA_W),
                pal["line"],
                "\\an4",
            )
        )
        evs.append(
            shape(
                a, b, L_LINE, rect(AREA[0], by0, AREA[0] + full, by1), pal["bg"], pal["line"], 3, alpha="FF"
            )
        )
        for t, t0, t1 in frame_spans(c0, b):
            grown = length * ease((t - c0) / COUNT_S)
            if grown > 0.5:
                evs.append(
                    shape(t0, t1, L_FILL, rect(AREA[0], by0, AREA[0] + grown, by1), pal["accent"], alpha="70")
                )
        evs += counter(
            item["value"],
            c0,
            b,
            (AREA[0] + length + 24, (by0 + by1) / 2),
            fit(max(i["value"] for i in items), 72, 170),
            pal["accent"],
            "\\an4",
        )
        share = max(3, round(n * v / sum(values)))
        groups.append(
            make_group(
                rng,
                share,
                c0,
                b,
                1.0,
                False,
                (AREA[0], by0 + 12, AREA[0] + 10, by1 - 12),
                (length - 20, length - 10, -4, 4),
            )
        )
    return evs, groups


def kind_steps(items: list[dict], a: float, b: float, pal: dict, rng: random.Random, n: int):
    count, box_h = len(items), 90
    gap = (AREA[3] - AREA[1] - count * box_h) / (count - 1)
    step = min(1.6, (b - a - 1.0) / count)
    evs, groups = [], []
    for k, item in enumerate(items):
        y0 = AREA[1] + k * (box_h + gap)
        t = a + 0.3 + k * step
        edge = pal["accent"] if k == count - 1 else pal["line"]
        evs.append(
            shape(
                t,
                b,
                L_LINE,
                rect(AREA[0], y0, AREA[2], y0 + box_h),
                pal["bg"],
                edge,
                5,
                alpha="FF",
                tags="\\fad(200,0)",
            )
        )
        evs.append(
            text(
                item["label"],
                t,
                b,
                L_TEXT,
                (CX, y0 + box_h / 2),
                fit(item["label"], LABEL_SIZE, AREA_W - 40),
                pal["line"],
                "\\an5\\fad(200,0)",
            )
        )
        if k == count - 1:
            break
        ay0, ay1 = y0 + box_h + 8, y0 + box_h + gap - 8
        arrow = (
            rect(CX - 3, ay0, CX + 3, ay1 - 18)
            + f"m {CX - 14:.1f} {ay1 - 20:.1f} l {CX + 14:.1f} {ay1 - 20:.1f} {CX:.1f} {ay1:.1f} "
        )
        draw = f"\\clip(0,{ay0:.0f},{WIDTH},{ay0:.0f})\\t(400,900,\\clip(0,{ay0:.0f},{WIDTH},{ay1:.0f}))"
        evs.append(shape(t, b, L_LINE, arrow, pal["line"], tags=draw))
        groups.append(
            make_group(
                rng,
                max(3, n // (count - 1)),
                min(t + 0.9, b),
                b,
                1.0,
                False,
                (CX - 22, ay0, CX + 22, ay0 + 4),
                (-4, 4, ay1 - ay0 - 24, ay1 - ay0 - 20),
            )
        )
    return evs, groups


KINDS = {
    "title": kind_title,
    "counter": kind_counter,
    "percent": kind_percent,
    "compare": kind_compare,
    "steps": kind_steps,
}
ITEM_COUNTS = {"title": (1, 1), "counter": (1, 1), "percent": (1, 1), "compare": (2, 2), "steps": (2, 4)}


# ---------- timing, voice ----------


def scene_starts(script: Script, timings: list[WordTiming]) -> list[float]:
    """Scene 1 starts at 0 and holds the hook; scene k starts at its first word.
    The last holds the loop line."""
    counts = [len(script.hook.split()), *(len(s.narration.split()) for s in script.scenes)]
    starts, first = [0.0], counts[0]
    for n in counts[1:-1]:
        first += n
        starts.append(timings[first].start)
    return starts


def voice_for(script: Script, folder: Path, dry: bool) -> tuple[list[WordTiming], float]:
    words = script.narration_words()
    if dry:
        timings = [
            WordTiming(word=w, start=i * FAKE_WORD_S, end=(i + 1) * FAKE_WORD_S) for i, w in enumerate(words)
        ]
        return timings, len(words) * FAKE_WORD_S + 0.5
    from pipeline.voice import align, kokoro  # runner only: torch and stable-ts

    # Read at call time, so setting them here is enough. The voice name is a default argument, so it is
    # passed explicitly.
    kokoro.VOICE_LANG_CODE = VOICE_LANG
    kokoro.VOICE_FILE_SHA256 = {**kokoro.VOICE_FILE_SHA256, f"voices/{VOICE}.pt": VOICE_SHA256}
    voice = folder / "voice.wav"
    kokoro.synthesize(script.narration_text(), voice, ROOT / ".cache/models", voice=VOICE, speed=VOICE_SPEED)
    timings = align.align_words(voice, script.narration_text(), ROOT / ".cache/models")
    with wave.open(str(voice)) as w:
        return timings, w.getnframes() / w.getframerate()


def dark_captions(ass: str, accent: str) -> str:
    """build_ass output with a dark fill, no outline and the accent as the word highlight."""
    dark = f"&H00{DARK_CAPTION[4:6]}{DARK_CAPTION[2:4]}{DARK_CAPTION[0:2]}"
    old_style = f"{WHITE},{WHITE},{BLACK},{BLACK},1,0,0,0,100,100,0,0,1,6,0,5"
    new_style = f"{dark},{dark},{dark},{BLACK},1,0,0,0,100,100,0,0,1,0,0,5"
    assert ass.count(old_style) == 1, "caption style changed upstream"
    return ass.replace(old_style, new_style).replace(f"{HIGHLIGHT}&", ass_colour(accent))


# ---------- build and check ----------


def secs(stamp: str) -> float:
    h, m, s = stamp.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def build_scenes(
    script: Script,
    keys: list[dict],
    windows: list[tuple[float, float]],
    palette: str,
    density: int,
    method: str,
) -> tuple[str, list[Group]]:
    pal = PALETTES[palette]
    lines, groups = [], []
    for i, (scene, key, (a, b)) in enumerate(zip(script.scenes, keys, windows, strict=True)):
        evs, gs = KINDS[key["diagram"]](key["items"], a, b, pal, random.Random(i), PER_GROUP * density)
        evs.append(statement(scene.on_screen_text, a, b, pal))
        for e in evs:  # every event lies inside its scene window, give or take half a frame
            s, t = (secs(x) for x in e.split(",")[1:3])
            assert a - 1 / FPS <= s <= t <= b + 1 / FPS, f"scene {i + 1} event outside {a}..{b}: {e[:80]}"
        lines += evs
        groups += gs
    if method == "frame":
        lines += per_frame_events(groups, pal["accent"])
    elif method == "move":
        lines += move_events(groups, pal["accent"])
    bad = [e[:80] for e in lines if any(ord(ch) < 0x20 for ch in e)]
    assert not bad, f"control characters reach libass: {bad[:3]}"
    return header() + "\n".join(lines) + "\n", groups


def label_fit() -> dict:
    """The widest valid label (24 capitals of the widest letter) fitted into each kind's label box."""
    widest = max("ABCDEFGHIJKLMNOPQRSTUVWXYZ", key=lambda ch: EMS[ch])
    probe = widest * constants.VISUAL_LABEL_MAX_CHARS
    boxes = {
        "title": (120, AREA_W),
        "counter": (LABEL_SIZE, AREA_W),
        "percent": (LABEL_SIZE, AREA_W),
        "compare": (LABEL_SIZE, AREA_W),
        "steps": (LABEL_SIZE, AREA_W - 40),
    }
    caps_mean = sum(EMS[ch] for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ") / 26
    sizes = {k: fit(probe, size, width) for k, (size, width) in boxes.items()}
    typical = {
        k: max(1, min(size, int(width / (caps_mean * constants.VISUAL_LABEL_MAX_CHARS))))
        for k, (size, width) in boxes.items()
    }
    return {
        "em_A": round(EMS["A"], 3),
        "em_caps_mean": round(caps_mean, 3),
        "widest": widest,
        "em_widest": round(EMS[widest], 3),
        "min_px": LABEL_MIN_PX,
        "size_px_widest": sizes,
        "size_px_mean_caps": typical,
        "widest_ok": all(s >= LABEL_MIN_PX for s in sizes.values()),
    }


# ---------- render and evidence ----------


def probe(path: Path) -> dict[str, float]:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration", "-of", "json", str(path)],
        capture_output=True,
        text=True,
        timeout=120,
        check=True,
    ).stdout
    return {s["codec_type"]: float(s["duration"]) for s in json.loads(out)["streams"]}


def grab(video: Path, vf: str, png: Path, log_dir: Path) -> None:
    args = [
        "ffmpeg",
        "-hide_banner",
        "-nostdin",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(video),
        "-vf",
        vf,
        "-frames:v",
        "1",
        str(png),
    ]
    result = subprocess.run(args, capture_output=True, text=True, timeout=600)
    (log_dir / f"{png.stem}.log").write_text(result.stderr, encoding="utf-8")
    if result.returncode:
        raise RuntimeError(f"{png.name}: ffmpeg exited {result.returncode}: {result.stderr[-800:]}")


def tile(frames: list[int], w: int, h: int) -> str:
    picks = "+".join(f"eq(n,{f})" for f in frames)
    return f"select='{picks}',scale={w}:{h},tile={len(frames)}x1"


def evidence(video: Path, tag: str, keys: list[dict], windows: list[tuple[float, float]], out: Path) -> None:
    """One settled frame per scene, 8 frames spread across the first count-up, and 8 consecutive frames of
    particle flow in the first steps scene."""
    logs = out / "logs"
    grab(video, tile([round((b - 0.4) * FPS) for _, b in windows], 270, 480), out / f"{tag}_shots.png", logs)
    kinds = [k["diagram"] for k in keys]
    a, _ = windows[kinds.index("counter")]
    c0 = a + DELAY_S
    grab(
        video,
        tile([round((c0 + COUNT_S * i / 7) * FPS) for i in range(8)], 360, 640),
        out / f"{tag}_strip_counter.png",
        logs,
    )
    a, b = windows[kinds.index("steps")]
    first = round((a + b) / 2 * FPS)
    grab(video, tile(list(range(first, first + 8)), 360, 640), out / f"{tag}_strip_particles.png", logs)


def compose_numpy(
    voice: Path,
    captions: Path,
    scenes: Path,
    out: Path,
    log: Path,
    groups: list[Group],
    pal: dict[str, str],
    voice_s: float,
) -> None:
    """D1n: particles stamped into raw rgb24 frames by numpy, piped to compose's own FFmpeg arguments with the
    lavfi colour source swapped for stdin; the libass layers and captions burn on top."""
    measure = subprocess.run(compose.build_measure_args(voice), capture_output=True, text=True, timeout=600)
    args = compose.build_ffmpeg_args(
        voice, captions, out, ROOT / FONTS_DIR, compose.parse_loudnorm_json(measure.stderr), scenes=scenes
    )
    i = args.index("lavfi") - 1
    args[i : i + 4] = [
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{WIDTH}x{HEIGHT}",
        "-r",
        str(FPS),
        "-i",
        "-",
    ]
    bg = np.empty((HEIGHT, WIDTH, 3), np.uint8)
    bg[:] = [int(pal["bg"][k : k + 2], 16) for k in (0, 2, 4)]
    accent = np.array([int(pal["accent"][k : k + 2], 16) for k in (0, 2, 4)], np.uint8)
    yy, xx = np.mgrid[-RADIUS : RADIUS + 1, -RADIUS : RADIUS + 1]
    disc = xx * xx + yy * yy <= RADIUS * RADIUS
    # Unbuffered, so closing stdin after FFmpeg has stopped reading has nothing left to flush.
    with log.open("ab") as err, subprocess.Popen(args, stdin=subprocess.PIPE, stderr=err, bufsize=0) as proc:
        assert proc.stdin
        try:
            for k in range(math.ceil(voice_s * FPS) + 1):
                frame = bg.copy()
                for g in groups:
                    if g.start <= k / FPS < g.end:
                        for x, y in positions(g, k / FPS):
                            cx, cy = round(x), round(y)
                            frame[cy - RADIUS : cy + RADIUS + 1, cx - RADIUS : cx + RADIUS + 1][disc] = accent
                proc.stdin.write(frame.tobytes())
        except BrokenPipeError:
            pass  # -shortest: FFmpeg stops reading once the voice ends; its exit code is checked below
        proc.stdin.close()
        code = proc.wait(timeout=constants.COMPOSE_TIMEOUT_S)
    if code:
        raise RuntimeError(f"D1n ffmpeg exited {code}, see {log.name}")


def render_variant(v: tuple, ctx: dict, out: Path, dry: bool) -> dict:
    tag, palette, captions, density, method = v
    pal = PALETTES[palette]
    ass, groups = build_scenes(ctx["script"], ctx["keys"], ctx["windows"], palette, density, method)
    scenes = out / f"scenes_{tag}.ass"
    scenes.write_text(ass, encoding="utf-8")
    caption_text = ctx["captions"] if captions == "current" else dark_captions(ctx["captions"], pal["accent"])
    caption_file = out / f"captions_{tag}.ass"
    caption_file.write_text(caption_text, encoding="utf-8")
    record: dict = {
        "tag": tag,
        "palette": palette,
        "captions": captions,
        "density": density,
        "method": method,
        "events": ass.count("\nDialogue:"),
        "particles_per_scene_group": PER_GROUP * density,
        "scenes_ass_kb": round(len(ass.encode()) / 1024),
    }
    if dry:
        return record
    video, log = out / f"{tag}.mp4", out / "logs" / f"{tag}.log"
    constants.BACKGROUND_COLOR = f"0x{pal['bg']}"  # compose reads it at call time
    started = time.perf_counter()
    try:
        if method == "numpy":
            compose_numpy(ctx["voice"], caption_file, scenes, video, log, groups, pal, ctx["voice_s"])
        else:
            compose.compose(ctx["voice"], caption_file, video, ROOT / FONTS_DIR, log, scenes=scenes)
    except compose.ComposeError as exc:  # over the timeout is a measurement, not a spike failure
        return {
            **record,
            "compose_error": str(exc)[-600:],
            "compose_s": round(time.perf_counter() - started, 1),
        }
    seconds = round(time.perf_counter() - started, 2)
    streams = probe(video)
    record.update(
        compose_s=seconds,
        budget_share=round(seconds / RENDER_BUDGET_S, 3),
        mp4_mb=round(video.stat().st_size / 1e6, 2),
        video_s=streams.get("video"),
        audio_s=streams.get("audio"),
        sync_ok=abs(streams.get("video", 0) - ctx["voice_s"]) <= 2 / FPS
        and abs(streams.get("audio", 0) - ctx["voice_s"]) <= 2 / FPS,
    )
    try:
        evidence(video, tag, ctx["keys"], ctx["windows"], out)
    except (RuntimeError, OSError, subprocess.SubprocessError) as exc:  # keep the cost numbers
        record["evidence_error"] = str(exc)[-800:]
    return record


def main(argv: list[str]) -> int:
    out, dry = Path(argv[0]), "--dry" in argv
    (out / "logs").mkdir(parents=True, exist_ok=True)
    demo = json.loads((HERE / "demo.json").read_text(encoding="utf-8"))
    script = Script.model_validate_json((ROOT / demo["script"]).read_text(encoding="utf-8"))
    keys = demo["scenes"]
    assert len(keys) == len(script.scenes), "one diagram key per scene"
    for key in keys:
        lo, hi = ITEM_COUNTS[key["diagram"]]
        assert lo <= len(key["items"]) <= hi, f"{key['diagram']} takes {lo} to {hi} items"
        assert all(len(i["label"]) <= constants.VISUAL_LABEL_MAX_CHARS for i in key["items"]), key
    fit_report = label_fit()
    # lessons.md 2026-11-26 measured a 0.735 em capital mean with Pillow; a parse error would not land there.
    assert abs(fit_report["em_caps_mean"] - 0.735) < 0.005, f"font parse off: {fit_report}"
    timings, voice_s = voice_for(script, out, dry)
    starts = scene_starts(script, timings)
    windows = list(zip(starts, [*starts[1:], voice_s], strict=True))
    ctx = {
        "script": script,
        "keys": keys,
        "windows": windows,
        "voice": out / "voice.wav",
        "voice_s": voice_s,
        "captions": build_ass(timings),
    }
    summary: dict = {
        "budget_s": RENDER_BUDGET_S,
        "voice": VOICE,
        "speed": VOICE_SPEED,
        "voice_s": round(voice_s, 3),
        "dry": dry,
        "label_fit": fit_report,
        "scene_windows": [
            [round(a, 2), round(b, 2), k["diagram"]] for (a, b), k in zip(windows, keys, strict=True)
        ],
        "variants": [],
    }
    failed = False
    todo = list(VARIANTS)
    while todo:
        v = todo.pop(0)
        try:
            record = render_variant(v, ctx, out, dry)
        except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
            failed, record = True, {"tag": v[0], "error": str(exc)[-1500:]}
        failed = failed or "evidence_error" in record
        summary["variants"].append(record)
        if v[0] == "D1p":
            took = record.get("compose_s")
            run_n = dry or took is None or took > RENDER_BUDGET_S / 2
            summary["d1n"] = {"ran": run_n, "d1p_compose_s": took, "threshold_s": RENDER_BUDGET_S / 2}
            if run_n:
                todo.append(D1N)
        (out / "results.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
        print(
            record["tag"],
            record.get("compose_s", "-"),
            record.get("budget_share", "-"),
            record.get("events"),
            record.get("sync_ok", "-"),
            record.get("error", "")[:200],
            flush=True,
        )
    print("label_fit", fit_report)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

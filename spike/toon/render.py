"""Throwaway p3d-toon-spike (never merged): Funcheta-style line art driven by a per-scene spec of fixed
primitives, computed per frame in Python as libass vector events in one scenes.ass and burned by the
production compose() on a solid background with the captions. Grown from the p3c-diagram-spike renderer
(sha a19b0b0f092aafcbd3067468b1df2b1600815e51: frame spans, the frame method, dark captions, results.json).

Usage: python -m spike.toon.render OUT_DIR [--dry]
--dry uses fake word timings and runs every check with no FFmpeg, Kokoro or alignment.

Videos: T1 paint-demo with current captions, T1d the same with dark captions, T2 sample-65s with dark
captions. All in the D1 palette. A spec (spike/toon/<id>.spec.json, shaped by spec.schema.json) picks
words from fixed sets; this file owns every coordinate. Shots are static: motion is the subjects,
particles, trails, rings, fills and counters, and shots change only by a cut.
"""

import json
import math
import random
import re
import subprocess
import sys
import time
import zlib
from collections.abc import Callable
from pathlib import Path

import numpy as np

from pipeline import constants
from pipeline.constants import FONTS_DIR, FPS, HEIGHT, RENDER_BUDGET_S, WIDTH
from pipeline.render import compose
from pipeline.render.captions_ass import BLACK, HIGHLIGHT, WHITE, build_ass, escape_ass_text
from pipeline.schema import Script, WordTiming
from pipeline.visuals import diagram, overlays
from pipeline.visuals.ass_kit import CARD_STYLE, ass_colour, dialogue, header

HERE = Path(__file__).parent
ROOT = HERE.parent.parent
SCHEMA = json.loads((HERE / "spec.schema.json").read_text(encoding="utf-8"))
FREEZE_FILE = HERE / "freeze.sha"
FAKE_WORD_S = 0.42

PAL = {"bg": "F4F1EA", "line": "1A1A1A", "accent": "E8501E"}  # D1
DARK_CAPTION = "1A1A1A"
# tag, spec file, captions
VIDEOS = [
    ("T1", "paint-demo.spec.json", "current"),
    ("T1d", "paint-demo.spec.json", "dark"),
    ("T2", "sample-65s.spec.json", "dark"),
]

ART = (0, 470, 1080, 930)  # left, top, right, bottom: under the statement zone, over the counter
CLIP = f"\\clip({ART[0]},{ART[1]},{ART[2]},{ART[3]})"
CX = (constants.SAFE_LEFT_PX + constants.SAFE_RIGHT_PX) / 2
XL, XR = 84, 888  # subjects stay inside the safe zone
HY = 690  # horizon in the side view
BANDS = {"sky": (510, 610), "surface": (HY, HY), "ground": (725, 905)}
ZONE = {"sun": "sky", "cloud": "sky", "ship": "surface", "ice_panel": "surface"}
FOCUS = (CX, 700)  # where a close shot puts its subject
ZOOM = 1.8
SECOND_SHOT = {"wide": "close", "close": "wide", "top": "wide"}
CUT_S = 6.0
LINE_PX, BODY_BORDER = 3, 3
DETAIL_MIN_PX = 60  # instances smaller than this skip their inner lines
SLIDE_PX_S = 35
TRAIL_EVERY = 5  # frames between trail points
COUNTER_Y, COUNTER_SIZE, DELAY_S = 978, 84, 0.4
COUNTER_LABEL_Y, COUNTER_LABEL_SIZE = 1028, 40
STRIP_N, STRIP_GAP_S = 8, 0.25
ACCENT_TOL = 90  # summed RGB distance that still counts as accent after yuv420p
# Layers, back to front; text is ASS_LAYER_CARD.
L_GROUND, L_GRID, L_TRAIL, L_RING, L_BODY, L_ACC, L_DETAIL, L_PART = 1, 2, 3, 4, 5, 6, 7, 8
TEXT_LAYER = constants.ASS_LAYER_CARD

Pt = tuple[float, float]


# ---------- path helpers ----------


def fmt(p: Pt) -> str:
    return f"{p[0]:.0f} {p[1]:.0f}"


def poly(pts: list[Pt]) -> str:
    return f"m {fmt(pts[0])} l " + " ".join(fmt(p) for p in pts[1:]) + " "


def smooth(pts: list[Pt]) -> str:
    """Closed Catmull-Rom curve through `pts` as cubic beziers."""
    n, out = len(pts), f"m {fmt(pts[0])} "
    for i in range(n):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        out += f"b {fmt(c1)} {fmt(c2)} {fmt(p2)} "
    return out


def circle_pts(cx: float, cy: float, rx: float, ry: float | None = None, n: int = 10) -> list[Pt]:
    ry = rx if ry is None else ry
    return [
        (cx + rx * math.cos(2 * math.pi * k / n), cy + ry * math.sin(2 * math.pi * k / n)) for k in range(n)
    ]


def stroke(pts: list[Pt], w: float) -> str:
    """An open polyline of width `w` as one quad per segment."""
    out = ""
    for (x0, y0), (x1, y1) in zip(pts, pts[1:], strict=False):
        d = math.hypot(x1 - x0, y1 - y0) or 1.0
        nx, ny = -(y1 - y0) / d * w / 2, (x1 - x0) / d * w / 2
        out += poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)])
    return out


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
    """A drawing in absolute frame coordinates, clipped to the art area."""
    edge = f"\\3c{ass_colour(line)}\\bord{bord:g}" if line else "\\bord0"
    block = f"{{\\an7\\pos(0,0)\\1c{ass_colour(fill)}\\1a&H{alpha}&{edge}\\shad0{CLIP}{tags}\\p1}}"
    return dialogue(start, end, layer, f"{block}{path}{{\\p0}}")


def outline(start: float, end: float, layer: int, path: str, rgb: str, px: float) -> str:
    """Only the outline of `path`: clear fill, `px` border."""
    return shape(start, end, layer, path, PAL["bg"], rgb, px, alpha="FF")


def frame_spans(t0: float, t1: float) -> list[tuple[float, float, float]]:
    """(frame time, event start, event end) for each frame shown in [t0, t1), each event centred on its
    frame so centisecond rounding never shows a frame twice or skips one."""
    first, last = math.ceil(t0 * FPS - 1e-9), math.ceil(t1 * FPS - 1e-9)
    return [(k / FPS, max(t0, (k - 0.5) / FPS), min(t1, (k + 0.5) / FPS)) for k in range(first, last)]


# ---------- glyphs: local units, origin at the bottom centre, about 100 units tall ----------

Body = tuple[str, list[Pt]]  # ("s" smooth | "p" polygon, points)


def _g_rock() -> tuple[list[Body], list[list[Pt]]]:
    body = [("s", [(-50, 0), (-48, -24), (-28, -44), (2, -50), (30, -42), (48, -22), (50, 0)])]
    return body, [[(-26, -30), (-8, -37)], [(10, -18), (28, -25)]]


def _g_ice_panel() -> tuple[list[Body], list[list[Pt]]]:
    return [("p", [(-60, 0), (-48, -16), (52, -16), (62, 0)])], [[(-8, -16), (-2, -8), (-10, 0)]]


def _g_wave_source() -> tuple[list[Body], list[list[Pt]]]:
    return [("s", circle_pts(0, -30, 20, 26, 8))], [[(0, -56), (0, -110)], [(-12, -30), (12, -30)]]


def _g_person() -> tuple[list[Body], list[list[Pt]]]:
    body = [("s", circle_pts(0, -90, 12, 12, 8)), ("p", [(-15, -76), (15, -76), (12, -36), (-12, -36)])]
    limbs = [[(-6, -36), (-11, 0)], [(6, -36), (11, 0)], [(-15, -72), (-26, -46)], [(15, -72), (26, -46)]]
    return body, limbs


def _g_building() -> tuple[list[Body], list[list[Pt]]]:
    windows = [[(-26, y), (-10, y)] for y in (-76, -56, -36)] + [[(10, y), (26, y)] for y in (-76, -56, -36)]
    return [("p", [(-42, 0), (-42, -96), (42, -96), (42, 0)])], windows + [
        [(-8, 0), (-8, -18), (8, -18), (8, 0)]
    ]


def _g_ship() -> tuple[list[Body], list[list[Pt]]]:
    hull = ("p", [(-64, -20), (64, -20), (48, 4), (-48, 4)])
    cabin = ("p", [(-24, -20), (-24, -42), (14, -42), (14, -20)])
    return [hull, cabin], [[(30, -20), (30, -70)], [(30, -70), (-40, -22)], [(-16, -32), (6, -32)]]


def _g_drop() -> tuple[list[Body], list[list[Pt]]]:
    return [("s", [(0, -64), (14, -28), (13, -9), (0, 0), (-13, -9), (-14, -28)])], []


def _g_gear() -> tuple[list[Body], list[list[Pt]]]:
    pts = []
    for k in range(16):
        r = 46 if k % 2 == 0 else 36
        for d in (-0.12, 0.12):
            a = 2 * math.pi * k / 16 + d
            pts.append((r * math.cos(a), -48 + r * math.sin(a)))
    hub = circle_pts(0, -48, 12, 12, 10)
    return [("p", pts)], [hub + [hub[0]]]


def _g_sun() -> tuple[list[Body], list[list[Pt]]]:
    rays = [
        [(36 * math.cos(a), -50 + 36 * math.sin(a)), (50 * math.cos(a), -50 + 50 * math.sin(a))]
        for a in (2 * math.pi * k / 10 for k in range(10))
    ]
    return [("s", circle_pts(0, -50, 26, 26, 8))], rays


def _g_cloud() -> tuple[list[Body], list[list[Pt]]]:
    return [
        ("s", [(-60, 0), (-62, -20), (-38, -34), (-18, -52), (12, -50), (30, -34), (56, -30), (62, 0)])
    ], []


def _g_blob() -> tuple[list[Body], list[list[Pt]]]:
    return [("s", [(-44, 0), (-50, -30), (-24, -56), (8, -50), (40, -58), (50, -26), (38, 0)])], []


def _g_box() -> tuple[list[Body], list[list[Pt]]]:
    return [("p", [(-40, 0), (-40, -80), (40, -80), (40, 0)])], [[(-40, -62), (40, -62)]]


def _g_dot() -> tuple[list[Body], list[list[Pt]]]:
    return [("s", circle_pts(0, -14, 14, 14, 8))], []


GLYPHS: dict[str, Callable[[], tuple[list[Body], list[list[Pt]]]]] = {
    "rock": _g_rock,
    "ice_panel": _g_ice_panel,
    "wave_source": _g_wave_source,
    "person": _g_person,
    "building": _g_building,
    "ship": _g_ship,
    "drop": _g_drop,
    "gear": _g_gear,
    "sun": _g_sun,
    "cloud": _g_cloud,
    "blob": _g_blob,
    "box": _g_box,
    "dot": _g_dot,
}


def place(pts: list[Pt], x: float, y: float, s: float) -> list[Pt]:
    return [(x + px * s, y + py * s) for px, py in pts]


def glyph_paths(name: str, x: float, y: float, s: float, details: bool) -> tuple[str, str]:
    """(body path, inner-line path) of glyph `name` with its origin at (x, y), scaled by s/100 units."""
    bodies, lines = GLYPHS.get(name, _g_blob)()
    k = s / 100
    body = "".join((smooth if kind == "s" else poly)(place(pts, x, y, k)) for kind, pts in bodies)
    inner = "".join(stroke(place(pl, x, y, k), LINE_PX) for pl in lines) if details else ""
    return body, inner


# ---------- spec ----------

_TYPES = {"object": dict, "array": list, "string": str, "integer": int, "boolean": bool}


def check_schema(node: object, schema: dict, where: str = "spec") -> None:
    """The writer schema's keywords only: type, enum, properties, required, items, maxItems."""
    kind = _TYPES[schema["type"]]
    ok = isinstance(node, kind) and not (kind is int and isinstance(node, bool))
    assert ok, f"{where}: not {schema['type']}"
    if "enum" in schema:
        assert node in schema["enum"], f"{where}: {node!r} not in {schema['enum']}"
    if isinstance(node, dict):
        props = schema["properties"]
        assert set(node) <= set(props), f"{where}: unknown keys {set(node) - set(props)}"
        assert set(schema.get("required", [])) <= set(node), f"{where}: missing {schema['required']}"
        for key, value in node.items():
            check_schema(value, props[key], f"{where}.{key}")
    if isinstance(node, list):
        assert len(node) <= schema.get("maxItems", len(node)), f"{where}: too many items"
        for i, item in enumerate(node):
            check_schema(item, schema["items"], f"{where}[{i}]")


SCENE_SCHEMA = SCHEMA["properties"]["scenes"]["items"]
ENUMS = {k: v["enum"] for k, v in SCENE_SCHEMA["properties"].items() if "enum" in v}
ACTOR_ENUMS = {
    k: v["enum"]
    for k, v in SCENE_SCHEMA["properties"]["actors"]["items"]["properties"].items()
    if "enum" in v
}


def check_ranges(scene: dict, where: str) -> None:
    for a in scene["actors"]:
        assert 1 <= a["count"] <= 60, f"{where}: count {a['count']} outside 1..60"
    rows, cols, fill = scene.get("grid_rows", 0), scene.get("grid_cols", 0), scene.get("grid_fill", 0)
    assert (rows > 0) == (cols > 0) == (fill > 0), f"{where}: grid needs rows, cols and fill"
    assert rows * cols <= 100 and fill <= rows * cols, f"{where}: grid {rows}x{cols} fill {fill}"
    has = scene["counter_kind"] != "none"
    assert has == bool(scene.get("counter_value")), f"{where}: counter kind and value disagree"


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9']+", text.lower().replace(",", "")))


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", text.replace(",", "")))


def check_cited(scene: dict, cited: str, where: str) -> None:
    """Counter values, labels and grid fills use only numbers and words the scene cites."""
    shown = f"{scene.get('counter_value', '')} {scene.get('counter_label', '')}"
    numbers = _numbers(shown) | ({str(scene["grid_fill"])} if scene.get("grid_fill") else set())
    assert numbers <= _numbers(cited), f"{where}: uncited numbers {numbers - _numbers(cited)}"
    words = _words(scene.get("counter_label", ""))
    assert words <= _words(cited), f"{where}: uncited words {words - _words(cited)}"


def load_spec(name: str) -> tuple[dict, Script]:
    text = (HERE / name).read_text(encoding="utf-8")
    spec = json.loads(text)
    check_schema(spec, SCHEMA)
    script = Script.model_validate_json((ROOT / spec["script"]).read_text(encoding="utf-8"))
    assert len(spec["scenes"]) == len(script.scenes), f"{name}: one spec scene per script scene"
    for i, (s, sc) in enumerate(zip(spec["scenes"], script.scenes, strict=True)):
        check_ranges(s, f"{name} scene {i + 1}")
        cited = f"{sc.narration} {sc.on_screen_text}" + (f" {script.hook}" if i == 0 else "")
        check_cited(s, cited, f"{name} scene {i + 1}")
    return spec, script


# ---------- layout and motion ----------


class Inst:
    """One drawn subject: its resting spot in the side view, size in px and motion phase."""

    def __init__(self, glyph: str, x: float, y: float, size: float, phase: float, angle: float) -> None:
        self.glyph, self.x, self.y, self.size, self.phase, self.angle = glyph, x, y, size, phase, angle


def layout(actors: list[dict], rng: random.Random) -> list[list[Inst]]:
    """Instances per actor: groups that share a zone split its width; many instances form a jittered grid."""
    zones = [ZONE.get(a["glyph"], "ground") for a in actors]
    out = []
    for k, (actor, zone) in enumerate(zip(actors, zones, strict=True)):
        peers = [i for i, z in enumerate(zones) if z == zone]
        width = (XR - XL) / len(peers)
        x0 = XL + peers.index(k) * width
        y0, y1 = BANDS[zone]
        n = actor["count"]
        base = 220 if n == 1 else 150 if n <= 3 else 90
        size = min(base, 0.8 * math.sqrt(width * max(y1 - y0, 60) / n)) if n > 3 else base
        cols = max(1, min(n, round(math.sqrt(n * width / max(y1 - y0, 1))))) if y1 > y0 else n
        rows = math.ceil(n / cols)
        group = []
        for i in range(n):
            r, c = divmod(i, cols)
            jx = rng.uniform(-0.3, 0.3) if n > 3 else 0.0
            jy = rng.uniform(-0.3, 0.3) if n > 3 and rows > 1 else 0.0
            x = x0 + width * (c + 0.5 + jx) / cols
            y = (
                y0
                + (y1 - y0) * ((r + 0.5 + jy) / rows if y1 > y0 else 0)
                + (size * 0.12 if zone == "surface" else 0)
            )
            depth = 0.75 + 0.25 * (y - y0) / (y1 - y0) if y1 > y0 else 1.0
            group.append(Inst(actor["glyph"], x, y, size * depth, rng.random(), rng.uniform(-0.6, 0.6)))
        out.append(sorted(group, key=lambda g: g.y))
    return out


def offset(motion: str, inst: Inst, t: float, dur: float) -> tuple[float, float, float]:
    """(dx, dy, scale factor) of an instance `t` s into its scene, in side-view px."""
    ph, s = inst.phase, inst.size
    if motion == "drift":
        return (
            0.25 * s * math.sin(2 * math.pi * (t / 4 + ph)),
            0.05 * s * math.sin(2 * math.pi * (t / 2.7 + ph)),
            1,
        )
    if motion == "slide":
        d = SLIDE_PX_S * (t - dur / 2)
        return d * math.cos(inst.angle), 0.3 * d * math.sin(inst.angle), 1
    if motion in ("fall", "rise"):
        u = (t / 1.6 + ph) % 1
        height = inst.y - ART[1] - 20
        return (
            6 * math.sin(2 * math.pi * (t + ph)),
            -(1 - u * u) * height if motion == "fall" else -u * height,
            1,
        )
    if motion == "pulse":
        return 0, 0, 1 + 0.12 * math.sin(2 * math.pi * (t / 1.2 + ph))
    if motion == "shake":
        return 5 * math.sin(2 * math.pi * (13 * t + ph)), 3 * math.sin(2 * math.pi * (17 * t + ph)), 1
    return 0, 0, 1  # still, spread (spread draws rings instead)


def view(shot: str, focus: Pt) -> Callable[[float, float], Pt]:
    """Side-view point to screen point for a static shot."""
    if shot == "close":
        return lambda x, y: (FOCUS[0] + (x - focus[0]) * ZOOM, FOCUS[1] + (y - focus[1]) * ZOOM)
    if shot == "top":
        y0, y1 = BANDS["sky"][0], BANDS["ground"][1]
        return lambda x, y: (x, ART[1] + 40 + (y - y0) / (y1 - y0) * (ART[3] - ART[1] - 80))
    return lambda x, y: (x, y)


def zoom_of(shot: str) -> float:
    return ZOOM if shot == "close" else 1.0


# ---------- ground ----------


def ground_path(ground: str, shot: str, rng: random.Random, tf: Callable[[float, float], Pt]) -> str:
    """Backdrop lines for one static shot."""
    w = LINE_PX * zoom_of(shot)
    if shot == "top":
        top, bottom = ART[1] + 20, ART[3] - 20
        if ground == "water":
            return "".join(
                stroke([(x, y + 8 * math.sin(x / 40)) for x in range(-20, 1110, 30)], w)
                for y in range(top, bottom, 70)
            )
        if ground in ("flat", "cracked", "ice"):
            n = {"flat": 40, "cracked": 30, "ice": 18}[ground]
            out = ""
            for _ in range(n):
                x, y = rng.uniform(0, WIDTH), rng.uniform(top, bottom)
                if ground == "flat":
                    out += stroke([(x, y), (x + 24, y)], w)
                else:
                    pts = [(x, y)]
                    for _ in range(3):
                        pts.append((pts[-1][0] + rng.uniform(-70, 70), pts[-1][1] + rng.uniform(-50, 50)))
                    out += stroke(pts, w)
            return out
        return ""
    if ground == "none":
        return ""
    if ground == "sky":
        return stroke([tf(-200, 900), tf(1280, 900)], w)
    if ground == "water":
        out = stroke([tf(x, HY + 6 * math.sin(x / 35)) for x in range(-200, 1300, 25)], w)
        for y in (760, 830, 890):
            x0 = rng.uniform(0, 400)
            out += stroke([tf(x, y + 5 * math.sin(x / 30)) for x in range(int(x0), int(x0) + 500, 25)], w)
        return out
    out = stroke([tf(-200, HY), tf(1280, HY)], w)
    if ground == "ice":
        out += stroke([tf(-200, HY + 16), tf(1280, HY + 16)], w)
        out += "".join(stroke([tf(x, HY), tf(x + 10, HY + 16)], w) for x in range(40, 1080, 140))
    elif ground == "flat":
        out += "".join(
            stroke([tf(x, y), tf(x + 30, y)], w)
            for x, y in ((rng.uniform(0, 1000), rng.uniform(730, 910)) for _ in range(8))
        )
    elif ground == "cracked":
        for _ in range(16):
            x, y = rng.uniform(-50, 1100), rng.uniform(HY + 20, 920)
            pts = [(x, y)]
            for _ in range(3):
                pts.append((pts[-1][0] + rng.uniform(-90, 90), pts[-1][1] + rng.uniform(-10, 16)))
            out += stroke([tf(*p) for p in pts], w)
    return out


# ---------- particles (screen space) ----------

PARTICLE_ACCENT = {"splash", "bubbles"}
PARTICLE_OUTLINE = {"ripples", "bubbles"}  # rings, not discs


def particle_maker(kind: str, rng: random.Random, anchor: Pt) -> Callable[[float], str]:
    """A function from scene time to one path holding every particle of `kind` at that time."""
    top, bottom = ART[1], ART[3]
    if kind == "wind":
        ps = [
            (rng.uniform(0, 1300), rng.uniform(top + 20, bottom - 20), rng.uniform(380, 620))
            for _ in range(18)
        ]
        return lambda t: "".join(
            stroke([((x + v * t) % 1300 - 110, y), ((x + v * t) % 1300 - 50, y)], 3) for x, y, v in ps
        )
    if kind in ("snow", "dust"):
        fall = 70 if kind == "snow" else -12
        side = 18 if kind == "snow" else 70
        r = 5 if kind == "snow" else 3
        ps = [(rng.uniform(0, WIDTH), rng.uniform(top, bottom), rng.random()) for _ in range(55)]
        span = bottom - top
        return lambda t: "".join(
            smooth(
                circle_pts(
                    (x + side * t + 12 * math.sin(3 * t + 6 * ph)) % WIDTH,
                    top + (y - top + fall * t) % span,
                    r,
                    r,
                    6,
                )
            )
            for x, y, ph in ps
        )
    if kind == "bubbles":
        ps = [(rng.uniform(XL, XR), rng.random(), rng.uniform(5, 10)) for _ in range(28)]
        span = bottom - top
        return lambda t: "".join(
            smooth(
                circle_pts(x + 8 * math.sin(4 * t + 9 * ph), bottom - ((ph * span + 90 * t) % span), r, r, 6)
            )
            for x, ph, r in ps
        )
    if kind == "splash":
        ps = [(rng.uniform(-1, 1), rng.uniform(260, 420), rng.random()) for _ in range(36)]

        def splash(t: float) -> str:
            out = ""
            for d, v, ph in ps:
                u = ((t / 1.2) + ph) % 1 * 1.2
                x, y = anchor[0] + d * 160 * u, anchor[1] - v * u + 0.5 * 900 * u * u
                if y <= anchor[1] + 10:
                    out += smooth(circle_pts(x, y, 5, 5, 6))
            return out

        return splash
    if kind == "ripples":
        spots = [
            (rng.uniform(XL + 80, XR - 80), rng.uniform(HY + 40, bottom - 40), rng.random()) for _ in range(4)
        ]

        def ripples(t: float) -> str:
            out = ""
            for x, y, ph in spots:
                for k in range(3):
                    u = (t / 2.4 + ph + k / 3) % 1
                    out += smooth(circle_pts(x, y, 20 + 110 * u, (20 + 110 * u) * 0.3, 12))
            return out

        return ripples
    return lambda t: ""


# ---------- scenes ----------


def segments(a: float, b: float, shot: str) -> list[tuple[float, float, str]]:
    if b - a > CUT_S:
        m = (a + b) / 2
        return [(a, m, shot), (m, b, SECOND_SHOT[shot])]
    return [(a, b, shot)]


def statement(text_: str, a: float, b: float) -> list[str]:
    """diagram.statement_events, recoloured from the D3 palette to D1."""
    old_text, old_acc = ass_colour(constants.DIAGRAM_TEXT_RGB), ass_colour(constants.DIAGRAM_ACCENT_RGB)
    evs = diagram.statement_events(text_, a, b)
    joined = "\n".join(evs)
    assert not evs or (old_text in joined and old_acc in joined), "statement colours changed upstream"
    return [
        e.replace(old_text, ass_colour(PAL["line"])).replace(old_acc, ass_colour(PAL["accent"])) for e in evs
    ]


def counter_events(scene: dict, a: float, b: float) -> list[str]:
    if scene["counter_kind"] == "none":
        return []
    palette = overlays.Palette(PAL["accent"], PAL["line"], PAL["bg"])
    evs = overlays.count_up_events(
        scene["counter_kind"],
        scene["counter_value"],
        a + DELAY_S,
        b,
        pos=(CX, COUNTER_Y),
        font_size=COUNTER_SIZE,
        palette=palette,
    )
    label = scene.get("counter_label", "")
    if label:
        size = diagram._fit([label], COUNTER_LABEL_SIZE, XR - XL)
        assert size >= constants.DIAGRAM_LABEL_MIN_PX, f"label too small: {label} at {size}px"
        block = f"{{\\an5\\q2\\pos({CX:g},{COUNTER_LABEL_Y})\\fs{size}\\1c{ass_colour(PAL['line'])}\\bord0\\shad0}}"
        evs.append(dialogue(a, b, TEXT_LAYER, block + escape_ass_text(label.upper()), CARD_STYLE))
    return evs


def grid_events(scene: dict, a: float, b: float, rng: random.Random) -> list[str]:
    """rows x cols cells, each with the first actor's glyph; `fill` cells light up in the accent over time."""
    rows, cols, fill = scene["grid_rows"], scene["grid_cols"], scene["grid_fill"]
    glyph = scene["actors"][0]["glyph"] if scene["actors"] else "box"
    pitch = min((XR - XL) / cols, (ART[3] - ART[1] - 40) / rows)
    cell = pitch * 0.86
    gx, gy = CX - pitch * cols / 2, (ART[1] + ART[3]) / 2 - pitch * rows / 2
    cells = [(gx + (k % cols) * pitch, gy + (k // cols) * pitch) for k in range(rows * cols)]
    frames = "".join(poly([(x, y), (x + cell, y), (x + cell, y + cell), (x, y + cell)]) for x, y in cells)
    icons = [glyph_paths(glyph, x + cell / 2, y + cell * 0.82, cell * 0.62, False)[0] for x, y in cells]
    evs = [
        outline(a, b, L_GRID, frames, PAL["line"], 2),
        shape(a, b, L_BODY, "".join(icons), PAL["bg"], PAL["line"], 2),
    ]
    order = rng.sample(range(len(cells)), fill)
    span = max(0.5, (b - a - DELAY_S) * 0.7)
    for i, k in enumerate(order):
        t = a + DELAY_S + span * i / max(fill, 1)
        evs.append(shape(t, b, L_ACC, icons[k], PAL["accent"], PAL["line"], 2, tags="\\fad(80,0)"))
    return evs


def actor_events(scene: dict, a: float, b: float, rng: random.Random) -> list[str]:
    """Per frame: trails, rings, plain bodies, accent bodies, inner lines and particles, one event each."""
    groups = layout(scene["actors"], rng)
    lead = next((k for k, x in enumerate(scene["actors"]) if x["accent"]), 0)
    first = groups[lead][0] if groups and groups[lead] else None
    focus = (first.x, first.y - first.size / 2) if first else FOCUS
    make_particles = particle_maker(scene["particles"], rng, focus)
    part_rgb = PAL["accent"] if scene["particles"] in PARTICLE_ACCENT else PAL["line"]
    dur, evs = b - a, []
    for s0, s1, shot in segments(a, b, scene["shot"]):
        tf, z = view(shot, focus), zoom_of(shot)
        ground = ground_path(scene["ground"], shot, random.Random(ENUMS["ground"].index(scene["ground"])), tf)
        if ground:
            evs.append(shape(s0, s1, L_GROUND, ground, PAL["line"]))
        for t, t0, t1 in frame_spans(s0, s1):
            local = t - a
            paths = {L_TRAIL: "", L_RING: "", L_BODY: "", L_ACC: "", L_DETAIL: ""}
            ring_acc = ""
            for actor, group in zip(scene["actors"], groups, strict=True):
                motion = actor["motion"]
                for inst in group:
                    if shot == "top" and ZONE.get(inst.glyph) == "sky":
                        continue
                    dx, dy, k = offset(motion, inst, local, dur)
                    if shot == "top" and motion == "slide":
                        dy = dx * math.tan(inst.angle)
                    x, y = tf(inst.x + dx, inst.y + dy)
                    size = inst.size * k * z * (0.7 if shot == "top" else 1)
                    if shot == "top":
                        body, inner = smooth(circle_pts(x, y, size * 0.45, size * 0.32, 10)), ""
                    else:
                        body, inner = glyph_paths(inst.glyph, x, y, size, size >= DETAIL_MIN_PX)
                    paths[L_ACC if actor["accent"] else L_BODY] += body
                    paths[L_DETAIL] += inner
                    if actor["trail"] and motion == "slide":
                        steps = [
                            local * j / max(1, int(local * FPS / TRAIL_EVERY))
                            for j in range(int(local * FPS / TRAIL_EVERY) + 1)
                        ]
                        pts = []
                        for u in steps + [local]:
                            ddx, ddy, _ = offset(motion, inst, u, dur)
                            if shot == "top":
                                ddy = ddx * math.tan(inst.angle)
                            pts.append(tf(inst.x + ddx, inst.y + ddy))
                        if len(pts) > 1:
                            paths[L_TRAIL] += stroke(pts, max(3.0, size * 0.08))
                    if motion == "spread":
                        rings = ""
                        for j in range(3):
                            u = (local / 1.8 + inst.phase + j / 3) % 1
                            r = (0.3 + 1.6 * u) * size
                            rings += smooth(circle_pts(x, y - size * 0.3, r, r, 16))
                        if actor["accent"]:
                            ring_acc += rings
                        else:
                            paths[L_RING] += rings
            trail_rgb = (
                PAL["accent"] if any(x["accent"] and x["trail"] for x in scene["actors"]) else PAL["line"]
            )
            if paths[L_TRAIL]:
                evs.append(shape(t0, t1, L_TRAIL, paths[L_TRAIL], trail_rgb))
            if paths[L_RING]:
                evs.append(outline(t0, t1, L_RING, paths[L_RING], PAL["line"], LINE_PX))
            if ring_acc:
                evs.append(outline(t0, t1, L_RING, ring_acc, PAL["accent"], LINE_PX + 1))
            if paths[L_BODY]:
                evs.append(shape(t0, t1, L_BODY, paths[L_BODY], PAL["bg"], PAL["line"], BODY_BORDER))
            if paths[L_ACC]:
                evs.append(shape(t0, t1, L_ACC, paths[L_ACC], PAL["accent"], PAL["line"], BODY_BORDER))
            if paths[L_DETAIL]:
                evs.append(shape(t0, t1, L_DETAIL, paths[L_DETAIL], PAL["line"]))
            dots = make_particles(local)
            if dots and scene["particles"] in PARTICLE_OUTLINE:
                layer = L_RING if scene["particles"] == "ripples" else L_PART  # ripples lie under subjects
                evs.append(outline(t0, t1, layer, dots, part_rgb, LINE_PX))
            elif dots:
                evs.append(shape(t0, t1, L_PART, dots, part_rgb))
    return evs


def scene_events(scene: dict, text_: str, a: float, b: float, seed: int) -> list[str]:
    rng = random.Random(seed)
    if scene.get("grid_rows"):
        art = grid_events(scene, a, b, rng)
        art += actor_events({**scene, "actors": [], "ground": "none"}, a, b, rng)
    else:
        art = actor_events(scene, a, b, rng)
    return art + statement(text_, a, b) + counter_events(scene, a, b)


# ---------- checks ----------


def secs(stamp: str) -> float:
    h, m, s = stamp.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def check_events(evs: list[str], a: float, b: float, where: str, scene: dict) -> None:
    for e in evs:
        s, t = (secs(x) for x in e.split(",")[1:3])
        assert a - 1 / FPS <= s <= t <= b + 1 / FPS, f"{where}: event outside {a:.2f}..{b:.2f}: {e[:80]}"
        assert not any(ord(ch) < 0x20 for ch in e), f"{where}: control character: {e[:80]}"
    if scene["counter_kind"] != "none":
        shown = [e.split("}", 1)[1] for e in evs if "\\move(" in e and "\\p1" not in e]
        nums = [float(re.sub(r"[^\d.]", "", s.replace(",", "")) or 0) for s in shown]
        assert nums == sorted(nums), f"{where}: counter goes down: {shown}"
        assert shown and shown[-1] == scene["counter_value"], f"{where}: counter ends on {shown[-1:]}"


def build(spec: dict, script: Script, windows: list[tuple[float, float]]) -> str:
    lines = []
    for i, (scene, sc, (a, b)) in enumerate(zip(spec["scenes"], script.scenes, windows, strict=True)):
        evs = scene_events(scene, sc.on_screen_text, a, b, seed=i)
        check_events(evs, a, b, f"scene {i + 1}", scene)
        lines += evs
    return header() + "\n".join(lines) + "\n"


def coverage() -> dict:
    """Every enum value, both trail and accent settings, counts 1 and 60, a grid, every counter format, a
    cut and a short scene, built and checked, so no path is first reached after the freeze."""
    glyphs, motions = ACTOR_ENUMS["glyph"], ACTOR_ENUMS["motion"]
    values = [
        ("counter", "3,219", "kilometres apart"),
        ("percent", "95%", "still unexplored"),
        ("counter", "224 m", "meters"),
        ("none", "", ""),
    ]
    total, t = 0, 0.0
    for i in range(max(len(glyphs), len(motions), len(ENUMS["particles"]), 14)):
        actors = [
            {
                "glyph": glyphs[(3 * i + j) % len(glyphs)],
                "motion": motions[(3 * i + j) % len(motions)],
                "count": (1, 60, 7)[(i + j) % 3],
                "trail": (i + j) % 2 == 0,
                "accent": j == i % 3,
            }
            for j in range(3)
        ]
        kind, value, label = values[i % 4]
        scene = {
            "shot": ENUMS["shot"][i % 3],
            "ground": ENUMS["ground"][i % len(ENUMS["ground"])],
            "actors": actors,
            "particles": ENUMS["particles"][i % len(ENUMS["particles"])],
            "counter_kind": kind,
            "counter_value": value,
            "counter_label": label,
        }
        if i % 5 == 4:
            scene.update(grid_rows=10, grid_cols=10, grid_fill=95)
        check_ranges(scene, f"coverage {i}")
        dur = 8.0 if i % 2 == 0 else 2.0
        evs = scene_events(scene, "Coverage scene text", t, t + dur, seed=i)
        check_events(evs, t, t + dur, f"coverage {i}", scene)
        total, t = total + len(evs), t + dur
    return {"scenes": i + 1, "events": total}


def freeze_report() -> dict:
    if not FREEZE_FILE.is_file():
        return {"sha": None, "diff": None, "ok": False}
    sha = FREEZE_FILE.read_text(encoding="utf-8").strip()
    diff = subprocess.run(
        ["git", "diff", "--stat", sha, "--", "spike/toon/*.py"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    ).stdout
    return {"sha": sha, "diff": diff, "ok": diff == ""}


# ---------- voice, captions ----------


def scene_starts(script: Script, timings: list[WordTiming]) -> list[float]:
    """Scene 1 starts at 0 and holds the hook; scene k starts at its first word; the last holds the loop."""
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

    voice = folder / "voice.wav"
    kokoro.synthesize(script.narration_text(), voice, ROOT / ".cache/models")  # VOICE_NAME at VOICE_SPEED
    timings = align.align_words(voice, script.narration_text(), ROOT / ".cache/models")
    return timings, kokoro.check_wav(voice)


def dark_captions(ass: str) -> str:
    """build_ass output with a dark fill, no outline and the accent as the word highlight."""
    dark = f"&H00{DARK_CAPTION[4:6]}{DARK_CAPTION[2:4]}{DARK_CAPTION[0:2]}"
    old_style = f"{WHITE},{WHITE},{BLACK},{BLACK},1,0,0,0,100,100,0,0,1,6,0,5"
    new_style = f"{dark},{dark},{dark},{BLACK},1,0,0,0,100,100,0,0,1,0,0,5"
    assert ass.count(old_style) == 1, "caption style changed upstream"
    return ass.replace(old_style, new_style).replace(f"{HIGHLIGHT}&", ass_colour(PAL["accent"]))


# ---------- evidence (CI only) ----------


def grab(video: Path, t: float) -> np.ndarray:
    """The frame at `t` at half size, as an rgb24 array."""
    w, h = WIDTH // 2, HEIGHT // 2
    args = [
        "ffmpeg",
        "-hide_banner",
        "-nostdin",
        "-loglevel",
        "error",
        "-ss",
        f"{t:.3f}",
        "-i",
        str(video),
        "-frames:v",
        "1",
        "-vf",
        f"scale={w}:{h}",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-",
    ]
    out = subprocess.run(args, capture_output=True, timeout=120, check=True).stdout
    assert len(out) == w * h * 3, f"frame at {t}: {len(out)} bytes"
    return np.frombuffer(out, np.uint8).reshape(h, w, 3)


def write_png(path: Path, img: np.ndarray) -> None:
    h, w, _ = img.shape
    raw = b"".join(b"\x00" + img[y].tobytes() for y in range(h))

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return len(data).to_bytes(4, "big") + body + zlib.crc32(body).to_bytes(4, "big")

    ihdr = w.to_bytes(4, "big") + h.to_bytes(4, "big") + bytes([8, 2, 0, 0, 0])
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw, 6))
        + chunk(b"IEND", b"")
    )


def accent_box(img: np.ndarray) -> tuple[list[int] | None, int]:
    """Bounding box (half-size px) and count of accent pixels inside the art area only."""
    top, bottom = ART[1] // 2, ART[3] // 2
    acc = np.array([int(PAL["accent"][k : k + 2], 16) for k in (0, 2, 4)], np.int32)
    mask = np.abs(img[top:bottom].astype(np.int32) - acc).sum(axis=2) < ACCENT_TOL
    ys, xs = np.nonzero(mask)
    if not len(xs):
        return None, 0
    return [int(xs.min()), int(ys.min()) + top, int(xs.max()), int(ys.max()) + top], int(mask.sum())


def evidence(video: Path, tag: str, windows: list[tuple[float, float]], out: Path) -> list[dict]:
    """`<tag>_shots.png` (one settled frame per scene), an 8-frame strip per scene, and per scene whether
    the accent pixels' bounding box moves across the strip."""
    write_png(
        out / f"{tag}_shots.png", np.concatenate([grab(video, b - 0.4)[::2, ::2] for _, b in windows], 1)
    )
    report = []
    for i, (a, b) in enumerate(windows):
        gap = min(STRIP_GAP_S, max(0.05, (b - a - 0.4) / STRIP_N))
        frames = [grab(video, a + 0.3 + k * gap) for k in range(STRIP_N)]
        write_png(out / f"{tag}_strip_s{i + 1}.png", np.concatenate([f[::2, ::2] for f in frames], 1))
        boxes = [accent_box(f) for f in frames]
        first = boxes[0][0]
        moved = any(
            bx is not None
            and first is not None
            and max(abs(p - q) for p, q in zip(bx, first, strict=True)) > 2
            for bx, _ in boxes[1:]
        )
        changed = [
            int(np.count_nonzero(np.any(frames[k] != frames[k - 1], axis=2))) for k in range(1, STRIP_N)
        ]
        report.append(
            {
                "scene": i + 1,
                "boxes": [bx for bx, _ in boxes],
                "accent_px": [n for _, n in boxes],
                "accent_box_moves": moved,
                "changed_px_per_step": changed,
            }
        )
    return report


# ---------- run ----------


def probe(path: Path) -> dict[str, float]:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration", "-of", "json", str(path)],
        capture_output=True,
        text=True,
        timeout=120,
        check=True,
    ).stdout
    return {s["codec_type"]: float(s["duration"]) for s in json.loads(out)["streams"]}


def render_video(tag: str, spec_name: str, captions: str, cache: dict, out: Path, dry: bool) -> dict:
    spec, script = load_spec(spec_name)
    if script.id not in cache:
        folder = out / script.id
        folder.mkdir(parents=True, exist_ok=True)
        timings, voice_s = voice_for(script, folder, dry)
        starts = scene_starts(script, timings)
        windows = list(zip(starts, [*starts[1:], voice_s], strict=True))
        ass = build(spec, script, windows)
        scenes = folder / "scenes.ass"
        scenes.write_text(ass, encoding="utf-8")
        cache[script.id] = {
            "voice": folder / "voice.wav",
            "voice_s": voice_s,
            "windows": windows,
            "scenes": scenes,
            "ass": ass,
            "captions": build_ass(timings),
        }
    ctx = cache[script.id]
    caption_text = ctx["captions"] if captions == "current" else dark_captions(ctx["captions"])
    caption_file = out / f"captions_{tag}.ass"
    caption_file.write_text(caption_text, encoding="utf-8")
    record: dict = {
        "tag": tag,
        "script": script.id,
        "captions": captions,
        "voice_s": round(ctx["voice_s"], 2),
        "events": ctx["ass"].count("\nDialogue:"),
        "scenes_ass_mb": round(len(ctx["ass"].encode()) / 1e6, 2),
        "spec_chars": len(json.dumps(spec["scenes"], separators=(",", ":"))),
        "spec_file_chars": len((HERE / spec_name).read_text(encoding="utf-8")),
        "windows": [[round(a, 2), round(b, 2)] for a, b in ctx["windows"]],
    }
    if dry:
        return record
    video = out / f"{tag}.mp4"
    constants.BACKGROUND_COLOR = f"0x{PAL['bg']}"  # compose reads it at call time
    started = time.perf_counter()
    compose.compose(
        ctx["voice"], caption_file, video, ROOT / FONTS_DIR, out / "logs" / f"{tag}.log", scenes=ctx["scenes"]
    )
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
        record["accent_motion"] = evidence(video, tag, ctx["windows"], out)
    except (AssertionError, OSError, subprocess.SubprocessError) as exc:  # keep the cost numbers
        record["evidence_error"] = f"{type(exc).__name__}: {str(exc)[-800:]}"
    return record


def main(argv: list[str]) -> int:
    out, dry = Path(argv[0]), "--dry" in argv
    (out / "logs").mkdir(parents=True, exist_ok=True)
    assert set(GLYPHS) == set(ACTOR_ENUMS["glyph"]), "every schema glyph has a drawing"
    summary: dict = {
        "budget_s": RENDER_BUDGET_S,
        "voice": constants.VOICE_NAME,
        "speed": constants.VOICE_SPEED,
        "dry": dry,
        "palette": PAL,
        "freeze": freeze_report(),
        "coverage": coverage(),
        "videos": [],
    }
    failed = not summary["freeze"]["ok"]
    cache: dict = {}
    for tag, spec_name, captions in VIDEOS:
        try:
            record = render_video(tag, spec_name, captions, cache, out, dry)
        except (AssertionError, RuntimeError, OSError, ValueError, subprocess.SubprocessError) as exc:
            failed, record = True, {"tag": tag, "error": f"{type(exc).__name__}: {str(exc)[-1500:]}"}
        summary["videos"].append(record)
        (out / "results.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
        moves = [s["accent_box_moves"] for s in record.get("accent_motion", [])]
        print(
            tag,
            record.get("events"),
            record.get("compose_s", "-"),
            record.get("budget_share", "-"),
            record.get("sync_ok", "-"),
            moves or "-",
            record.get("error", "")[:300],
            flush=True,
        )
    print("freeze", summary["freeze"], "coverage", summary["coverage"], flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

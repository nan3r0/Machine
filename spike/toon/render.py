"""Throwaway p3d-toon-round2 (never merged): Flux line-art sprites animated by code, cued on spoken
words, with camera beats, a globe locator and theory visuals. Round 1 (sha 2983a0d) is the lineage:
frame spans, the statement, counters, the grid, dark captions and results.json come from it.

Usage: python -m spike.toon.render OUT_DIR [--dry] [--sprites DIR]
--dry uses fake word timings, fallback or synthetic sprites, and runs every check with no FFmpeg,
Kokoro or alignment; it also times the sprite layer on every 10th frame.
--sprites DIR holds the paint job's JPEGs (named by paint_sprites.sprite_name); missing ones fall back
to the round 1 glyphs, counted separately.

Layers, back to front, in one FFmpeg call: the D1 background, under.ass (ground, trails, grid cells),
the numpy sprite layer (straight RGBA on stdin, art zone only), over.ass (particles, rings,
splash, globe, counter, THEORY tag, statement) and the plain word captions in the caption band
under the art zone. The video is bounded to round(voice_s x FPS) frames.
"""

import bisect
import json
import math
import random
import re
import subprocess
import sys
import time
import zlib
from pathlib import Path

import numpy as np

from pipeline import constants
from pipeline.constants import FONTS_DIR, FPS, HEIGHT, RENDER_BUDGET_S, WIDTH
from pipeline.render import compose
from pipeline.render.captions_ass import BLACK, HIGHLIGHT, WHITE, build_ass, escape_ass_text
from pipeline.schema import Script, WordTiming
from pipeline.visuals import diagram, overlays
from pipeline.visuals.ass_kit import CARD_STYLE, ass_colour, dialogue, header
from spike.toon import globe, sprites
from spike.toon.paint_sprites import sprite_name
from spike.toon.sprites import PAL, circle_pts, poly, smooth, stroke

HERE = Path(__file__).parent
ROOT = HERE.parent.parent
SCHEMA = json.loads((HERE / "spec.schema.json").read_text(encoding="utf-8"))
FREEZE_FILE = HERE / "freeze.sha"
FAKE_WORD_S = 0.42
# tag, spec, sprite layer divisor (1 full size; 2 half size scaled up by FFmpeg, the cost fallback),
# palette (None: the spec's `palette`, default A). Round 4: the owner picked palette A; B and C stay in
# sprites.PALETTES but are not rendered.
VIDEOS = [
    ("PA", "paint-demo.spec.json", 1, "A"),
    ("B", "sample-65s.spec.json", 1, None),
]

# round 4: the art zone runs from under the headline to the caption band, which holds no art; captions
# keep the production position in that band, inside the platform safe zone
ART_TOP, ART_BOTTOM = 470, constants.CAPTION_BAND_TOP_PX
LAYER_H = ART_BOTTOM - ART_TOP  # the numpy sprite layer's height at LAYER_DIV 1
CLIP = f"\\clip(0,{ART_TOP},{WIDTH},{ART_BOTTOM})"
LAYER_DIV = 1  # set per video from VIDEOS before its build
FOCUS = (540.0, (ART_TOP + ART_BOTTOM) / 2)  # the camera's centre; the wide camera is world == screen
HORIZON_Y, WATER_Y = 700, 740
GROUND_BAND = (800, 970)
SKY_Y = 690  # a sky sprite stays under the headline
BOX = (490, 1030)  # focus box: subjects are framed in it
PLACE_ORDER = ["sky", "horizon", "ground", "in_water", "on_water"]
PLACE_HEIGHT = {"sky": 200, "horizon": 230, "ground": 280, "in_water": 300, "on_water": 170}
X_RANGE = (90.0, 990.0)
SHOT_MAX_S = 3.5
DETAIL_Z, FOLLOW_Z, FOLLOW_TAU, PULL_S = 2.4, 1.6, 0.35, 2.0
APPEAR_S = 0.4
ENTERS = ("fall", "rise")  # motions that bring a subject in from off frame
SLIDES = ("slide", "shove")  # every slide goes left to right, so trails run to the left
SLIDE_ROOM = 0.3  # share of its span a sliding member leaves free on its right, to slide into
EDGE_PX = 30  # a slider stops with its front edge this far inside the frame
TRAIL_W, TRAIL_TAPER, TRAIL_LEAD = 0.14, 0.5, 0.25  # x height; tail width share; follow lead x width
CRACK_GROW_S, CRACK_DROP_S, CRACK_TILT = 0.8, 1.4, 0.45
# trails are PAL["trail"], a groove with line edges (a solid dark band merged with the rock's outline);
# ice is a translucent PAL["ice"] sheet (whitish vanishes on the D1 background), panel edges, glints
ICE_GLINT, ICE_ALPHA = "FFFFFF", "60"
ICE_X = (-200.0, WIDTH + 200.0)
ICE_PANEL_MIN, ICE_JITTER, ICE_COLLAR = 180.0, 18.0, 0.07  # collar height x instance height
SHAKE_PX = 5
MOVE_EPS, CAM_EPS, STILL_LOOKBACK_S = 0.5, 1.0, 0.5
LINE_PX = 3
# round 3: the number is the focus of a fact scene, big and centred under the headline; the art of a
# counter scene (a grid, a hero) starts below COUNTER_CLEAR_Y. Round 4: smaller and higher, so the
# label under it has a clear gap (the number's baseline sits about 0.36 x its size under its centre)
COUNTER_POS, COUNTER_SIZE, DELAY_S = (540, 560), 170, 0.4
COUNTER_LABEL_POS, COUNTER_LABEL_SIZE, COUNTER_LABEL_W = (540, 692), 44, 820
COUNTER_CLEAR_Y = 730
HERO_SCALE = 1.6  # a scene's only subject, one instance, fills the middle: PLACE_HEIGHT times this
HERO_TOP = ART_TOP + 40  # highest a hero's top may reach with no counter
GLOW_BORD, GLOW_BLUR, GLOW_ALPHA = 10, 18, "50"  # PAL["glow"] bloom: halo px, blur, ring alpha
CAP_LINE = 1.2  # caption line height x font size
HEADLINE_SIZE = 76  # round 4: a step over the production DIAGRAM_STATEMENT_FONT_SIZE
SHADOW_W = 1.3  # a standing subject's shadow width x its foot width
SHADOW_PLACES = ("horizon", "ground", "on_water")
THEORY_POS, THEORY_SIZE = (790, 530), 46
STRIP_N, STRIP_GAP_S = 8, 0.25
# under.ass layers, then over.ass layers; text is ASS_LAYER_CARD
U_GROUND, U_GRID, U_ICE, U_ICE_MOVING, U_TRAIL = 1, 2, 3, 4, 5
O_PART, O_RING, O_GLOBE_BG, O_GLOBE = 1, 2, 3, 4
TEXT_LAYER = constants.ASS_LAYER_CARD
Pt = tuple[float, float]
Rect = tuple[float, float, float, float]  # x0, y0, x1, y1


def ease(u: float) -> float:
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def shape(
    start: float,
    end: float,
    layer: int,
    path: str,
    fill: str,
    line: str | None = None,
    bord: float = 0,
    alpha: str = "00",
) -> str:
    """A drawing in absolute frame coordinates, clipped to the art zone."""
    edge = f"\\3c{ass_colour(line)}\\bord{bord:g}" if line else "\\bord0"
    block = f"{{\\an7\\pos(0,0)\\1c{ass_colour(fill)}\\1a&H{alpha}&{edge}\\shad0{CLIP}\\p1}}"
    return dialogue(start, end, layer, f"{block}{path}{{\\p0}}")


def outline(start: float, end: float, layer: int, path: str, rgb: str, px: float) -> str:
    return shape(start, end, layer, path, PAL["bg"], rgb, px, alpha="FF")


def frame_spans(t0: float, t1: float) -> list[tuple[int, float, float]]:
    """(frame index, event start, event end) for each frame shown in [t0, t1), each event centred on its
    frame so centisecond rounding never shows a frame twice or skips one."""
    first, last = math.ceil(t0 * FPS - 1e-9), math.ceil(t1 * FPS - 1e-9)
    return [(k, max(t0, (k - 0.5) / FPS), min(t1, (k + 0.5) / FPS)) for k in range(first, last)]


# ---------- spec ----------

_TYPES = {"object": dict, "array": list, "string": str, "integer": int, "boolean": bool}


def check_schema(node: object, schema: dict, where: str = "spec") -> None:
    """The writer schema's keywords only: type, enum, properties, required, items, maxItems."""
    kind = _TYPES[schema["type"]]
    assert isinstance(node, kind) and not (kind is int and isinstance(node, bool)), (
        f"{where}: not {schema['type']}"
    )
    if "enum" in schema:
        assert node in schema["enum"], f"{where}: {node!r} not in {schema['enum']}"
    if isinstance(node, dict):
        props = schema["properties"]
        assert set(node) <= set(props), f"{where}: unknown keys {set(node) - set(props)}"
        assert set(schema.get("required", [])) <= set(node), f"{where}: missing {schema['required']}"
        for k, value in node.items():
            check_schema(value, props[k], f"{where}.{k}")
    if isinstance(node, list):
        assert len(node) <= schema.get("maxItems", len(node)), f"{where}: too many items"
        for i, item in enumerate(node):
            check_schema(item, schema["items"], f"{where}[{i}]")


SCENE_SCHEMA = SCHEMA["properties"]["scenes"]["items"]["properties"]
ENUMS = {k: v["enum"] for k, v in SCENE_SCHEMA.items() if "enum" in v}
BEAT_ENUMS = {k: v["enum"] for k, v in SCENE_SCHEMA["beats"]["items"]["properties"].items() if "enum" in v}
PLACES = SCENE_SCHEMA["members"]["items"]["properties"]["place"]["enum"]


def norm(word: str) -> str:
    return re.sub(r"[^a-z0-9]", "", word.lower())


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", text.replace(",", "")))


def check_scene(scene: dict, cast: set[str], cited: str, last: bool, where: str) -> None:
    """Ranges, references, cited numbers and words, and no theory in the last scene."""
    ids = [m["id"] for m in scene["members"]]
    assert ids and set(ids) <= cast and len(set(ids)) == len(ids), f"{where}: members {ids} vs cast"
    for m in scene["members"]:
        assert 1 <= m["count"] <= 60, f"{where}: count {m['count']} outside 1..60"
    place = {m["id"]: m["place"] for m in scene["members"]}
    for b in scene["beats"]:
        assert b["subject"] in ids, f"{where}: beat subject {b['subject']} is not a member"
        assert b["motion"] != "shove" or (scene["ground"] == "ice" and place[b["subject"]] == "ground"), (
            f"{where}: shove needs ice ground and a subject on the ground"
        )
    assert not (last and any(b["frame"] == "theory" for b in scene["beats"])), (
        f"{where}: theory in last scene"
    )
    rows, cols, fill = scene.get("grid_rows", 0), scene.get("grid_cols", 0), scene.get("grid_fill", 0)
    assert (rows > 0) == (cols > 0) == (fill > 0), f"{where}: grid needs rows, cols and fill"
    assert rows * cols <= 100 and fill <= rows * cols, f"{where}: grid {rows}x{cols} fill {fill}"
    assert not rows or len(ids) == 1, f"{where}: a grid scene has one member, its cell icon"
    assert (scene["counter_kind"] != "none") == bool(scene.get("counter_value")), (
        f"{where}: counter kind/value"
    )
    shown = f"{scene.get('counter_value', '')} {scene.get('counter_label', '')}"
    numbers = _numbers(shown) | ({str(fill)} if fill else set())
    assert numbers <= _numbers(cited), f"{where}: uncited numbers {numbers - _numbers(cited)}"
    words = {norm(w) for w in scene.get("counter_label", "").split()}
    assert words <= {norm(w) for w in cited.split()}, f"{where}: uncited label words"
    if "locate" in scene:
        globe.find(scene["locate"]["place"])


def load_spec(name: str) -> tuple[dict, Script]:
    spec = json.loads((HERE / name).read_text(encoding="utf-8"))
    check_schema(spec, SCHEMA)
    script = Script.model_validate_json((ROOT / spec["script"]).read_text(encoding="utf-8"))
    cast = [c["id"] for c in spec["cast"]]
    assert len(set(cast)) == len(cast), f"{name}: cast ids repeat"
    for c in spec["cast"]:
        assert 0 < len(c["prompt"]) <= 120, f"{name}: cast prompt {c['id']} over 120 characters"
    assert len(spec["scenes"]) == len(script.scenes), f"{name}: one spec scene per script scene"
    for i, (s, sc) in enumerate(zip(spec["scenes"], script.scenes, strict=True)):
        cited = f"{sc.narration} {sc.on_screen_text}" + (f" {script.hook}" if i == 0 else "")
        check_scene(s, set(cast), cited, i == len(script.scenes) - 1, f"{name} scene {i + 1}")
    return spec, script


def word_ranges(script: Script) -> list[tuple[int, int]]:
    """Word index range per scene: the hook is in scene 1 and the loop line in the last scene."""
    counts = [len(s.narration.split()) for s in script.scenes]
    counts[0] += len(script.hook.split())
    out, lo = [], 0
    for n in counts:
        out.append((lo, lo + n))
        lo += n
    total = len(script.narration_words())
    out[-1] = (out[-1][0], total)
    return out


def resolve(words: list[str], lo: int, hi: int, cue: str, where: str) -> int:
    key = norm(cue)
    for i in range(lo, hi):
        if words[i] == key:
            return i
    raise AssertionError(
        f"{where}: cue {cue!r} is not spoken after the previous beat's cue (beats go in spoken order)"
    )


def cue_times(
    scene: dict, words: list[str], rng: tuple[int, int], timings: list[WordTiming], where: str
) -> dict:
    """Beat, counter and locate times from their cue words: a beat cue is the first occurrence after
    the previous beat's word; counter and locate cues the first in the scene."""
    lo, hi = rng
    beats, after = [], lo
    for b in scene["beats"]:
        i = resolve(words, after, hi, b["cue"], where)
        beats.append(timings[i].start)
        after = i + 1
    out = {"beats": beats}
    for k in ("counter", "locate"):
        cue = scene.get(f"{k}_cue") if k == "counter" else scene.get("locate", {}).get("cue")
        if cue:
            out[k] = timings[resolve(words, lo, hi, cue, where)].start
    return out


# ---------- members, instances, motion ----------


class Inst:
    def __init__(self, x: float, y: float, height: float, phase: float) -> None:
        self.x, self.y, self.height, self.phase = x, y, height, phase


class Member:
    """A cast member in one scene: its sprite, instances and beat segments (start, motion, frame)."""

    def __init__(self, spec: dict, sprite: sprites.Sprite) -> None:
        self.id, self.place, self.accent, self.count = (
            spec["id"],
            spec["place"],
            spec["accent"],
            spec["count"],
        )
        self.sprite = sprite
        self.insts: list[Inst] = []
        self.segs: list[tuple[float, str, str]] = []
        self.hidden_until = -1.0
        self.gone_at = math.inf
        self.fill_at: list[float] = []  # grid: when each instance turns accent
        self.speed = 0.0  # slide px/s, set so the member uses its room by the scene's end

    @property
    def slides(self) -> bool:
        return any(s[1] in SLIDES for s in self.segs)

    def width(self, inst: Inst) -> float:
        return inst.height * self.sprite.w / self.sprite.h

    def foot(self, inst: Inst) -> float:
        return inst.height * self.sprite.foot_w / self.sprite.h

    def seg_at(self, t: float) -> tuple[float, str, str] | None:
        cur = None
        for s in self.segs:
            if s[0] <= t:
                cur = s
        return cur


def layout(members: list[Member], water: bool, rng: random.Random, top: float) -> None:
    """Instances per member: members sharing a place split the width; one row up to 4, else a grid. A
    sliding member keeps the right SLIDE_ROOM of its span free to slide into. A scene's only member with
    one instance is its hero: up to HERO_SCALE times bigger, its top no higher than `top`."""
    for m in members:
        peers = [p for p in members if p.place == m.place]
        span = (X_RANGE[1] - X_RANGE[0]) / len(peers)
        x0 = X_RANGE[0] + peers.index(m) * span
        span *= 1 - SLIDE_ROOM if m.slides else 1
        aspect = m.sprite.w / m.sprite.h
        n = m.count
        if n <= 4:
            cell = span / n
            height = min(PLACE_HEIGHT[m.place], 0.95 * cell / aspect)
            if len(members) == 1 and n == 1:
                hero = min(PLACE_HEIGHT[m.place] * HERO_SCALE, 0.95 * cell / aspect)
                fits = [h for h in np.linspace(hero, height, 6) if base_y(m.place, h, water, 0.0) - h >= top]
                height = max(height, fits[0]) if fits else height
            spots = [(x0 + cell * (k + 0.5), 0.0) for k in range(n)]
        else:
            cols = math.ceil(math.sqrt(n * 2.5))
            rows = math.ceil(n / cols)
            cell = span / cols
            height = min(PLACE_HEIGHT[m.place] * 0.5, 0.8 * cell / aspect)
            spots = [
                (x0 + cell * (k % cols + 0.5 + rng.uniform(-0.25, 0.25)), (k // cols + 0.5) / rows)
                for k in range(n)
            ]
        for x, depth in spots:
            y = base_y(m.place, height, water, depth)
            scale = 0.75 + 0.25 * depth if n > 4 else 1.0
            m.insts.append(Inst(x, y, height * scale, rng.random()))
        m.insts.sort(key=lambda i: i.y)


def base_y(place: str, height: float, water: bool, depth: float) -> float:
    """World y of an instance's bottom edge."""
    if place == "sky":
        return SKY_Y
    if place == "horizon":
        return (WATER_Y if water else HORIZON_Y) + 6
    if place == "in_water":
        return WATER_Y + 0.42 * height
    if place == "on_water":
        return WATER_Y + 0.12 * height
    lo, hi = GROUND_BAND
    return lo + (hi - lo) * depth if depth else hi - 30


def slide_time(m: Member, t: float) -> float:
    """Seconds `m` has slid by `t`; a shove moves only once its ice has cracked."""
    total = 0.0
    for k, (ts, motion, _) in enumerate(m.segs):
        te = m.segs[k + 1][0] if k + 1 < len(m.segs) else math.inf
        if motion == "shove":
            ts = min(te, ts + CRACK_GROW_S)
        if motion in SLIDES and t > ts:
            total += min(t, te) - ts
    return total


def set_speed(m: Member, end: float) -> None:
    """A slider's speed: its closest instance to the right edge reaches it at the scene's end, so the
    trail is as long as the room allows and the subject never stops early."""
    moving_s = slide_time(m, end)
    if moving_s > 0:
        room = min(WIDTH - EDGE_PX - m.width(i) / 2 - i.x for i in m.insts)
        m.speed = max(0.0, room) / moving_s


def slide_dx(m: Member, t: float) -> float:
    return m.speed * slide_time(m, t)


class State:
    """Where an instance is at one moment, in world px; `piece` is the crack piece's (tilt, drop px)."""

    def __init__(
        self,
        x: float,
        y: float,
        scale: float,
        rot: float,
        tone: str,
        crack: int,
        piece: tuple[float, float] | None,
    ) -> None:
        self.x, self.y, self.scale, self.rot, self.tone, self.crack, self.piece = (
            x,
            y,
            scale,
            rot,
            tone,
            crack,
            piece,
        )

    def key(self) -> tuple[float, ...]:
        p = self.piece or (0.0, 0.0)
        return (self.x, self.y, self.scale * 100, self.rot * 100, p[0] * 100, p[1], self.crack)


def state(m: Member, k: int, t: float) -> State | None:
    """The instance's state at `t`, or None when it is not shown."""
    inst = m.insts[k]
    if t < m.hidden_until or t >= m.gone_at:
        return None
    seg = m.seg_at(t)
    dx, dy, scale, rot, crack, piece = slide_dx(m, t), 0.0, 1.0, 0.0, 0, None
    tone = "accent" if m.accent else "plain"
    if m.fill_at:
        tone = "accent" if t >= m.fill_at[k] else "plain"
    if seg is not None:
        ts, motion, frame = seg
        u, ph = t - ts, inst.phase
        tone = "ghost" if frame == "theory" else tone
        if motion == "appear":
            scale = ease(u / APPEAR_S) * (1 + 0.08 * math.sin(math.pi * min(1.0, u / APPEAR_S)))
        elif motion == "drift":
            dx += 0.12 * inst.height * math.sin(2 * math.pi * (u / 4 + ph))
        elif motion == "bob":
            dy = 6 * math.sin(2 * math.pi * (u / 1.6 + ph))
            rot = 0.035 * math.sin(2 * math.pi * (u / 2.1 + ph))
        elif motion == "fall":
            dy = -(1 - ease(u / 1.0)) * 600
        elif motion == "rise":
            dy = (1 - ease(u / 1.2)) * 400
        elif motion == "pulse":
            scale = 1 + 0.08 * math.sin(2 * math.pi * (u / 1.2 + ph))
        elif motion == "shake":
            dx += SHAKE_PX * math.sin(2 * math.pi * (13 * u + ph))
            dy = 3 * math.sin(2 * math.pi * (17 * u + ph))
        elif motion == "sway":
            rot = 0.1 * math.sin(2 * math.pi * (u / 1.8 + ph))
        elif motion == "crack":
            crack = min(sprites.CRACK_STEPS, math.ceil(sprites.CRACK_STEPS * u / CRACK_GROW_S))
            if u >= CRACK_GROW_S:
                v = ease((u - CRACK_GROW_S) / CRACK_DROP_S)
                piece = (CRACK_TILT * v, v * inst.height * 1.1)
    return State(inst.x + dx, inst.y + dy, scale, rot, tone, crack, piece)


def moving(m: Member, t: float, dt: float = 0.3) -> bool:
    """Whether any instance of `m` changes over [t, t + dt]; spread rings and a shove's cracking ice
    count as motion."""
    for u in (t, t + dt):
        seg = m.seg_at(u)
        if seg is None or state(m, 0, u) is None:
            continue
        if seg[1] == "spread" or (seg[1] == "shove" and u - seg[0] < CRACK_GROW_S):
            return True
    for k in range(len(m.insts)):
        samples = [state(m, k, t + dt * j / 4) for j in range(5)]  # endpoints alone can miss an oscillation
        for a, b in zip(samples, samples[1:], strict=False):
            if (a is None) != (b is None):
                return True
            if a and b and max(abs(p - q) for p, q in zip(a.key(), b.key(), strict=True)) > MOVE_EPS:
                return True
    return False


# ---------- camera ----------


class Cam:
    def __init__(self, z: float, cx: float, cy: float) -> None:
        self.z, self.cx, self.cy = z, cx, cy

    def clamped(self) -> "Cam":
        z = max(1.0, self.z)
        cx = min(WIDTH - FOCUS[0] / z, max(FOCUS[0] / z, self.cx))
        cy = min(ART_BOTTOM - (ART_BOTTOM - FOCUS[1]) / z, max(ART_TOP + (FOCUS[1] - ART_TOP) / z, self.cy))
        return Cam(z, cx, cy)

    def __call__(self, x: float, y: float) -> Pt:
        return FOCUS[0] + self.z * (x - self.cx), FOCUS[1] + self.z * (y - self.cy)

    def key(self) -> tuple[float, float, float]:
        return (round(self.z * 500), round(self.cx), round(self.cy))


WIDE = Cam(1.0, *FOCUS)


def focus_point(m: Member, t: float, detail: bool) -> Pt:
    """The first shown instance's centre, or its top third for a detail shot. A follow on a ground
    slider leads toward its trail, so the trail stays in frame."""
    for k, inst in enumerate(m.insts):
        s = state(m, k, t)
        if s is not None:
            h = inst.height * s.scale
            lead = TRAIL_LEAD * m.width(inst) if not detail and m.place == "ground" and m.slides else 0.0
            return s.x - lead, s.y - h * (0.7 if detail else 0.5)
    return FOCUS


class Shot:
    def __init__(self, t0: float, t1: float, kind: str, target: Member | None, auto: bool) -> None:
        self.t0, self.t1, self.kind, self.target, self.auto = t0, t1, kind, target, auto


def shots_for(
    members: list[Member],
    beats: list[tuple[float, dict]],
    a: float,
    b: float,
    globe_span: tuple[float, float] | None,
) -> list[Shot]:
    """Cuts at the scene start, each beat and the globe; a gap over SHOT_MAX_S gets camera beats on the
    moving subject (detail, pull_out, follow in turn), or wide and detail when nothing moves."""
    by_id = {m.id: m for m in members}
    first = next((m for m in members if m.accent), members[0])
    marks: list[tuple[float, str, Member | None]] = [(a, "wide", first)]
    for t, beat in beats:
        marks.append((t, beat["camera"], by_id[beat["subject"]]))
    if globe_span:
        g0, g1 = globe_span
        resume = max((mk for mk in marks if mk[0] < g1), key=lambda mk: mk[0])  # a beat under the globe wins
        marks = [mk for mk in marks if not g0 <= mk[0] < g1] + [(g0, "globe", None)]
        if g1 < b:
            marks.append((g1, resume[1], resume[2]))
    marks.sort(key=lambda mk: mk[0])
    marks = [mk for k, mk in enumerate(marks) if k + 1 == len(marks) or marks[k + 1][0] > mk[0]]
    out: list[Shot] = []
    for k, (t0, kind, target) in enumerate(marks):
        t1 = marks[k + 1][0] if k + 1 < len(marks) else b
        if t1 <= t0:
            continue
        n = max(1, math.ceil((t1 - t0) / SHOT_MAX_S - 1e-9)) if kind != "globe" else 1
        for j in range(n):
            s0, s1 = t0 + (t1 - t0) * j / n, t0 + (t1 - t0) * (j + 1) / n
            if j == 0:
                out.append(Shot(s0, s1, kind, target, False))
                continue
            subject = (
                target
                if target and moving(target, (s0 + s1) / 2)
                else next((m for m in members if moving(m, (s0 + s1) / 2)), None)
            )
            prev = out[-1].kind
            if subject is None:
                out.append(Shot(s0, s1, "detail" if prev == "wide" else "wide", target or first, True))
            else:
                cycle = ["detail", "pull_out", "follow"]
                nxt = cycle[(cycle.index(prev) + 1) % 3] if prev in cycle else "detail"
                out.append(Shot(s0, s1, nxt, subject, True))
    return out


def cameras(shots: list[Shot], crack_moving: "callable") -> dict[int, Cam]:
    """The camera for every frame of the scene's shots, in frame order (follow is damped)."""
    out: dict[int, Cam] = {}
    for sh in shots:
        damped: Pt | None = None
        progress = 0.0  # pull_out advances only while a subject moves, so the camera never moves alone
        for k, _, _ in frame_spans(sh.t0, sh.t1):
            t = k / FPS
            m = sh.target
            if sh.kind in ("wide", "globe") or m is None:
                cam = WIDE
            elif sh.kind == "detail":
                cam = Cam(DETAIL_Z, *focus_point(m, t, True))
            elif sh.kind == "pull_out":
                if moving(m, t - 1 / FPS, 1 / FPS):
                    progress += 1 / FPS
                e = ease(progress / min(PULL_S, sh.t1 - sh.t0))
                px, py = focus_point(m, t, True)
                cam = Cam(DETAIL_Z + (1 - DETAIL_Z) * e, px + (FOCUS[0] - px) * e, py + (FOCUS[1] - py) * e)
            else:
                px, py = focus_point(m, t, False)
                if damped is None:
                    damped = (px, py)
                w = 1 - math.exp(-1 / (FPS * FOLLOW_TAU))
                damped = (damped[0] + (px - damped[0]) * w, damped[1] + (py - damped[1]) * w)
                cam = Cam(FOLLOW_Z, *damped)
            if crack_moving(t):
                cam = Cam(cam.z, cam.cx + 4 * math.sin(t * 71), cam.cy + 3 * math.sin(t * 53))
            out[k] = cam.clamped()
    return out


# ---------- ground, particles (world shapes mapped by the camera) ----------


def ground_shapes(ground: str, rng: random.Random) -> list[list[Pt]]:
    """Backdrop polylines in world px; the ground runs to the art zone's bottom edge."""
    if ground in ("none", "sky"):
        return []
    if ground == "water":
        out = [[(x, WATER_Y - 40 + 3 * math.sin(x / 50)) for x in range(-60, 1160, 40)]]  # far shore
        for y in range(WATER_Y + 90, ART_BOTTOM, 110):
            x0 = rng.uniform(-100, 500)
            out.append([(x, y + 6 * math.sin(x / 32)) for x in range(int(x0), int(x0) + 700, 25)])
        return out
    out = [[(-60, HORIZON_Y), (1140, HORIZON_Y)]]  # ice is flat ground under the sheet (Scene.ice_events)
    for _ in range(26 if ground == "cracked" else 18):
        x, y = rng.uniform(-50, 1130), rng.uniform(HORIZON_Y + 30, ART_BOTTOM - 10)
        if ground == "cracked":
            pts = [(x, y)]
            for _ in range(3):
                pts.append((pts[-1][0] + rng.uniform(-110, 110), pts[-1][1] + rng.uniform(-14, 22)))
            out.append(pts)
        else:
            out.append([(x, y), (x + 34, y)])
    return out


def particle_shapes(kind: str, rng: random.Random, water: bool):  # noqa: ANN201
    """A function from scene time to (polylines, ellipses) in world px for the scene's particles."""
    top, bottom = ART_TOP + 20, ART_BOTTOM - 20
    if kind == "wind":
        ps = [(rng.uniform(0, 1300), rng.uniform(top, BOX[1]), rng.uniform(380, 620)) for _ in range(18)]
        return lambda t: (
            [[((x + v * t) % 1300 - 110, y), ((x + v * t) % 1300 - 40, y)] for x, y, v in ps],
            [],
        )
    if kind in ("snow", "dust"):
        fall, side, r = (70, 18, 5) if kind == "snow" else (-12, 70, 3)
        ps = [(rng.uniform(0, WIDTH), rng.uniform(top, bottom), rng.random()) for _ in range(60)]
        span = bottom - top
        return lambda t: (
            [],
            [
                (
                    (x + side * t + 12 * math.sin(3 * t + 6 * ph)) % WIDTH,
                    top + (y - top + fall * t) % span,
                    r,
                    r,
                )
                for x, y, ph in ps
            ],
        )
    if kind == "bubbles":
        lo = WATER_Y + 20 if water else top
        ps = [(rng.uniform(*X_RANGE), rng.random(), rng.uniform(5, 10)) for _ in range(30)]
        return lambda t: (
            [],
            [
                (
                    x + 8 * math.sin(4 * t + 9 * ph),
                    bottom - ((ph * (bottom - lo) + 90 * t) % (bottom - lo)),
                    r,
                    r,
                )
                for x, ph, r in ps
            ],
        )
    if kind == "ripples":
        spots = [(rng.uniform(150, 930), WATER_Y + rng.uniform(-6, 6), rng.random()) for _ in range(4)]
        return lambda t: (
            [],
            [
                (
                    x,
                    y,
                    20 + 110 * ((t / 2.4 + ph + j / 3) % 1),
                    (20 + 110 * ((t / 2.4 + ph + j / 3) % 1)) * 0.18,
                )
                for x, y, ph in spots
                for j in range(3)
            ],
        )
    if kind == "splash":
        return lambda t: ([], splash(t, (WIDTH / 2, WATER_Y), rng=random.Random(7)))
    return lambda t: ([], [])


def splash(u: float, at: Pt, rng: random.Random) -> list[tuple[float, float, float, float]]:
    out = []
    for _ in range(30):
        d, v, ph = rng.uniform(-1, 1), rng.uniform(260, 420), rng.random()
        w = ((u / 1.2) + ph) % 1 * 1.2
        x, y = at[0] + d * 170 * w, at[1] - v * w + 450 * w * w
        if y <= at[1] + 10:
            out.append((x, y, 5, 5))
    return out


def lines_path(lines: list[list[Pt]], cam: Cam, w: float) -> str:
    return "".join(stroke([cam(*p) for p in pl], w * cam.z) for pl in lines)


def ellipses_path(ells: list[tuple[float, float, float, float]], cam: Cam) -> str:
    return "".join(smooth(circle_pts(*cam(x, y), rx * cam.z, ry * cam.z, 10)) for x, y, rx, ry in ells)


class Ice:
    """Ice ground: a translucent sheet over the ground, the ground members frozen into it. Cracks run
    between the ground instances (spaced out to the frame edges beyond them); they grow on the scene's
    first shove beat and split the sheet into panels, and each panel moves with the instances in it."""

    def __init__(self, members: list[Member], crack_t: float | None, rng: random.Random) -> None:
        ground = [(m, i) for m in members if m.place == "ground" for i in m.insts]
        widest = max((m.width(i) for m, i in ground), default=ICE_PANEL_MIN)
        pitch = max(ICE_PANEL_MIN, 1.3 * widest)
        xs = sorted(i.x for _, i in ground) or [WIDTH / 2]
        cuts = [(a + b) / 2 for a, b in zip(xs, xs[1:], strict=False) if b - a > 0.6 * widest]
        cuts += list(np.arange(xs[0] - pitch / 2, ICE_X[0], -pitch))
        cuts += list(np.arange(xs[-1] + pitch / 2, ICE_X[1], pitch))
        self.cuts = sorted(float(c) for c in cuts)
        ys = [HORIZON_Y + (ART_BOTTOM + 20 - HORIZON_Y) * j / 7 for j in range(8)]
        self.cracks = [[(c + rng.uniform(-ICE_JITTER, ICE_JITTER), y) for y in ys] for c in self.cuts]
        edges = [
            [(ICE_X[0], ys[0]), (ICE_X[0], ys[-1])],
            *self.cracks,
            [(ICE_X[1], ys[0]), (ICE_X[1], ys[-1])],
        ]
        self.panels = [a + b[::-1] for a, b in zip(edges, edges[1:], strict=False)]
        self.carriers: list[list[Member]] = [[] for _ in self.panels]
        for m, i in ground:
            self.carriers[bisect.bisect(self.cuts, i.x)].append(m)
        bounds = [ICE_X[0], *self.cuts, ICE_X[1]]
        self.glints = [
            (
                p,
                rng.uniform(max(0, bounds[p]) + 20, min(WIDTH, bounds[p + 1]) - 40),
                rng.uniform(ys[0] + 40, ART_BOTTOM - 60),
            )
            for p in range(len(self.panels))
            for _ in range(2)
            if min(WIDTH, bounds[p + 1]) - max(0, bounds[p]) > 80
        ]
        self.crack_t = crack_t

    def dx(self, p: int, t: float) -> float:
        return max((slide_dx(m, t) for m in self.carriers[p]), default=0.0)

    def events(self, t: float, t0: float, t1: float, cam: Cam) -> list[str]:
        """The sheet whole, then its cracks growing, then its panels; glints ride on their panel."""
        u = -math.inf if self.crack_t is None else t - self.crack_t
        dxs = [self.dx(p, t) if u >= 0 else 0.0 for p in range(len(self.panels))]
        edge = (PAL["line"], LINE_PX / 2 * cam.z)

        def path(pts: list[Pt], dx: float) -> str:
            return poly([cam(x + dx, y) for x, y in pts])

        evs = []
        if u < CRACK_GROW_S:
            whole = [
                (ICE_X[0], HORIZON_Y),
                (ICE_X[1], HORIZON_Y),
                (ICE_X[1], ART_BOTTOM + 20),
                (ICE_X[0], ART_BOTTOM + 20),
            ]
            evs.append(shape(t0, t1, U_ICE, path(whole, 0), PAL["ice"], *edge, ICE_ALPHA))
            if u >= 0:
                n = max(2, math.ceil(len(self.cracks[0]) * u / CRACK_GROW_S)) if self.cracks else 0
                lines = [[cam(*p) for p in c[:n]] for c in self.cracks]
                evs.append(
                    shape(
                        t0,
                        t1,
                        U_ICE_MOVING,
                        "".join(stroke(ln, LINE_PX * cam.z) for ln in lines),
                        PAL["line"],
                    )
                )
        else:
            for layer, moved in ((U_ICE, False), (U_ICE_MOVING, True)):
                pth = "".join(path(pn, dxs[p]) for p, pn in enumerate(self.panels) if (dxs[p] != 0) == moved)
                if pth:
                    evs.append(shape(t0, t1, layer, pth, PAL["ice"], *edge, ICE_ALPHA))
        glints = [
            stroke([cam(x + dxs[p], y), cam(x + dxs[p] + 22, y - 12)], 3 * cam.z) for p, x, y in self.glints
        ]
        if glints:
            evs.append(shape(t0, t1, U_ICE_MOVING, "".join(glints), ICE_GLINT))
        return evs


# ---------- one scene ----------


class Scene:
    """Everything one scene needs to draw a frame: members, shots, cameras and timed extras."""

    def __init__(self, spec: dict, text: str, a: float, b: float, times: dict, sprite_of, seed: int) -> None:  # noqa: ANN001
        self.spec, self.text, self.a, self.b, self.seed = spec, text, a, b, seed
        self.water = spec["ground"] == "water"
        rng = random.Random(seed)
        self.members = [Member(m, sprite_of(m["id"])) for m in spec["members"]]
        by_id = {m.id: m for m in self.members}
        beats = list(zip(times["beats"], spec["beats"], strict=True))
        for t, beat in beats:
            by_id[beat["subject"]].segs.append((t, beat["motion"], beat["frame"]))
        self.grid = spec.get("grid_rows", 0)
        self.art_top = COUNTER_CLEAR_Y if spec["counter_kind"] != "none" else HERO_TOP
        if self.grid:
            self._grid_layout(times.get("counter", a + DELAY_S), rng)
        else:
            layout(self.members, self.water, rng, self.art_top)
        for m in self.members:
            set_speed(m, b)
        shoves = [t for t, bt in beats if bt["motion"] == "shove"]
        self.ice = Ice(self.members, min(shoves, default=None), rng) if spec["ground"] == "ice" else None
        for m in self.members:
            if m.segs and (m.segs[0][1] == "appear" or m.segs[0][2] == "theory"):
                m.hidden_until = m.segs[0][0]
            theory_at = [s[0] for s in m.segs if s[2] == "theory"]
            if theory_at:
                later_fact = [t for t, bt in beats if bt["frame"] == "fact" and t > theory_at[-1]]
                if later_fact and not any(s[0] >= later_fact[0] and s[2] == "fact" for s in m.segs):
                    m.gone_at = later_fact[0]
        self.locate = None
        span = None
        if "locate" in spec:  # the globe opens early so the place lights up on its cue word
            info = globe.find(spec["locate"]["place"])
            g0 = max(a, times["locate"] - globe.highlight_at(info))
            span = (g0, min(b, g0 + globe.GLOBE_S))
            self.locate = (info, span)
        self.counter_t = times.get("counter", a + DELAY_S)
        self.shots = shots_for(self.members, beats, a, b, span)
        self.cams = cameras(self.shots, self.crack_moving)
        self.ground = ground_shapes(spec["ground"], random.Random(ENUMS["ground"].index(spec["ground"])))
        self.particles = particle_shapes(spec["particles"], rng, self.water)
        self.beat_times = times["beats"]
        self.shadow = sprites.shadow_chain()

    def _grid_layout(self, start: float, rng: random.Random) -> None:
        rows, cols, fill = self.spec["grid_rows"], self.spec["grid_cols"], self.spec["grid_fill"]
        m = self.members[0]
        box = (max(BOX[0], self.art_top), BOX[1])  # under a counter's number and label
        pitch = min((X_RANGE[1] - X_RANGE[0]) / cols, (box[1] - box[0] - 40) / rows)
        gx, gy = FOCUS[0] - pitch * cols / 2, (box[0] + box[1]) / 2 - pitch * rows / 2
        aspect = m.sprite.w / m.sprite.h
        height = min(pitch * 0.7, pitch * 0.7 / aspect)
        self.cells = [
            (gx + (k % cols) * pitch, gy + (k // cols) * pitch, pitch * 0.9) for k in range(rows * cols)
        ]
        m.insts = [Inst(x + pitch / 2, y + pitch * 0.85, height, 0.0) for x, y, _ in self.cells]
        order = rng.sample(range(rows * cols), fill)
        span = max(0.5, (self.b - start) * 0.7)
        m.fill_at = [math.inf] * (rows * cols)
        for i, k in enumerate(order):
            m.fill_at[k] = start + span * i / fill
        m.accent = False

    def crack_moving(self, t: float) -> bool:
        return any(
            s is not None and s.piece is not None and 0 < s.piece[1] < self.members[i].insts[k].height * 1.09
            for i, m in enumerate(self.members)
            for k in range(len(m.insts))
            for s in [state(m, k, t)]
        )

    def globe_on(self, t: float) -> bool:
        return self.locate is not None and self.locate[1][0] <= t < self.locate[1][1]

    def ghost_on(self, t: float) -> bool:
        return any(
            state(m, k, t) is not None and state(m, k, t).tone == "ghost"
            for m in self.members
            for k in range(len(m.insts))
        )

    # ----- numpy sprite layer -----

    def draw_layer(self, layer: np.ndarray, k: int) -> None:
        t = k / FPS
        if self.globe_on(t):
            return
        cam = self.cams[k]
        wl = (cam(0, WATER_Y)[1] - ART_TOP) / LAYER_DIV
        for place in PLACE_ORDER:
            if place == "on_water" and self.water:
                r0 = int(wl - LINE_PX * cam.z / 2 / LAYER_DIV)
                layer[max(0, r0) : max(0, r0 + max(1, round(LINE_PX * cam.z / LAYER_DIV)))] = (
                    *sprites.rgb(PAL["line"]),
                    255,
                )
            shown = [
                (m, inst, s)
                for m in self.members
                if m.place == place
                for i, inst in enumerate(m.insts)
                if (s := state(m, i, t)) is not None and s.scale > 0.01
            ]
            if place in SHADOW_PLACES and not self.grid:
                for m, inst, s in shown:
                    self._draw_shadow(layer, m, inst, s, cam)
            for m, inst, s in shown:
                self._draw_inst(layer, m, inst, s, cam)

    def _draw_shadow(self, layer: np.ndarray, m: Member, inst: Inst, s: State, cam: Cam) -> None:
        """A soft ellipse on the ground line under a standing subject (not a theory ghost), for depth."""
        if s.tone == "ghost":
            return
        size = SHADOW_W * m.foot(inst) * s.scale / sprites.SHADOW_SIZE[0]
        anchor = np.array(sprites.SHADOW_SIZE, np.float64) / 2
        sprites.draw(layer, self.shadow, affine(np.array([s.x, inst.y]), size, 0.0, anchor, cam))

    def _draw_inst(self, layer: np.ndarray, m: Member, inst: Inst, s: State, cam: Cam) -> None:
        sp = m.sprite
        size = inst.height * s.scale / sp.h  # world px per sprite px
        anchor = np.array([sp.w / 2, sp.h])
        origin = np.array([s.x, s.y])
        if s.piece is None:
            sprites.draw(layer, sp.mips(s.tone, "whole", s.crack), affine(origin, size, s.rot, anchor, cam))
            return
        sprites.draw(
            layer,
            sp.mips(s.tone, "main", sprites.CRACK_STEPS),
            affine(origin, size, s.rot, anchor, cam),
        )
        tilt, drop = s.piece
        pivot = np.array([sp.pivot_x, sp.h])
        lin = rot2(s.rot) * size
        p_origin = origin + lin @ (pivot - anchor) + np.array([0.0, drop])
        sprites.draw(
            layer,
            sp.mips(s.tone, "piece", sprites.CRACK_STEPS),
            affine(p_origin, size, s.rot + tilt, pivot, cam),
        )

    # ----- ASS -----

    def under_events(self) -> list[str]:
        evs: list[str] = []
        runs = camera_runs(self.cams)
        for k0, k1, cam in runs:
            t0, t1 = max(self.a, (k0 - 0.5) / FPS), min(self.b, (k1 + 0.5) / FPS)
            if self.ground and not self.globe_on(k0 / FPS):
                evs.append(shape(t0, t1, U_GROUND, lines_path(self.ground, cam, LINE_PX), PAL["ground"]))
            if self.grid:  # through the camera, so auto detail shots keep the icons in their cells
                cells = [[(x, y), (x + c, y), (x + c, y + c), (x, y + c)] for x, y, c in self.cells]
                frames = "".join(poly([cam(*q) for q in pts]) for pts in cells)
                evs.append(outline(t0, t1, U_GRID, frames, PAL["ground"], 2))
        for k, t0, t1 in frame_spans(self.a, self.b):
            t, cam = k / FPS, self.cams[k]
            if self.globe_on(t):
                continue
            if self.ice:
                evs += self.ice.events(t, t0, t1, cam)
            for m in self.members:
                trails = [trail(m, i, t, cam) for i in range(len(m.insts))] if m.place == "ground" else []
                tone = next((s.tone for i in range(len(m.insts)) if (s := state(m, i, t))), "plain")
                if any(trails):
                    edge = PAL["ghost" if tone == "ghost" else "line"]
                    evs.append(
                        shape(t0, t1, U_TRAIL, "".join(trails), PAL["trail"], edge, LINE_PX / 2 * cam.z)
                    )
        return evs

    def collar_events(self, t: float, t0: float, t1: float, cam: Cam) -> list[str]:
        """On ice, a shallow ice lens over each ground instance's foot: frozen in, and carried along."""
        lenses = ""
        for m in self.members:
            for i, inst in enumerate(m.insts):
                s = state(m, i, t) if m.place == "ground" else None
                if s is not None and s.scale > 0.01:
                    rx, ry = 0.6 * m.foot(inst) * s.scale, ICE_COLLAR * inst.height * s.scale
                    lenses += smooth(circle_pts(*cam(s.x, s.y - 0.4 * ry), rx * cam.z, ry * cam.z, 12))
        return (
            [shape(t0, t1, O_PART, lenses, PAL["ice"], PAL["line"], LINE_PX / 2 * cam.z, ICE_ALPHA)]
            if lenses
            else []
        )

    def over_events(self) -> list[str]:
        evs: list[str] = []
        part_rgb = PAL["accent"] if self.spec["particles"] in ("splash", "bubbles") else PAL["line"]
        for k, t0, t1 in frame_spans(self.a, self.b):
            t, cam = k / FPS, self.cams[k]
            u = t - self.a
            if self.globe_on(t):
                evs += self._globe_events(t, t0, t1)
                continue
            if self.ice:
                evs += self.collar_events(t, t0, t1, cam)
            lines, ells = self.particles(u)
            if self.spec["particles"] in ("wind", "snow", "dust"):
                cam_p = WIDE  # weather stays on screen
            else:
                cam_p = cam
            if lines:
                evs.append(shape(t0, t1, O_PART, lines_path(lines, cam_p, LINE_PX), part_rgb))
            if ells and self.spec["particles"] in ("ripples", "bubbles"):
                evs.append(outline(t0, t1, O_PART, ellipses_path(ells, cam_p), part_rgb, LINE_PX))
            elif ells:
                evs.append(shape(t0, t1, O_PART, ellipses_path(ells, cam_p), part_rgb))
            rings, drops = self._rings_and_splash(t)
            if rings:
                path = ellipses_path(rings, cam)
                if PAL["glow"]:
                    evs.append(glow(outline(t0, t1, O_RING, path, PAL["glow"], GLOW_BORD)))
                evs.append(outline(t0, t1, O_RING, path, PAL["accent"], LINE_PX + 1))
            if drops:
                evs.append(shape(t0, t1, O_RING, ellipses_path(drops, cam), PAL["accent"]))
        evs += self._tag_events()
        return evs + statement(self.text, self.a, self.b) + self._counter_events()

    def _rings_and_splash(self, t: float) -> tuple[list, list]:
        rings, drops = [], []
        for m in self.members:
            seg = m.seg_at(t)
            for i, inst in enumerate(m.insts):
                s = state(m, i, t)
                if s is None or seg is None:
                    continue
                if seg[1] == "spread":
                    for j in range(3):
                        r = (0.3 + 1.6 * ((t - seg[0]) / 1.8 + inst.phase + j / 3) % 1) * inst.height
                        rings.append((s.x, s.y - inst.height * 0.5, r, r))
                if s.piece is not None and self.water and s.piece[1] > 0:
                    u = t - seg[0] - CRACK_GROW_S
                    if u < 1.6:
                        px = s.x + m.sprite.w * 0.25 * inst.height / m.sprite.h
                        drops += splash(u, (px, WATER_Y), random.Random(i))
        return rings, drops

    def _globe_events(self, t: float, t0: float, t1: float) -> list[str]:
        info, (g0, _) = self.locate
        p = globe.paths(info, t - g0, FOCUS)
        evs = [
            shape(
                t0,
                t1,
                O_GLOBE_BG,
                poly([(0, ART_TOP), (WIDTH, ART_TOP), (WIDTH, ART_BOTTOM), (0, ART_BOTTOM)]),
                PAL["bg"],
            ),
            shape(t0, t1, O_GLOBE, p["disc"], PAL["bg"], PAL["line"], LINE_PX),
            shape(t0, t1, O_GLOBE, p["land"], PAL["bg"], PAL["line"], 1.5),
        ]
        for key_, alpha in (("marine", "60"), ("country", p["country_alpha"]), ("state", "00")):
            if p[key_]:
                evs.append(shape(t0, t1, O_GLOBE, p[key_], PAL["accent"], PAL["line"], 1.5, alpha))
        return evs

    def _tag_events(self) -> list[str]:
        """THEORY, fixed, while a theory subject is shown."""
        evs, on = [], None
        spans = frame_spans(self.a, self.b)
        for k, t0, _ in spans:
            shown = self.ghost_on(k / FPS) and not self.globe_on(k / FPS)
            if shown and on is None:
                on = t0
            if not shown and on is not None:
                evs.append(theory_tag(on, t0))
                on = None
        if on is not None:
            evs.append(theory_tag(on, self.b))
        return evs

    def _counter_events(self) -> list[str]:
        if self.spec["counter_kind"] == "none":
            return []
        palette = overlays.Palette(PAL["accent"], PAL["line"], PAL["glow"] or PAL["bg"])
        evs = overlays.count_up_events(
            self.spec["counter_kind"],
            self.spec["counter_value"],
            self.counter_t,
            self.b,
            pos=COUNTER_POS,
            font_size=COUNTER_SIZE,
            palette=palette,
        )
        # a softer halo in the darker glow colour: the number glows. Not half clear: the fade's \alpha
        # sets every alpha, so a \3a here would be overridden
        if PAL["glow"]:
            halo = f"\\bord{constants.OVERLAY_HALO_BLUR}\\blur{constants.OVERLAY_HALO_BLUR}"
            assert all(halo in e for e in evs), "counter halo changed upstream"
            bloom = f"\\bord{GLOW_BORD}\\blur{GLOW_BLUR}"
            evs = [e.replace(halo, bloom) for e in evs]
        label = self.spec.get("counter_label", "")
        if label:
            size = diagram._fit([label], COUNTER_LABEL_SIZE, COUNTER_LABEL_W)
            assert size >= constants.DIAGRAM_LABEL_MIN_PX, f"label too small: {label} at {size}px"
            x, y = COUNTER_LABEL_POS
            block = f"{{\\an5\\q2\\pos({x},{y})\\fs{size}\\1c{ass_colour(PAL['line'])}\\bord0\\shad0}}"
            evs.append(
                dialogue(
                    self.counter_t, self.b, TEXT_LAYER, block + escape_ass_text(label.upper()), CARD_STYLE
                )
            )
        return evs


def trail(m: Member, i: int, t: float, cam: Cam) -> str:
    """The groove a ground slider leaves: from its foot's back edge at the start to under its foot now,
    so the visible length is the distance slid, tapered toward the old end."""
    inst, dx = m.insts[i], slide_dx(m, t)
    if dx < 1 or state(m, i, t) is None:
        return ""
    foot, half = m.foot(inst), max(6.0, TRAIL_W * inst.height / 2)
    tail, head, y = inst.x - foot / 2, inst.x + dx - foot / 4, inst.y - half
    pts = [(tail, y - half * TRAIL_TAPER), (head, y - half), (head, y + half), (tail, y + half * TRAIL_TAPER)]
    return poly([cam(*p) for p in pts])


def rot2(r: float) -> np.ndarray:
    return np.array([[math.cos(r), -math.sin(r)], [math.sin(r), math.cos(r)]])


def affine(origin: np.ndarray, size: float, rot: float, anchor: np.ndarray, cam: Cam) -> np.ndarray:
    """2x3 map from sprite px to layer px: `anchor` lands on world `origin`, then the camera."""
    lin = rot2(rot) * size * cam.z / LAYER_DIV
    sx, sy = cam(*origin)
    off = np.array([sx, sy - ART_TOP]) / LAYER_DIV - lin @ anchor
    return np.hstack([lin, off[:, None]])


def camera_runs(cams: dict[int, Cam]) -> list[tuple[int, int, Cam]]:
    """Consecutive frames with the same camera, as (first, last, camera)."""
    runs: list[tuple[int, int, Cam]] = []
    for k in sorted(cams):
        if runs and runs[-1][1] == k - 1 and runs[-1][2].key() == cams[k].key():
            runs[-1] = (runs[-1][0], k, runs[-1][2])
        else:
            runs.append((k, k, cams[k]))
    return runs


def glow(event: str) -> str:
    """A drawing event blurred and half clear: under its sharp twin it is the accent's bloom."""
    return event.replace("\\shad0", f"\\shad0\\blur{GLOW_BLUR}\\3a&H{GLOW_ALPHA}&", 1)


def theory_tag(a: float, b: float) -> str:
    x, y = THEORY_POS
    block = (
        f"{{\\an5\\pos({x},{y})\\fs{THEORY_SIZE}\\fsp8\\1c{ass_colour(PAL['ghost'])}"
        f"\\3c{ass_colour(PAL['ghost'])}\\bord0\\shad0}}"
    )
    return dialogue(a, b, TEXT_LAYER, block + "THEORY", CARD_STYLE)


def statement(text_: str, a: float, b: float) -> list[str]:
    """diagram.statement_events in capitals (a bold headline) at up to HEADLINE_SIZE, recoloured from the
    D3 palette to PAL; never cut, and above the art zone."""
    old_text, old_acc = ass_colour(constants.DIAGRAM_TEXT_RGB), ass_colour(constants.DIAGRAM_ACCENT_RGB)
    evs = diagram._statement(
        text_.upper(),
        a,
        b,
        (HEADLINE_SIZE, constants.DIAGRAM_STATEMENT_MIN_PX),
        constants.DIAGRAM_STATEMENT_LINES,
        diagram._STATEMENT_Y,
    )
    joined = "\n".join(evs)
    assert not evs or (old_text in joined and old_acc in joined), "statement colours changed upstream"
    assert "..." not in joined, f"headline cut: {text_}"
    assert all(text_rect(e)[3] <= ART_TOP for e in evs), f"headline runs into the art: {text_}"
    return [
        e.replace(old_text, ass_colour(PAL["line"])).replace(old_acc, ass_colour(PAL["accent"])) for e in evs
    ]


# ---------- checks ----------


def secs(stamp: str) -> float:
    h, m, s = stamp.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def check_events(evs: list[str], a: float, b: float, where: str, counter: str | None) -> None:
    for e in evs:
        s, t = (secs(x) for x in e.split(",")[1:3])
        assert a - 1 / FPS <= s <= t <= b + 1 / FPS, f"{where}: event outside {a:.2f}..{b:.2f}: {e[:80]}"
        assert not any(ord(ch) < 0x20 for ch in e), f"{where}: control character: {e[:80]}"
    if counter:
        shown = [e.split("}", 1)[1] for e in evs if "\\move(" in e and "\\p1" not in e]
        nums = [float(re.sub(r"[^\d.]", "", s.replace(",", "")) or 0) for s in shown]
        assert nums == sorted(nums), f"{where}: counter goes down: {shown}"
        assert shown and shown[-1] == counter, f"{where}: counter ends on {shown[-1:]}"


def check_camera(sc: Scene, where: str) -> None:
    """No camera move while nothing has moved in the last STILL_LOOKBACK_S; no shot over SHOT_MAX_S."""
    for sh in sc.shots:
        assert sh.t1 - sh.t0 <= SHOT_MAX_S + 1e-6, f"{where}: shot {sh.kind} {sh.t1 - sh.t0:.2f}s"
        if sh.kind in ("pull_out", "follow") and not sh.auto:
            assert sh.target and moving(sh.target, sh.t0, 0.5), (
                f"{where}: {sh.kind} at {sh.t0:.2f}s on a still subject"
            )
    keys = sorted(sc.cams)
    for k0, k1 in zip(keys, keys[1:], strict=False):
        c0, c1 = sc.cams[k0], sc.cams[k1]
        if k1 != k0 + 1 or any(abs(sh.t0 * FPS - k1) < 1.0 for sh in sc.shots):
            continue  # a cut
        jump = abs(c1.z - c0.z) * 500 + abs(c1.cx - c0.cx) + abs(c1.cy - c0.cy)
        if jump <= CAM_EPS:
            continue
        t = k1 / FPS
        lb = max(sc.a, t - STILL_LOOKBACK_S)
        assert any(moving(m, lb, t - lb + 1e-3) for m in sc.members), (
            f"{where}: camera moves at {t:.2f}s with no subject moving"
        )


def check_cues(sc: Scene, times: dict, where: str) -> None:
    """Every beat cuts to its own shot within one frame of its cue word, never hidden under the globe or
    shifted to a later moment, and the globe lights its place up within one frame of the locate cue."""
    cuts = [sh.t0 for sh in sc.shots if not sh.auto and sh.kind != "globe"]
    for t, bt in zip(times["beats"], sc.spec["beats"], strict=True):
        assert any(abs(c - t) <= 1 / FPS for c in cuts), (
            f"{where}: beat {bt['cue']!r} at {t:.2f}s gets no shot of its own (under the globe?)"
        )
    if sc.locate:
        info, (g0, _) = sc.locate
        lit = g0 + globe.highlight_at(info)
        assert abs(lit - times["locate"]) <= 1 / FPS, (
            f"{where}: globe lights {sc.spec['locate']['place']} at {lit:.2f}s, cue at {times['locate']:.2f}s"
        )


def inst_rect(m: Member, inst: Inst, s: State, cam: Cam) -> Rect:
    """Screen box of an instance at state `s`, with its shadow and its crack piece's drop."""
    w, h = m.width(inst) * s.scale, inst.height * s.scale
    c, si = math.cos(s.rot), math.sin(s.rot)
    pts = [(s.x + dx * c - dy * si, s.y + dx * si + dy * c) for dx in (-w / 2, w / 2) for dy in (-h, 0.0)]
    pts.append((s.x, s.y + (s.piece[1] if s.piece else 0.0)))
    if m.place in SHADOW_PLACES:
        sw = SHADOW_W * m.foot(inst) * s.scale
        pts.append((s.x, inst.y + sw * sprites.SHADOW_SIZE[1] / sprites.SHADOW_SIZE[0] / 2))
    xs, ys = zip(*(cam(*p) for p in pts), strict=True)
    return min(xs), min(ys), max(xs), max(ys)


def check_layout(sc: Scene, where: str) -> None:
    """At every frame, every shown instance as laid out (the wide camera) ends above ART_BOTTOM, so no
    subject, shadow or grid icon is cut by the caption band. Moves that bring a subject in or take part
    of it out through the frame edge (a fall, a rise, a crack piece's drop) count where it stands."""
    for k in sc.cams:
        t = k / FPS
        for m in sc.members:
            seg = m.seg_at(t)
            entering = seg is not None and seg[1] in ENTERS
            for i, inst in enumerate(m.insts):
                s = state(m, i, t)
                if s is None or s.scale <= 0.01:
                    continue
                y = inst.y if entering else s.y
                laid = State(s.x, y, s.scale, s.rot, s.tone, s.crack, None)
                bottom = inst_rect(m, inst, laid, WIDE)[3]
                assert bottom <= ART_BOTTOM, f"{where}: {m.id} ends at y {bottom:.0f} at {t:.2f}s"


def text_rect(e: str) -> Rect | None:
    """Box of a positioned text event: measured width, CAP_LINE x size high, plus its border."""
    text = e.split(",", 9)[9]
    pos = re.search(r"\\(?:pos|move)\(([\d.]+),([\d.]+)", text)
    if "\\p1" in text or pos is None:
        return None
    size = int(m.group(1)) if (m := re.search(r"\\fs(\d+)", text)) else constants.CAPTION_FONT_SIZE
    bord = float(m.group(1)) if (m := re.search(r"\\bord([\d.]+)", text)) else 0.0
    w = diagram._px(re.sub(r"\{[^}]*\}", "", text), size)
    x, y, h = float(pos.group(1)), float(pos.group(2)), size * CAP_LINE / 2 + bord
    return x - w / 2 - bord, y - h, x + w / 2 + bord, y + h


def event_rect(e: str) -> Rect:
    """Where an art event can draw: its clip for a drawing, else its text box."""
    if "\\p1" in e:
        m = re.search(r"\\clip\(([\d.]+),([\d.]+),([\d.]+),([\d.]+)\)", e)
        assert m, f"drawing with no clip: {e[:80]}"
        return tuple(float(v) for v in m.groups())
    r = text_rect(e)
    assert r, f"text with no position: {e[:80]}"
    return r


def overlaps(p: Rect, q: Rect) -> bool:
    return p[0] < q[2] and q[0] < p[2] and p[1] < q[3] and q[1] < p[3]


def check_band(scenes: list[Scene], under: str, over: str, captions: str, where: str) -> None:
    """No caption box meets any art at any frame: a sprite (through the camera, cut at the sprite layer's
    edges), a shadow, the ground, a grid, a particle, the globe, the counter, its label or the headline.
    Captions also stay inside the platform safe zone."""
    caps = caption_rects(captions)
    for _, _, c in caps:
        assert c[3] <= constants.SAFE_BOTTOM_PX, f"{where}: caption below the safe zone: {c}"
    layer = (0.0, float(ART_TOP), float(WIDTH), float(ART_TOP + LAYER_H))
    for e in [ln for ln in (under + over).splitlines() if ln.startswith("Dialogue:")]:
        a, b, r = secs(e.split(",")[1]), secs(e.split(",")[2]), event_rect(e)
        hit = next((c for ca, cb, c in caps if ca < b and a < cb and overlaps(c, r)), None)
        assert hit is None, f"{where}: caption {hit} meets art {r} at {a:.2f}s: {e[:80]}"
    for ca, cb, c in caps:
        for sc in scenes:
            for k in (k for k in sc.cams if ca <= k / FPS < cb):
                t, cam = k / FPS, sc.cams[k]
                if sc.globe_on(t):
                    continue
                for m in sc.members:
                    for i, inst in enumerate(m.insts):
                        s = state(m, i, t)
                        if s is None or s.scale <= 0.01:
                            continue
                        x0, y0, x1, y1 = inst_rect(m, inst, s, cam)
                        drawn = (max(x0, layer[0]), max(y0, layer[1]), min(x1, layer[2]), min(y1, layer[3]))
                        assert not overlaps(c, drawn), (
                            f"{where}: caption {c} meets {m.id} {drawn} at {t:.2f}s"
                        )


# ---------- build ----------


def sprite_loader(cast: list[dict], folder: Path | None, keyed: Path | None, report: list) -> callable:  # noqa: ANN001
    loaded: dict[str, sprites.Sprite] = {}
    prompts = {c["id"]: c["prompt"] for c in cast}

    def get(cast_id: str) -> sprites.Sprite:
        if cast_id not in loaded:
            jpeg = folder / sprite_name(prompts[cast_id]) if folder else None
            sp, rep = sprites.load(jpeg, cast_id, keyed)
            loaded[cast_id] = sp
            report.append(rep)
        return loaded[cast_id]

    return get


def drop_members(scene: dict, times: dict, gone: set[str]) -> tuple[dict, dict, list[dict]]:
    """The scene without the members whose sprite failed, nor their beats. Cues are resolved on the full
    beat list first, so the kept beats keep their times."""
    lost = [m["id"] for m in scene["members"] if m["id"] in gone]
    if not lost:
        return scene, times, []
    members = [m for m in scene["members"] if m["id"] not in gone]
    assert members, f"no member left: every sprite failed ({lost})"
    kept = [(t, b) for t, b in zip(times["beats"], scene["beats"], strict=True) if b["subject"] not in gone]
    report = [{"member": i, "beats": [b["cue"] for b in scene["beats"] if b["subject"] == i]} for i in lost]
    return (
        {**scene, "members": members, "beats": [b for _, b in kept]},
        {**times, "beats": [t for t, _ in kept]},
        report,
    )


def build(
    spec: dict,
    script: Script,
    timings: list[WordTiming],
    windows: list[tuple[float, float]],
    sprite_of,  # noqa: ANN001
    gone: set[str],
) -> tuple[list[Scene], str, str, dict]:
    """Every scene built and checked; members in `gone` (failed sprites) are dropped with their beats."""
    words = [norm(w) for w in script.narration_words()]
    scenes, under, over = [], [], []
    info: dict = {"cues": [], "shots": [], "dropped": [], "trail_px": []}
    ranges = word_ranges(script)
    for i, (s, sc, (a, b)) in enumerate(zip(spec["scenes"], script.scenes, windows, strict=True)):
        where = f"scene {i + 1}"
        times = cue_times(s, words, ranges[i], timings, where)
        kept, kept_times, lost = drop_members(s, times, gone)
        scene = Scene(kept, sc.on_screen_text, a, b, kept_times, sprite_of, seed=i)
        check_camera(scene, where)
        check_cues(scene, kept_times, where)
        check_layout(scene, where)
        u, o = scene.under_events(), scene.over_events()
        check_events(u + o, a, b, where, s.get("counter_value") if s["counter_kind"] != "none" else None)
        under += u
        over += o
        scenes.append(scene)
        info["dropped"] += [{"scene": i + 1, **d} for d in lost]
        info["cues"].append(
            [
                [bt["cue"], round(t, 2)] + (["dropped"] if bt["subject"] in gone else [])
                for bt, t in zip(s["beats"], times["beats"], strict=True)
            ]
            + ([[f"locate:{s['locate']['cue']}", round(times["locate"], 2)]] if "locate" in s else [])
        )
        info["shots"].append([[sh.kind, round(sh.t1 - sh.t0, 2), sh.auto] for sh in scene.shots])
        info["trail_px"].append(
            round(max((slide_dx(m, b) for m in scene.members if m.place == "ground"), default=0.0))
        )
    info["events_under"], info["events_over"] = len(under), len(over)
    info["longest_shot_s"] = max(d for sc in info["shots"] for _, d, _ in sc)
    return scenes, header() + "\n".join(under) + "\n", header() + "\n".join(over) + "\n", info


def layer_frames(scenes: list[Scene], n_frames: int, every: int = 1):  # noqa: ANN201
    """The sprite layer, frame by frame, as premultiplied RGBA bytes."""
    h, w = LAYER_H // LAYER_DIV, WIDTH // LAYER_DIV
    for k in range(0, n_frames, every):
        layer = np.zeros((h, w, 4), np.float32)
        sc = next((s for s in scenes if k in s.cams), None)
        if sc is not None:
            sc.draw_layer(layer, k)
        yield k, layer


def coverage() -> dict:
    """Every place, motion, camera and frame, a crack in water, a grid, each globe kind and each counter
    format, built and checked with synthetic sprites, so no path is first reached after the freeze."""
    motions, cams_ = BEAT_ENUMS["motion"], BEAT_ENUMS["camera"]
    places = [
        ("globe_state", "California"),
        ("globe_country", "Antarctica"),
        ("globe_marine", "South Pacific Ocean"),
    ]
    counters = [
        ("counter", "3,219", "kilometres apart"),
        ("percent", "95%", "still unexplored"),
        ("counter", "224 m", "meters"),
        ("none", "", ""),
    ]
    synthetic = {}

    def sprite_of(cast_id: str) -> sprites.Sprite:
        if cast_id not in synthetic:
            synthetic[cast_id] = synthetic_sprite(cast_id)
        return synthetic[cast_id]

    total, t, timed, scenes, dropped = 0, 0.0, 0.0, [], 0
    for i in range(max(len(motions), 12)):
        members = [
            {
                "id": f"m{i}_{j}_{['rock', 'ice', 'ship', 'blob'][(i + j) % 4]}",
                "place": PLACES[(i + j) % len(PLACES)],
                "count": (1, 60, 3, 2)[(i + j) % 4],
                "accent": j == i % 2,
            }
            for j in range(3)
        ]
        beats = [
            {
                "cue": "x",
                "camera": cams_[(i + j) % len(cams_)],
                "subject": members[j % 3]["id"],
                "motion": motions[(i + j) % len(motions)],
                "frame": "theory" if (i + j) % 4 == 3 else "fact",
            }
            for j in range(4)
        ]
        kind, value, label = counters[i % 4]
        scene = {
            "ground": ENUMS["ground"][i % len(ENUMS["ground"])],
            "particles": ENUMS["particles"][i % len(ENUMS["particles"])],
            "members": members,
            "beats": beats,
            "counter_kind": kind,
            "counter_value": value,
            "counter_label": label,
        }
        if i == 3:
            scene["ground"] = "water"
            beats[1].update(motion="crack", subject=members[1]["id"])
            members[1]["place"] = "on_water"
        if i % 5 == 4:
            scene.update(grid_rows=10, grid_cols=10, grid_fill=95, members=members[:1])
            for bt in beats:
                bt.update(subject=members[0]["id"], frame="fact", camera="wide")
        if scene["ground"] == "ice":  # ice cracks into panels that push a ground member
            members[0]["place"] = "ground"
            beats[0].update(motion="shove", subject=members[0]["id"])
        place = {m["id"]: m["place"] for m in scene["members"]}
        for bt in beats:
            if bt["motion"] == "shove" and (scene["ground"] != "ice" or place[bt["subject"]] != "ground"):
                bt["motion"] = "slide"
            if bt["motion"] == "still" and bt["camera"] in ("pull_out", "follow"):  # the check forbids it
                bt["camera"] = "detail"
        dur = 12.0 if i % 2 == 0 else 4.0
        times = {"beats": [t + dur * (j + 1) / 6 for j in range(4)], "counter": t + 0.5}
        if i < 3:
            scene["locate"] = {"place": places[i][1], "cue": "x"}
            times["locate"] = t + 0.3
        # scene 6 drops its failed (blob) member and that member's middle beat; the others keep their cuts
        gone = {m["id"] for m in members if not sprite_of(m["id"]).real} if i == 6 else set()
        scene, times, lost = drop_members(scene, times, gone)
        dropped += len(lost)
        sc = Scene(scene, "Coverage scene text", t, t + dur, times, sprite_of, seed=i)
        check_camera(sc, f"coverage {i}")
        check_layout(sc, f"coverage {i}")
        if i >= 3:  # the first three scenes' fake globe cues do not line up
            check_cues(sc, times, f"coverage {i}")
        evs = sc.under_events() + sc.over_events()
        check_events(evs, t, t + dur, f"coverage {i}", value or None)
        total, t = total + len(evs), t + dur
        scenes.append(sc)
    assert dropped and any(s.ice and s.ice.crack_t is not None for s in scenes), (
        "coverage missed drop or shove"
    )
    started = time.perf_counter()
    n = 0
    for _, _ in layer_frames(scenes, round(t * FPS), every=7):
        n += 1
    timed = (time.perf_counter() - started) / max(n, 1)
    real = sum(s.real for s in synthetic.values())
    return {
        "scenes": len(scenes),
        "events": total,
        "layer_ms_per_frame": round(timed * 1000, 1),
        "synthetic_sprites_keyed": real,
        "synthetic_fallbacks": len(synthetic) - real,
        "members_dropped": dropped,
    }


def synthetic_sprite(cast_id: str) -> sprites.Sprite:
    """A green-key image of a round 1 glyph, with JPEG-like noise, through the real key and checks. Ids
    containing 'blob' are drawn touching the border, so the key check fails and the fallback runs."""
    img = sprites.glyph_image(sprites.glyph_for(cast_id))
    img += np.random.default_rng(len(cast_id)).normal(0, 6, img.shape).astype(np.float32)
    if "blob" in cast_id:
        img = img[int(img.shape[0] * 0.6) :]
    alpha, line, checks = sprites.key(np.clip(img, 0, 255))
    if not checks["ok"]:
        alpha, line, _ = sprites.key(sprites.glyph_image(sprites.glyph_for("blob")))
    alpha, line = sprites.crop(alpha, line)
    return sprites.Sprite(alpha, line, cast_id, checks["ok"])


def freeze_report() -> dict:
    """No freeze.sha means not frozen yet (tuning); one present must show an empty diff of spike/toon/*.py."""
    if not FREEZE_FILE.is_file():
        return {"sha": None, "diff": None, "ok": True, "frozen": False}
    sha = FREEZE_FILE.read_text(encoding="utf-8").strip()
    diff = subprocess.run(
        ["git", "diff", "--stat", sha, "--", "spike/toon/*.py"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    ).stdout
    return {"sha": sha, "diff": diff, "ok": diff == "", "frozen": True}


# ---------- voice, captions ----------


def scene_starts(script: Script, timings: list[WordTiming]) -> list[float]:
    """Scene 1 starts at 0 and holds the hook; scene k starts at its first word; the last holds the loop."""
    return [0.0] + [timings[lo].start for lo, _ in word_ranges(script)[1:]]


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


def caption_rects(ass: str) -> list[tuple[float, float, Rect]]:
    """(start, end, box) of each caption event: its measured width, and two lines high when wider than
    the safe zone (libass wraps it), CAP_LINE x the font size a line, centred on the event's position."""
    safe = constants.SAFE_RIGHT_PX - constants.SAFE_LEFT_PX
    out = []
    for ln in ass.splitlines():
        if not ln.startswith("Dialogue:"):
            continue
        fields = ln.split(",", 9)
        pos = re.search(r"\\pos\(([\d.]+),([\d.]+)\)", fields[9])
        assert pos, f"caption with no position: {ln[:80]}"
        x, y = float(pos.group(1)), float(pos.group(2))
        width = diagram._px(re.sub(r"\{[^}]*\}", "", fields[9]), constants.CAPTION_FONT_SIZE)
        w, h = min(width, safe), (1 if width <= safe else 2) * constants.CAPTION_FONT_SIZE * CAP_LINE
        out.append((secs(fields[1]), secs(fields[2]), (x - w / 2, y - h / 2, x + w / 2, y + h / 2)))
    return out


def band_captions(ass: str) -> str:
    """build_ass output as plain word captions in the caption band: PAL text with no box, outline or
    shadow (the band holds no art, so the text sits on the bare background), the accent as the word
    highlight."""
    text = f"&H00{PAL['text'][4:6]}{PAL['text'][2:4]}{PAL['text'][0:2]}"
    old_style = f"{WHITE},{WHITE},{BLACK},{BLACK},1,0,0,0,100,100,0,0,1,6,0,5"
    new_style = f"{text},{text},{BLACK},{BLACK},1,0,0,0,100,100,0,0,1,0,0,5"
    assert ass.count(old_style) == 1, "caption style changed upstream"
    return ass.replace(old_style, new_style).replace(f"{HIGHLIGHT}&", ass_colour(PAL["accent"]))


# ---------- FFmpeg ----------


def render_args(
    under: Path, over: Path, captions: Path, voice: Path, out: Path, measured: dict[str, str], n_frames: int
) -> list[str]:
    fonts = f":fontsdir={compose.subtitles_filter_value(ROOT / FONTS_DIR)}"

    def subs(p: Path) -> str:
        return f"subtitles=filename={compose.subtitles_filter_value(p)}{fonts}"

    lw, lh = WIDTH // LAYER_DIV, LAYER_H // LAYER_DIV
    scale = f"scale={WIDTH}:{LAYER_H}," if LAYER_DIV != 1 else ""
    graph = (
        f"[0:v]{subs(under)}[u];[1:v]{scale}format=rgba[s];"
        f"[u][s]overlay=0:{ART_TOP}:eof_action=pass[o];"
        f"[o]{subs(over)},{subs(captions)}[v]"
    )
    loud = f"loudnorm=I={constants.LOUDNESS_LUFS:g}:TP={constants.TRUE_PEAK_DBTP:g}"
    loud += "".join(f":{k}={v}" for k, v in measured.items()) + ":linear=true"
    return [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"color=c=0x{PAL['bg']}:s={WIDTH}x{HEIGHT}:r={FPS}:d={n_frames / FPS:.4f}",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgba",
        "-s",
        f"{lw}x{lh}",
        "-r",
        str(FPS),
        "-i",
        "pipe:0",
        "-i",
        str(voice),
        "-filter_complex",
        graph,
        "-map",
        "[v]",
        "-map",
        "2:a",
        "-af",
        loud,
        "-frames:v",
        str(n_frames),
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-r",
        str(FPS),
        "-c:a",
        "aac",
        "-b:a",
        constants.AUDIO_BITRATE,
        "-ar",
        str(constants.AUDIO_SAMPLE_RATE_HZ),
        str(out),
    ]


def straight_bytes(layer: np.ndarray) -> bytes:
    """The premultiplied layer as straight-alpha RGBA bytes: FFmpeg's default overlay blend, which keeps a
    clear pixel clear on a yuv main stream."""
    out = np.clip(layer, 0, 255)
    edge = (out[..., 3] > 0) & (out[..., 3] < 254.5)  # only soft edges differ: opaque and clear already match
    px = out[edge]
    px[:, :3] *= 255 / px[:, 3:]
    out[edge] = np.minimum(px, 255)
    return out.astype(np.uint8).tobytes()


def render_ffmpeg(scenes: list[Scene], files: dict[str, Path], out: Path, n_frames: int, log: Path) -> dict:
    """Loudnorm pass 1, then one FFmpeg call fed the sprite layer on stdin. Returns timing numbers."""
    measure = subprocess.run(
        compose.build_measure_args(files["voice"]),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=constants.COMPOSE_TIMEOUT_S,
        check=True,
    )
    measured = compose.parse_loudnorm_json(measure.stderr)
    args = render_args(
        files["under"], files["over"], files["captions"], files["voice"], out, measured, n_frames
    )
    started, layer_s = time.perf_counter(), 0.0
    with log.open("w", encoding="utf-8") as err:
        proc = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=err)
        assert proc.stdin is not None
        try:
            for _, layer in layer_frames(scenes, n_frames):
                t0 = time.perf_counter()
                data = straight_bytes(layer)
                layer_s += time.perf_counter() - t0
                proc.stdin.write(data)
                if time.perf_counter() - started > constants.COMPOSE_TIMEOUT_S:
                    raise TimeoutError("sprite layer render over COMPOSE_TIMEOUT_S")
            proc.stdin.close()
            code = proc.wait(timeout=constants.COMPOSE_TIMEOUT_S)
        except BaseException:
            proc.kill()
            raise
    tail = log.read_text(encoding="utf-8", errors="replace")[-1500:]
    assert code == 0 and out.is_file() and out.stat().st_size > 0, f"ffmpeg exited {code}: {tail}"
    return {"compose_s": round(time.perf_counter() - started, 2), "layer_convert_s": round(layer_s, 2)}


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


def fill_box(img: np.ndarray) -> dict:
    """Non-background bounding box of a half-size frame, in full-size px, inside the art zone."""
    top = ART_TOP // 2
    bg = sprites.rgb(PAL["bg"]).astype(np.int32)
    mask = np.abs(img[top : ART_BOTTOM // 2].astype(np.int32) - bg).sum(axis=2) > 60
    ys, xs = np.nonzero(mask)
    if not len(xs):
        return {"box": None, "width_share": 0.0}
    box = [int(xs.min()) * 2, (int(ys.min()) + top) * 2, int(xs.max()) * 2 + 1, (int(ys.max()) + top) * 2 + 1]
    return {"box": box, "width_share": round((box[2] - box[0]) / WIDTH, 3)}


def evidence(video: Path, tag: str, windows: list[tuple[float, float]], out: Path) -> list[dict]:
    """`<tag>_shots.png` (one settled frame per scene), an 8-frame strip per scene, fill per settled
    frame, and the black share of the first and last columns (lessons 2026-12-03)."""
    settled = [grab(video, b - 0.4) for _, b in windows]
    write_png(out / f"{tag}_shots.png", np.concatenate([f[::2, ::2] for f in settled], 1))
    report = []
    for i, (a, b) in enumerate(windows):
        gap = min(STRIP_GAP_S, max(0.05, (b - a - 0.4) / STRIP_N))
        frames = [grab(video, a + 0.3 + k * gap) for k in range(STRIP_N)]
        write_png(out / f"{tag}_strip_s{i + 1}.png", np.concatenate([f[::2, ::2] for f in frames], 1))
        edge = settled[i][:, [0, -1]].astype(np.int32).sum(axis=2) < 60
        above = np.median(settled[i][ART_TOP // 2 - 12 : ART_TOP // 2 - 2, 2:40].reshape(-1, 3), 0)
        below = np.median(settled[i][ART_TOP // 2 + 2 : ART_TOP // 2 + 12, 2:40].reshape(-1, 3), 0)
        report.append(
            {
                "scene": i + 1,
                "fill": fill_box(settled[i]),
                "edge_black_share": round(float(edge.mean()), 4),
                "bg_step": [int(x) for x in below - above],  # sprite layer top edge: 0 means no seam
                "changed_px_per_step": [
                    int(np.count_nonzero(np.any(frames[k] != frames[k - 1], axis=2)))
                    for k in range(1, STRIP_N)
                ],
            }
        )
    return report


def probe(path: Path) -> dict[str, float]:
    out = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "stream=codec_type,duration:format=duration",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        timeout=120,
        check=True,
    ).stdout
    data = json.loads(out)
    streams = {s["codec_type"]: float(s["duration"]) for s in data["streams"]}
    return {**streams, "container": float(data["format"]["duration"])}


# ---------- run ----------


def render_video(
    tag: str,
    spec_name: str,
    div: int,
    palette: str | None,
    out: Path,
    dry: bool,
    sprite_dir: Path | None,
    voices: dict,
) -> dict:
    global LAYER_DIV
    LAYER_DIV = div
    spec, script = load_spec(spec_name)
    palette = palette or spec.get("palette", "A")
    sprites.use_palette(palette)  # before any sprite is built: sprites cache their colours
    folder = out / script.id
    folder.mkdir(parents=True, exist_ok=True)
    if script.id not in voices:
        voices[script.id] = voice_for(script, folder, dry)
    timings, voice_s = voices[script.id]
    starts = scene_starts(script, timings)
    windows = list(zip(starts, [*starts[1:], voice_s], strict=True))
    sprite_report: list[dict] = []
    keyed = None if dry else out / "keyed"
    sprite_of = sprite_loader(spec["cast"], sprite_dir, keyed, sprite_report)
    # a failed sprite drops its member; the glyphs stay only in the dry run, which has no real sprites
    gone = set() if dry else {c["id"] for c in spec["cast"] if not sprite_of(c["id"]).real}
    scenes, under, over, info = build(spec, script, timings, windows, sprite_of, gone)
    n_frames = round(voice_s * FPS)
    files = {
        "under": folder / "under.ass",
        "over": folder / "over.ass",
        "captions": folder / f"captions_{tag}.ass",
        "voice": folder / "voice.wav",
    }
    files["under"].write_text(under, encoding="utf-8")
    files["over"].write_text(over, encoding="utf-8")
    captions = band_captions(build_ass(timings))
    check_band(scenes, under, over, captions, tag)
    files["captions"].write_text(captions, encoding="utf-8")
    record: dict = {
        "tag": tag,
        "script": script.id,
        "palette": palette,
        "layer_div": div,
        "voice_s": round(voice_s, 2),
        "frames": n_frames,
        "events_under": info["events_under"],
        "events_over": info["events_over"],
        "under_mb": round(len(under.encode()) / 1e6, 2),
        "over_mb": round(len(over.encode()) / 1e6, 2),
        "spec_chars": len(
            json.dumps({"cast": spec["cast"], "scenes": spec["scenes"]}, separators=(",", ":"))
        ),
        "windows": [[round(a, 2), round(b, 2)] for a, b in windows],
        "cues": info["cues"],
        "dropped": info["dropped"],
        "trail_px": info["trail_px"],
        "shots": info["shots"],
        "longest_shot_s": info["longest_shot_s"],
        "sprites": sprite_report,
        "sprites_real": sum(r["real"] for r in sprite_report),
        "sprites_fallback": sum(not r["real"] for r in sprite_report),
    }
    if dry:
        started, n = time.perf_counter(), 0
        ink = sprites.rgb(PAL["line"])
        inked = False  # the sprites' line colour is the palette's: no colour left over from another
        for _, layer in layer_frames(scenes, n_frames, every=10):
            straight_bytes(layer)
            n += 1
            solid = layer[layer[..., 3] > 254.5]
            inked = inked or bool((np.abs(solid[:, :3] - ink).max(axis=1) < 2).any())
        record["dry_layer_ms_per_frame"] = round((time.perf_counter() - started) / n * 1000, 1)
        assert inked, f"{tag}: no sprite line in palette {palette}'s line colour {PAL['line']}"
        return record
    timing = render_ffmpeg(scenes, files, out / f"{tag}.mp4", n_frames, out / "logs" / f"{tag}.log")
    streams = probe(out / f"{tag}.mp4")
    gap = abs(streams["container"] - voice_s)
    record.update(
        timing,
        budget_share=round(timing["compose_s"] / RENDER_BUDGET_S, 3),
        mp4_mb=round((out / f"{tag}.mp4").stat().st_size / 1e6, 2),
        streams=streams,
        container_gap_s=round(gap, 3),
        video_gap_s=round(abs(streams.get("video", 0) - voice_s), 3),
        sync_ok=gap <= constants.DURATION_MATCH_TOLERANCE_S,
    )
    try:
        record["evidence"] = evidence(out / f"{tag}.mp4", tag, windows, out)
    except (AssertionError, OSError, subprocess.SubprocessError) as exc:  # keep the cost numbers
        record["evidence_error"] = f"{type(exc).__name__}: {str(exc)[-800:]}"
    return record


def main(argv: list[str]) -> int:
    out, dry = Path(argv[0]), "--dry" in argv
    sprite_dir = Path(argv[argv.index("--sprites") + 1]) if "--sprites" in argv else None
    (out / "logs").mkdir(parents=True, exist_ok=True)
    paint = sprite_dir / "paint.json" if sprite_dir else None
    summary: dict = {
        "budget_s": RENDER_BUDGET_S,
        "voice": constants.VOICE_NAME,
        "speed": constants.VOICE_SPEED,
        "dry": dry,
        "freeze": freeze_report(),
        "coverage": coverage(),
        "paint": json.loads(paint.read_text(encoding="utf-8")) if paint and paint.is_file() else None,
        "videos": [],
    }
    failed, voices = not summary["freeze"]["ok"], {}
    for tag, spec_name, div, palette in VIDEOS:
        if not (HERE / spec_name).is_file():
            summary["videos"].append({"tag": tag, "skipped": f"{spec_name} not written yet"})
            continue
        try:
            record = render_video(tag, spec_name, div, palette, out, dry, sprite_dir, voices)
        except (AssertionError, RuntimeError, OSError, ValueError, subprocess.SubprocessError) as exc:
            failed, record = True, {"tag": tag, "error": f"{type(exc).__name__}: {str(exc)[-1500:]}"}
        summary["videos"].append(record)
        (out / "results.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
        print(
            tag,
            record.get("events_under"),
            record.get("events_over"),
            record.get("compose_s", "-"),
            record.get("budget_share", "-"),
            record.get("sync_ok", "-"),
            record.get("sprites_real"),
            record.get("sprites_fallback"),
            "dropped",
            [d["member"] for d in record.get("dropped", [])],
            record.get("error", "")[:300],
            flush=True,
        )
    (out / "results.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print("freeze", summary["freeze"], "coverage", summary["coverage"], flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

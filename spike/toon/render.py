"""Throwaway p3d-toon-round2 (never merged): Flux line-art sprites animated by code, cued on spoken
words, with camera beats, a globe locator and theory visuals. Round 1 (sha 2983a0d) is the lineage:
frame spans, the statement, counters, the grid, dark captions and results.json come from it.

Usage: python -m spike.toon.render OUT_DIR [--dry] [--sprites DIR]
--dry uses fake word timings, fallback or synthetic sprites, and runs every check with no FFmpeg,
Kokoro or alignment; it also times the sprite layer on every 10th frame.
--sprites DIR holds the paint job's JPEGs (named by paint_sprites.sprite_name); missing ones fall back
to the round 1 glyphs, counted separately.

Layers, back to front, in one FFmpeg call: the D1 background, under.ass (ground, trails, grid cells),
the numpy sprite layer (straight RGBA on stdin, the whole frame), over.ass (particles, rings,
splash, globe, calendar, counter, THEORY tag, statement) and the plain outlined word captions over the
art. The video is bounded to round(voice_s x FPS) frames.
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
from pipeline.factcheck import normalise
from pipeline.render import compose
from pipeline.render.captions_ass import BLACK, HIGHLIGHT, WHITE, build_ass, escape_ass_text
from pipeline.render.captions_ass import POS_X as CAP_X
from pipeline.render.captions_ass import POS_Y as CAP_POS_Y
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
    ("CH", "clever-hans.spec.json", 1, "A"),
]

# round 5: the art (sprite layer, ground, water, particles, camera) fills the whole frame again; the
# headline and the word captions are plain outlined text on top of it. Top to bottom: the headline (over
# HEADLINE_BOTTOM), a counter's number and label (over COUNTER_CLEAR_Y), the subjects (their bodies over
# SUBJECT_BOTTOM in the wide shot, their centres over CAPTION_TOP in every shot), then the captions.
HEADLINE_BOTTOM = 470
CAP_LINE = 1.2  # caption line height x font size
CAP_Y = int(constants.SAFE_BOTTOM_PX - CAP_LINE * constants.CAPTION_FONT_SIZE)  # a two-line caption fits
CAPTION_TOP = CAP_Y - CAP_LINE * constants.CAPTION_FONT_SIZE
SUBJECT_BOTTOM = 1200
CAP_BORD, HEAD_BORD, LABEL_BORD = 4, 5, 3  # outline px in PAL["bg"], for legibility over the art
LAYER_DIV = 1  # set per video from VIDEOS before its build
FOCUS = (540.0, 810.0)  # the camera's centre; the home camera is world == screen, shifted by Scene.fit
WORLD_BOTTOM = HEIGHT + 400  # ground, water and ice run this far down, under any camera
HORIZON_Y, WATER_Y = 740, 780
IN_WATER_GAP = 40  # an in-water subject's top sits this far under the surface
GROUND_BAND = (880, 1150)
SKY_Y = 700  # a sky sprite stays under the headline
BOX = (470, 1150)  # focus box: subjects are framed in it
PLACE_ORDER = ["sky", "horizon", "ground", "in_water", "on_water"]
PLACE_HEIGHT = {"sky": 230, "horizon": 280, "ground": 330, "in_water": 340, "on_water": 200}
X_RANGE = (90.0, 990.0)
SHOT_MAX_S = 3.5
DETAIL_Z, FOLLOW_Z, FOLLOW_TAU, PULL_S = 2.4, 1.6, 0.35, 2.0
ZOOM_STEP = 0.9  # round 10: a shot that cannot keep its subject whole and clear retries this much wider
APPEAR_S = 0.4
ENTERS = {"fall": 1.0, "rise": 1.2}  # motions that bring a subject in from off frame, and their s
SLIDES = ("slide", "shove")  # every slide goes left to right, so trails run to the left
SLIDE_ROOM = 0.3  # share of its span a sliding member leaves free on its right, to slide into
EDGE_PX = 30  # round 9: a slider stops with its front edge this far inside X_RANGE, not the frame edge
TRAIL_W, TRAIL_TAPER = 0.14, 0.5  # x height; tail width share
CRACK_GROW_S, CRACK_DROP_S, CRACK_TILT = 0.8, 1.4, 0.45
# trails are PAL["trail"], a groove with line edges (a solid dark band merged with the rock's outline);
# ice is a translucent PAL["ice"] sheet (whitish vanishes on the D1 background), panel edges, glints
ICE_GLINT, ICE_ALPHA = "FFFFFF", "60"
ICE_X = (-200.0, WIDTH + 200.0)
ICE_PANEL_MIN, ICE_JITTER, ICE_COLLAR = 180.0, 18.0, 0.07  # collar height x instance height
SHAKE_PX = 5
DRIFT_X = 0.12  # a drift's sway either way, x the instance's height (less where X_RANGE is closer)
MOVE_EPS, CAM_EPS, STILL_LOOKBACK_S = 0.5, 1.0, 0.5
LINE_PX = 3
# round 3: the number is the focus of a fact scene, big and centred under the headline; the art of a
# counter scene (a grid, a hero) starts below COUNTER_CLEAR_Y. Round 5: the label sits clear of the
# number's box with its halo (check_overlays), and no subject rises behind either
COUNTER_POS, COUNTER_SIZE, DELAY_S = (540, 560), 170, 0.4
COUNTER_LABEL_POS, COUNTER_LABEL_SIZE, COUNTER_LABEL_W = (540, 702), 44, 820
COUNTER_CLEAR_Y = 740
# owner, round 6: in a grid scene the label sits beside the number, ROW_GAP px apart, the pair centred in
# the safe zone, so the grid starts under the number's box with its halo, GRID_GAP px lower
ROW_GAP, GRID_GAP = 40, 10
# where Scene.clear keeps subjects out of, through every camera: the caption zone for their centre boxes,
# and, in a counter scene, everything from the frame top down to the scene's top line for their bodies
# (the count-up \move takes the number's box above COUNTER_POS[1] - 120; round 6 found a ship at 426)
CAPTION_ZONE = (constants.SAFE_LEFT_PX, CAPTION_TOP, constants.SAFE_RIGHT_PX, constants.SAFE_BOTTOM_PX)
# round 6: backdrop lines (waves, ground marks, wind, ripples, bubbles, rings) stop across the frame in the
# screen band that holds every caption, LINE_CLEAR px either side; the check allows LINE_ALLOW px
LINE_CLEAR, LINE_ALLOW = 10, 4
CAPTION_BAND = (CAPTION_TOP - LINE_CLEAR, constants.SAFE_BOTTOM_PX + LINE_CLEAR)
CAPTION_CUT = (-math.inf, CAPTION_BAND[0], math.inf, CAPTION_BAND[1])
# round 7: the lines stop at the headline's and a counter label's boxes too, LINE_CLEAR px around them;
# round 8: at the label's only from when it shows (Scene.cuts_at)
RING_PTS = 24  # an outlined ellipse as a closed polyline of this many points
# round 8: an expanding ring (ripples, a spread) is a RING_W px line under the sprites, RING_N to a source
# evenly spaced, fading through RING_FADES (ASS alpha) as it grows; it grows only as far as the room its
# source has (frame edges, text boxes, half the way to the next source, RING_GAP px short), so a ring is
# never cut and rings never stack. Ripples: at the ends of what floats (else RIPPLE_N spots), at most
# RIPPLE_RX world px
RING_W, RING_N, RING_GAP, RING_FADES = 2, 3, 12, ("20", "60", "A0", "D8")
RIPPLE_N, RIPPLE_RX, RIPPLE_RY, RIPPLE_S = 3, 130.0, 0.18, 2.4
SPREAD_R, SPREAD_S = 1.9, 1.8  # a spread ring's largest radius x the subject's height; cycle s
FIT_PAD = 40  # Scene.fit keeps the laid-out subjects this far under their top line, for pulse and bob
# round 6: Scene.fit grows or shrinks the layout (PLACE_HEIGHT x FIT_SIZE_MIN to FIT_SIZE_MAX; a smaller
# subject is too small to see move) to FIT_FILL of the region's height and centres it there; the region
# ends SUBJECT_GAP over the captions
FIT_FILL, FIT_SIZE_MIN, FIT_SIZE_MAX, SUBJECT_GAP = 0.95, 0.5, 2.0, 40
FIT_BOTTOM = CAPTION_TOP - SUBJECT_GAP
GRID_ICON = 0.88  # a grid icon's longer side, as a share of its cell's side
HERO_SCALE = 1.6  # a scene's only subject, one instance, fills the middle: PLACE_HEIGHT times this
HEAD_GAP = 30  # round 7: with no counter, the subject zone starts this far under the real headline box
# round 7: in a scene of two or more cast ids no subject is laid out, or framed by a zoom on it, over this
# many px (a share of the zone under a two-line headline, and of the layout width): a sensor reads as a
# sensor beside its ship, not as the frame's hero. Two members stand side by side, not stacked
# Round 8 (owner: the art too small, 1.4 to 1.6 times larger): the caps grew from 0.3 and 0.6, and two
# members, one over the ground or waterline (UPPER) and one under it, stand staggered: the upper from the
# left, the lower to the right, sharing x if they must, the lower STAGGER_GAP px under the upper
SUBJECT_MAX_H = 0.45 * (FIT_BOTTOM - HEADLINE_BOTTOM)
SUBJECT_MAX_W = 0.85 * (X_RANGE[1] - X_RANGE[0])
UPPER, STAGGER_GAP = ("sky", "horizon", "on_water"), 30
WIDTH_FILL = 0.95  # a row of instances fills at most this share of its span
GLOW_BORD, GLOW_BLUR = 10, 18  # PAL["glow"] bloom behind the number: halo px, blur
NUMBER_BORD = max(GLOW_BORD, constants.OVERLAY_HALO_BLUR)  # the number's halo, either palette
NUMBER_HALF_H = COUNTER_SIZE * CAP_LINE / 2 + NUMBER_BORD
GRID_COUNTER_CLEAR_Y = COUNTER_POS[1] + NUMBER_HALF_H + GRID_GAP
HEADLINE_SIZE = 76  # round 4: a step over the production DIAGRAM_STATEMENT_FONT_SIZE
# a spoken year: a flip calendar counting CAL_STEPS years (months, for a month and year) up to the spoken
# date, a page every CAL_STEP_S (down to 2 frames when the scene starts too close to the word), landing on
# the word, held CAL_HOLD_S (until a counter shows, in a counter scene). Round 8: it goes only in free
# space (Scene._place_calendar): page w x h and header band h at a scale in CAL_SCALES, CAL_GAP px clear of
# every subject, text box and line gap in every frame it shows; no room at the smallest scale: no calendar
YEAR_RE = re.compile(r"^(1[0-9]|20)\d\d\W*$")
MONTHS = "january february march april may june july august september october november december".split()
CAL_SIZE, CAL_HEAD, CAL_YEAR_SIZE, CAL_MONTH_SIZE = (200, 190), 48, 72, 28
CAL_SCALES, CAL_GAP, CAL_Y_STEP = (1.0, 0.85, 0.7, 0.6), 20, 10
CAL_STEPS, CAL_STEP_S, CAL_HOLD_S = 8, 0.1, 2.2
SHADOW_W = 1.3  # a standing subject's shadow width x its foot width
SHADOW_PLACES = ("horizon", "ground", "on_water")
THEORY_POS, THEORY_SIZE = (790, 530), 46
# round 9: the globe zoomed over the headline, so it zooms inside a round window (Scene.globe_view) that
# fills the space between the headline (or a counter shown with it) and the caption band, LINE_CLEAR px
# clear
STRIP_N, STRIP_GAP_S = 8, 0.25
# under.ass layers, then over.ass layers; text is ASS_LAYER_CARD
U_GROUND, U_GRID, U_ICE, U_ICE_MOVING, U_ICE_LINE, U_TRAIL, U_RING = 1, 2, 3, 4, 5, 6, 7
O_PART, O_RING, O_GLOBE_BG, O_GLOBE, O_GLOBE_MASK = 1, 2, 3, 4, 5
O_CAL, O_CAL_TEXT, O_CAL_FLIP, O_CAL_FLIP_TEXT, O_CAL_RINGS = 6, 7, 8, 9, 10
TEXT_LAYER = constants.ASS_LAYER_CARD
Pt = tuple[float, float]
Rect = tuple[float, float, float, float]  # x0, y0, x1, y1
Ring = tuple[float, float, float, float, int]  # screen cx, cy, rx, ry, index into RING_FADES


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
    blur: float = 0,
) -> str:
    """A drawing in absolute frame coordinates; nothing clips it inside the frame."""
    edge = f"\\3c{ass_colour(line)}\\bord{bord:g}" if line else "\\bord0"
    edge += f"\\blur{blur:g}" if blur else ""
    block = f"{{\\an7\\pos(0,0)\\1c{ass_colour(fill)}\\1a&H{alpha}&{edge}\\shad0\\p1}}"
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
    spoken = set(normalise.numbers(cited))  # preview: the respec narration spells numbers out ("Eleven")
    assert numbers <= spoken, f"{where}: uncited numbers {numbers - spoken}"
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
    the previous beat's word; counter and locate cues the first in the scene. `dates` holds each spoken
    year (a four-digit word, not "3,219") with the month named in the three words before it, if any."""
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
    out["dates"] = [
        (
            norm(timings[i].word),
            next((w for w in words[max(lo, i - 3) : i] if w in MONTHS), ""),
            timings[i].start,
        )
        for i in range(lo, hi)
        if YEAR_RE.match(timings[i].word)
    ]
    return out


# ---------- members, instances, motion ----------


class Inst:
    def __init__(self, x: float, y: float, height: float, phase: float) -> None:
        self.x, self.y, self.height, self.phase = x, y, height, phase
        self.off: list[tuple[float, float]] = []  # round 10: shots that leave it out (Scene.leave_out)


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
        self.drop_max = math.inf  # how far a crack piece may drop, world px (Scene._limit_drops)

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


def staggered(members: list[Member]) -> bool:
    return len(members) == 2 and (members[0].place in UPPER) != (members[1].place in UPPER)


def spans(members: list[Member], right: float = X_RANGE[1]) -> dict[str, tuple[float, float]]:
    """Each member's (left x, width) in X_RANGE; an UPPER member's ends at `right` (clear of the THEORY
    tag). Staggered members (one UPPER) get the width they need at the caps, the upper from the left, the
    lower to the right; two others stand side by side, each a share by count x aspect, a slider on the
    right; with more, members sharing a place split the width (round 7: four side by side are too small
    to read)."""
    full = X_RANGE[1] - X_RANGE[0]
    if staggered(members):
        out = {}
        for m in members:
            aspect = m.sprite.w / m.sprite.h
            need = m.count * min(SUBJECT_MAX_H * aspect, SUBJECT_MAX_W) / WIDTH_FILL
            need /= 1 - SLIDE_ROOM if m.slides else 1
            upper = m.place in UPPER
            w = min(need, (right if upper else X_RANGE[1]) - X_RANGE[0])
            out[m.id] = (X_RANGE[0], w) if upper else (X_RANGE[1] - w, w)
        return out
    if len(members) == 2:
        order = sorted(members, key=lambda m: m.slides)
        weights = [m.count * m.sprite.w / m.sprite.h for m in order]
        return {
            m.id: (X_RANGE[0] + full * sum(weights[:k]) / sum(weights), full * wt / sum(weights))
            for k, (m, wt) in enumerate(zip(order, weights, strict=True))
        }
    out = {}
    for m in members:
        peers = [p for p in members if p.place == m.place]
        width = (right if m.place in UPPER else X_RANGE[1]) - X_RANGE[0]
        out[m.id] = (X_RANGE[0] + peers.index(m) * width / len(peers), width / len(peers))
    return out


def layout(
    members: list[Member],
    water: bool,
    rng: random.Random,
    top: float,
    size: float = 1.0,
    right: float = X_RANGE[1],
) -> None:
    """Instances per member, in its span (`spans`, `right` the UPPER members' right end); one row up to
    4, else a grid. A sliding member keeps the right SLIDE_ROOM of its span free to slide into. A scene's
    only member with one instance is its hero: up to HERO_SCALE times bigger, its top no higher than
    `top`. With two or more members none is over SUBJECT_MAX_H x SUBJECT_MAX_W; staggered, both take the
    larger place height (a sensor never outgrows its ship) and the lower stands STAGGER_GAP under the
    upper. `size` scales every PLACE_HEIGHT (Scene.fit)."""
    room = spans(members, right)
    pair_h = max(PLACE_HEIGHT[m.place] for m in members) if staggered(members) else 0.0
    for m in members:
        m.insts = []
        x0, span = room[m.id]
        span *= 1 - SLIDE_ROOM if m.slides else 1
        aspect = m.sprite.w / m.sprite.h
        n = m.count
        place_h = (pair_h or PLACE_HEIGHT[m.place]) * size
        if len(members) > 1:
            place_h = min(place_h, SUBJECT_MAX_H, SUBJECT_MAX_W / aspect)
        if n <= 4:
            cell = span / n
            height = min(place_h, WIDTH_FILL * cell / aspect)
            if len(members) == 1 and n == 1:
                hero = min(place_h * HERO_SCALE, WIDTH_FILL * cell / aspect)
                fits = [
                    h
                    for h in np.linspace(hero, height, 6)
                    if top <= base_y(m.place, h, water, 0.0) - h
                    and base_y(m.place, h, water, 0.0) <= SUBJECT_BOTTOM
                ]
                height = max(height, fits[0]) if fits else height
            spots = [(x0 + cell * (k + 0.5), 0.0) for k in range(n)]
        else:
            cols = math.ceil(math.sqrt(n * 2.5))
            rows = math.ceil(n / cols)
            cell = span / cols
            height = min(place_h * 0.5, 0.8 * cell / aspect)
            spots = [
                (x0 + cell * (k % cols + 0.5 + rng.uniform(-0.25, 0.25)), (k // cols + 0.5) / rows)
                for k in range(n)
            ]
        for x, depth in spots:
            y = base_y(m.place, height, water, depth)
            scale = 0.75 + 0.25 * depth if n > 4 else 1.0
            m.insts.append(Inst(x, y, height * scale, rng.random()))
        m.insts.sort(key=lambda i: i.y)
    if staggered(members):
        up, low = sorted(members, key=lambda m: m.place not in UPPER)
        dy = max(i.y for i in up.insts) + STAGGER_GAP - min(i.y - i.height for i in low.insts)
        for i in low.insts:
            i.y += dy


def base_y(place: str, height: float, water: bool, depth: float) -> float:
    """World y of an instance's bottom edge."""
    if place == "sky":
        return SKY_Y
    if place == "horizon":
        return (WATER_Y if water else HORIZON_Y) + 6
    if place == "in_water":  # all of it under the surface, in the water body
        return WATER_Y + IN_WATER_GAP + height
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
    """A slider's speed: its closest instance to the safe range's right end reaches it at the scene's end,
    so the trail is as long as the room allows and the subject never stops early (round 9: it ran to
    the frame edge, its trail with it, past X_RANGE)."""
    moving_s = slide_time(m, end)
    if moving_s > 0:
        room = min(X_RANGE[1] - EDGE_PX - m.width(i) / 2 - i.x for i in m.insts)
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
    if t < m.hidden_until or t >= m.gone_at or any(a <= t < b for a, b in inst.off):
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
            # round 9: no further than the instance's room in X_RANGE, so a drift never leaves the safe frame
            room = min(inst.x - X_RANGE[0], X_RANGE[1] - inst.x) - m.width(inst) / 2
            dx += max(0.0, min(DRIFT_X * inst.height, room)) * math.sin(2 * math.pi * (u / 4 + ph))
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
                piece = (CRACK_TILT * v, v * min(inst.height * 1.1, m.drop_max))
    out = State(inst.x + dx, inst.y + dy, scale, rot, tone, crack, piece)
    # round 9: a motion never carries the body (or its crack piece) past X_RANGE: a pulse at the edge
    # grows inward
    x0, _, x1, _ = union(silhouette(m, inst, out, WIDE))
    out.x += max(0.0, X_RANGE[0] - x0) - max(0.0, x1 - X_RANGE[1])
    return out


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
        """Never wider than the home scale, never past the world's sides or WORLD_BOTTOM. Above the world
        is empty sky, so the top is free."""
        z = max(1.0, self.z)
        cx = min(WIDTH - FOCUS[0] / z, max(FOCUS[0] / z, self.cx))
        cy = min(WORLD_BOTTOM - (HEIGHT - FOCUS[1]) / z, self.cy)
        return Cam(z, cx, cy)

    def __call__(self, x: float, y: float) -> Pt:
        return FOCUS[0] + self.z * (x - self.cx), FOCUS[1] + self.z * (y - self.cy)

    def key(self) -> tuple[float, float, float]:
        return (round(self.z * 500), round(self.cx), round(self.cy))


WIDE = Cam(1.0, *FOCUS)  # world == screen: weather particles stay on screen


def blend(a: Cam, b: Cam, e: float) -> Cam:
    return Cam(a.z + (b.z - a.z) * e, a.cx + (b.cx - a.cx) * e, a.cy + (b.cy - a.cy) * e)


def subject_box(m: Member, k: int, t: float) -> Rect | None:
    """World box of instance `k` and its trail at `t`; None while it is not shown or still entering."""
    s = state(m, k, t)
    if s is None or entering(m, t):
        return None
    inst = m.insts[k]
    return union(silhouette(m, inst, s, WIDE) + [(x, y, x, y) for x, y in trail_pts(m, inst, t)])


def fit_z(z: float, boxes: list[Rect], region: tuple[float, float]) -> float:
    """Round 10: `z`, capped so the largest of `boxes` (world px) fits the safe width and the region's
    height. Round 9's SUBJECT_MAX cap held every group member at zoom 1.0; the safe frame rules now."""
    w = max(b[2] - b[0] for b in boxes)
    h = max(b[3] - b[1] for b in boxes)
    return max(1.0, min(z, (X_RANGE[1] - X_RANGE[0]) / w, (region[1] - region[0]) / h))


def aimed(z: float, box: Rect, region: tuple[float, float]) -> Cam:
    """A zoom `z` with the box's centre on the region's middle."""
    px, py = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    return Cam(z, px, py - ((region[0] + region[1]) / 2 - FOCUS[1]) / z)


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
                still = target or first
                # round 10: never a detail on a subject not shown yet (CI_GONE: the whale before it appears)
                shown = any(state(still, i, s0) is not None for i in range(len(still.insts)))
                out.append(Shot(s0, s1, "detail" if prev == "wide" and shown else "wide", still, True))
            else:
                cycle = ["detail", "pull_out", "follow"]
                nxt = cycle[(cycle.index(prev) + 1) % 3] if prev in cycle else "detail"
                out.append(Shot(s0, s1, nxt, subject, True))
    return out


def cameras(shots: list[Shot], sc: "Scene") -> dict[int, Cam]:
    """The camera for every frame of the scene's shots, in frame order (follow is damped). A grid scene
    stays on its home camera: the grid is one picture."""
    out: dict[int, Cam] = {}
    for sh in shots:
        ks = [k for k, _, _ in frame_spans(sh.t0, sh.t1)]
        m = sh.target
        k_i = (
            None
            if m is None
            else next((i for i in range(len(m.insts)) if state(m, i, sh.t0) is not None), None)
        )
        moves = sh.kind not in ("wide", "globe") and not sc.grid and k_i is not None
        cams = settle(sh, sc, k_i, ks) if moves else dict.fromkeys(ks, sc.home)
        for k, cam in cams.items():
            t = k / FPS
            if sc.crack_moving(t):
                cam = Cam(cam.z, cam.cx + 4 * math.sin(t * 71), cam.cy + 3 * math.sin(t * 53))
            out[k] = sc.pull_back(cam, t)  # a safety net: a settled camera is already clear
    return out


def shot_cams(sh: Shot, sc: "Scene", k_i: int, ks: list[int], z: float) -> dict[int, Cam]:
    """Round 10: the cameras of a detail, pull_out or follow shot on instance `k_i` of its target, at most
    zoom `z`, framing the instance with its trail (round 9 cut the trail): a detail holds one camera on
    the instance's whole path; a pull_out starts on it and eases home while it moves; a follow tracks it
    (damped), shifted so it stays inside X_RANGE, and widens as its trail grows (a fixed zoom fitted to
    the trail at the shot's end held PA 2's follow at 1.05)."""
    m = sh.target
    boxes = {k: subject_box(m, k_i, k / FPS) for k in ks}
    seen = [b for b in boxes.values() if b]
    if not seen:
        return dict.fromkeys(ks, sc.home)
    if sh.kind == "detail":
        whole = union(seen)
        return dict.fromkeys(ks, aimed(fit_z(z, [whole], sc.region), whole, sc.region))
    zs = fit_z(z, seen, sc.region)
    out: dict[int, Cam] = {}
    progress, damped, box = 0.0, None, seen[0]
    w = 1 - math.exp(-1 / (FPS * FOLLOW_TAU))
    for k in ks:
        box = boxes[k] or box
        if sh.kind == "pull_out":  # advances only while the subject moves, so the camera never moves alone
            if moving(m, (k - 1) / FPS, 1 / FPS):
                progress += 1 / FPS
            out[k] = blend(aimed(zs, box, sc.region), sc.home, ease(progress / min(PULL_S, sh.t1 - sh.t0)))
            continue
        aim = aimed(fit_z(z, [box], sc.region), box, sc.region)
        damped = (
            (aim.z, aim.cx, aim.cy)
            if damped is None
            else tuple(d + (a - d) * w for d, a in zip(damped, (aim.z, aim.cx, aim.cy), strict=True))
        )
        zk = min(damped[0], aim.z)  # never past what the trail allows now
        half = (X_RANGE[1] - X_RANGE[0]) / 2 / zk
        cx = min(max(damped[1], box[2] - half), box[0] + half)
        out[k] = Cam(zk, cx, damped[2])
    return out


def may_leave_out(m: Member, i: int, sh: Shot, times: list[float], ghost: bool) -> bool:
    """Whether a shot may leave out instance `i` of `m` (Scene.leave_out); `ghost`: the subject is one."""
    cued = m is not sh.target and any(sh.t0 <= seg[0] < sh.t1 for seg in m.segs)
    return not cued and (ghost or all((s := state(m, i, t)) is None or s.tone != "ghost" for t in times))


def settle(sh: Shot, sc: "Scene", k_i: int, ks: list[int]) -> dict[int, Cam]:
    """Round 10: the shot's cameras at the largest zoom (DETAIL_Z or FOLLOW_Z, down by ZOOM_STEP) that
    keeps its subject whole and clear in every frame (Scene.leave_out); home when none does."""
    z = FOLLOW_Z if sh.kind == "follow" else DETAIL_Z
    while z > 1.0 + 1e-3:
        cams = {k: c.clamped() for k, c in shot_cams(sh, sc, k_i, ks, z).items()}
        if sc.leave_out(sh, cams, k_i):
            return cams
        z = min(z, max(c.z for c in cams.values())) * ZOOM_STEP
    return dict.fromkeys(ks, sc.home)


# ---------- ground, particles (world shapes mapped by the camera) ----------


def ground_shapes(ground: str, rng: random.Random) -> list[list[Pt]]:
    """Backdrop polylines in world px; waves run to WORLD_BOTTOM, ground marks to the frame bottom."""
    if ground in ("none", "sky"):
        return []
    if ground == "water":
        out = [[(x, WATER_Y - 40 + 3 * math.sin(x / 50)) for x in range(-60, 1160, 40)]]  # far shore
        for y in range(WATER_Y + 90, WORLD_BOTTOM, 110):
            x0 = rng.uniform(-100, 500)
            out.append([(x, y + 6 * math.sin(x / 32)) for x in range(int(x0), int(x0) + 700, 25)])
        return out
    out = [[(-60, HORIZON_Y), (1140, HORIZON_Y)]]  # ice is flat ground under the sheet (Scene.ice_events)
    for _ in range(26 if ground == "cracked" else 18):
        x, y = rng.uniform(-50, 1130), rng.uniform(HORIZON_Y + 30, HEIGHT - 10)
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
    top, bottom = HEADLINE_BOTTOM + 20, HEIGHT - 20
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


def inside(a: Pt, b: Pt, r: Rect) -> tuple[float, float]:
    """The part (u0, u1) of segment a-b inside `r` (Liang-Barsky; u0 >= u1 when it misses)."""
    (ax, ay), dx, dy = a, b[0] - a[0], b[1] - a[1]
    u0, u1 = 0.0, 1.0
    for p, q in ((-dx, ax - r[0]), (dx, r[2] - ax), (-dy, ay - r[1]), (dy, r[3] - ay)):
        if p == 0:
            if q < 0:
                return 1.0, 0.0
        elif p < 0:
            u0 = max(u0, q / p)
        else:
            u1 = min(u1, q / p)
    return u0, u1


def cut(pts: list[Pt], rects: list[Rect]) -> list[list[Pt]]:
    """The pieces of a screen polyline outside every rect in `rects`, cut exactly at their edges."""
    pieces: list[list[Pt]] = []
    for a, b in zip(pts, pts[1:], strict=False):
        holes = sorted(h for r in rects if (h := inside(a, b, r))[0] < h[1])
        keep, u = [], 0.0
        for h0, h1 in holes:
            if h0 > u:
                keep.append((u, h0))
            u = max(u, h1)
        if u < 1.0:
            keep.append((u, 1.0))
        for u0, u1 in keep:
            p = (a[0] + (b[0] - a[0]) * u0, a[1] + (b[1] - a[1]) * u0)
            q = b if u1 == 1.0 else (a[0] + (b[0] - a[0]) * u1, a[1] + (b[1] - a[1]) * u1)
            if pieces and u0 == 0.0 and pieces[-1][-1] == a:
                pieces[-1].append(q)
            else:
                pieces.append([p, q])
    return pieces


def screen_lines(lines: list[list[Pt]], cam: Cam, cuts: list[Rect]) -> list[list[Pt]]:
    return [piece for pl in lines for piece in cut([cam(*p) for p in pl], cuts)]


def lines_path(lines: list[list[Pt]], cam: Cam, w: float, cuts: list[Rect]) -> str:
    return "".join(stroke(pl, w * cam.z) for pl in screen_lines(lines, cam, cuts))


def rings_path(ells: list[tuple[float, float, float, float]], cam: Cam, w: float, cuts: list[Rect]) -> str:
    """Outlined ellipses as closed polylines `w` px wide, cut like every backdrop line."""
    rings = [circle_pts(x, y, rx, ry, RING_PTS) for x, y, rx, ry in ells]
    return "".join(stroke(pl, w) for pl in screen_lines([r + r[:1] for r in rings], cam, cuts))


def ring_room(c: Pt, ratio: float, boxes: list[Rect]) -> float:
    """The largest x radius an ellipse (y radius `ratio` x it) at screen point `c` may have and stay in the
    frame and off every box, RING_GAP px short."""
    cx, cy = c
    room = min(cx, WIDTH - cx, cy / ratio, (HEIGHT - cy) / ratio)
    for r in boxes:
        gx, gy = max(r[0] - cx, cx - r[2], 0.0), max(r[1] - cy, cy - r[3], 0.0)
        room = min(room, max(gx, gy / ratio))
    return room - RING_GAP - RING_W


def fading_rings(
    sources: list[tuple[Pt, float, float, float]], ratio: float, boxes: list[Rect]
) -> list[Ring]:
    """RING_N evenly spaced rings per source (screen centre, wanted largest x radius, inner x radius, cycle
    progress), each growing from the inner radius to the source's room and fading as it grows:
    (cx, cy, rx, ry, index into RING_FADES)."""
    out = []
    for c, most, inner, u in sources:
        room = min(most, ring_room(c, ratio, boxes))
        for d, _, _, _ in sources:
            if d != c:
                room = min(room, max(abs(d[0] - c[0]), abs(d[1] - c[1]) / ratio) / 2 - RING_W)
        if room <= inner:
            continue
        for j in range(RING_N):
            v = (u + j / RING_N) % 1
            rx = inner + (room - inner) * v
            out.append((c[0], c[1], rx, rx * ratio, min(len(RING_FADES) - 1, int(v * len(RING_FADES)))))
    return out


def ring_events(rings: list[Ring], t0: float, t1: float, rgb: str) -> list[str]:
    """One under-layer event per fade step: the rings as closed RING_W px polylines."""
    evs = []
    for f, alpha in enumerate(RING_FADES):
        path = "".join(
            stroke((pts := circle_pts(cx, cy, rx, ry, RING_PTS)) + pts[:1], RING_W)
            for cx, cy, rx, ry, fade in rings
            if fade == f
        )
        if path:
            evs.append(shape(t0, t1, U_RING, path, rgb, alpha=alpha))
    return evs


def flip_times(a: float, t: float) -> list[float]:
    """When a flip calendar's pages show, the last on the word at `t`: CAL_STEPS steps of CAL_STEP_S,
    shorter (down to 2 frames) and then fewer when the scene starts closer to the word than that."""
    per = max(2 / FPS, min(CAL_STEP_S, (t - a) / CAL_STEPS))
    n = min(CAL_STEPS, int((t - a) / per + 1e-9))
    return [t - (n - j) * per for j in range(n + 1)]


def calendar_steps(year: str, month: str, n: int) -> list[tuple[str, str]]:
    """The n + 1 pages counting up to the spoken date: years, or months for a month and year."""
    if not month:
        return [(str(int(year) - n + j), "") for j in range(n + 1)]
    end = int(year) * 12 + MONTHS.index(month)
    return [(str(k // 12), MONTHS[k % 12]) for k in range(end - n, end + 1)]


def calendar_events(c: dict) -> list[str]:
    """A placed calendar (Scene._place_calendar): the page, a page per step with its year (and month, in
    the header band), and in each step's second half that page lifting off its hinge (round 9: with its
    own date on it, over the next page's), so every frame shows one whole date. It lifts only as far as
    still covers the next date: round 8's blank falling page strobed."""
    x0, top, x1, bottom = c["rect"]
    scale, w, h, cx = c["scale"], x1 - x0, bottom - top, (x0 + x1) / 2
    head = CAL_HEAD * scale
    year_y = top + (head + h) / 2
    lifted = year_y - top + CAL_YEAR_SIZE * scale * CAP_LINE / 2 + LINE_PX

    def page(t0: float, t1: float, layer: int, ph: float) -> list[str]:
        def rect(y1: float) -> str:
            return poly([(x0, top), (x1, top), (x1, y1), (x0, y1)])

        return [
            shape(t0, t1, layer, rect(top + ph), PAL["bg"], PAL["line"], LINE_PX),
            shape(t0, t1, layer, rect(top + min(head, ph)), PAL["accent"], PAL["line"], LINE_PX),
        ]

    def date(t0: float, t1: float, layer: int, year: str, month: str) -> list[str]:
        def text(y: float, size: float, rgb: str, s: str) -> str:
            block = f"{{\\an5\\1c{ass_colour(rgb)}\\pos({cx:g},{y:g})\\fs{round(size)}\\bord0\\shad0}}"
            return dialogue(t0, t1, layer, block + s, CARD_STYLE)

        evs = [text(year_y, CAL_YEAR_SIZE * scale, PAL["line"], year)]
        if month:
            evs.append(text(top + head / 2, CAL_MONTH_SIZE * scale, PAL["bg"], month.upper()))
        return evs

    reveals = c["reveals"]
    lifts = [a + (b - a) / 2 for a, b in zip(reveals, reveals[1:], strict=False)]
    evs = page(c["start"], c["end"], O_CAL, h)
    for j, (year, month) in enumerate(calendar_steps(c["year"], c["month"], len(reveals) - 1)):
        evs += date(
            lifts[j - 1] if j else c["start"],
            lifts[j] if j < len(lifts) else c["end"],
            O_CAL_TEXT,
            year,
            month,
        )
        if j < len(lifts):  # this page lifts over the next one, its date on it
            lift, gone = lifts[j], reveals[j + 1]
            evs += date(lift, gone, O_CAL_FLIP_TEXT, year, month)
            for k, t0, t1 in frame_spans(lift, gone):
                u = min(1.0, ((k + 1) / FPS - lift) / (gone - lift))
                evs += page(t0, t1, O_CAL_FLIP, h - (h - lifted) * u)
    holes = "".join(smooth(circle_pts(cx + dx * w / 4, top, 9 * scale, 9 * scale, 10)) for dx in (-1, 1))
    evs.append(shape(c["start"], c["end"], O_CAL_RINGS, holes, PAL["bg"], PAL["line"], LINE_PX))
    return evs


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
        ys = [HORIZON_Y + (WORLD_BOTTOM - HORIZON_Y) * j / 7 for j in range(8)]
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
                rng.uniform(ys[0] + 40, HEIGHT - 60),
            )
            for p in range(len(self.panels))
            for _ in range(2)
            if min(WIDTH, bounds[p + 1]) - max(0, bounds[p]) > 80
        ]
        self.crack_t = crack_t

    def dx(self, p: int, t: float) -> float:
        return max((slide_dx(m, t) for m in self.carriers[p]), default=0.0)

    def events(self, t: float, t0: float, t1: float, cam: Cam, cuts: list[Rect]) -> list[str]:
        """The sheet whole, then its cracks growing, then its panels; glints ride on their panel. Round 7:
        the sheet and panels are fills with no border; their edges, the cracks and the glints are lines
        on U_ICE_LINE, cut at `cuts` like every backdrop line."""
        u = -math.inf if self.crack_t is None else t - self.crack_t
        dxs = [self.dx(p, t) if u >= 0 else 0.0 for p in range(len(self.panels))]

        def moved(pts: list[Pt], dx: float) -> list[Pt]:
            return [(x + dx, y) for x, y in pts]

        def lines(pls: list[list[Pt]], w: float) -> str:
            return "".join(stroke(pl, w) for pl in screen_lines(pls, cam, cuts))

        evs, edges = [], []
        if u < CRACK_GROW_S:
            whole = [
                (ICE_X[0], HORIZON_Y),
                (ICE_X[1], HORIZON_Y),
                (ICE_X[1], WORLD_BOTTOM),
                (ICE_X[0], WORLD_BOTTOM),
            ]
            evs.append(shape(t0, t1, U_ICE, poly([cam(*p) for p in whole]), PAL["ice"], alpha=ICE_ALPHA))
            edges.append(whole + whole[:1])
            if u >= 0:
                n = max(2, math.ceil(len(self.cracks[0]) * u / CRACK_GROW_S)) if self.cracks else 0
                cracks = lines([c[:n] for c in self.cracks], LINE_PX * cam.z)
                if cracks:
                    evs.append(shape(t0, t1, U_ICE_LINE, cracks, PAL["line"]))
        else:
            for layer, slid in ((U_ICE, False), (U_ICE_MOVING, True)):
                pth = "".join(
                    poly([cam(*q) for q in moved(pn, dxs[p])])
                    for p, pn in enumerate(self.panels)
                    if (dxs[p] != 0) == slid
                )
                if pth:
                    evs.append(shape(t0, t1, layer, pth, PAL["ice"], alpha=ICE_ALPHA))
            edges += [moved(pn + pn[:1], dxs[p]) for p, pn in enumerate(self.panels)]
        outline = lines(edges, LINE_PX * cam.z)
        if outline:
            evs.append(shape(t0, t1, U_ICE_LINE, outline, PAL["line"]))
        glints = lines([[(x + dxs[p], y), (x + dxs[p] + 22, y - 12)] for p, x, y in self.glints], 3 * cam.z)
        if glints:
            evs.append(shape(t0, t1, U_ICE_LINE, glints, ICE_GLINT))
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
        self.counter = spec["counter_kind"] != "none"
        self.counter_t = times.get("counter", a + DELAY_S)
        self.headline = statement(text, a, b)
        self.label = counter_label(spec, self.headline)
        self.counter_evs = self._counter_events()
        self.head_rects = [r for e in self.headline for r in text_rects(e)]
        boxes = [
            r for e in self.counter_evs if self.label and text_of(e) == self.label for r in text_rects(e)
        ]
        # round 9: the number too (PA 6's ice lines crossed '224 m'), one box over its count-up's path
        numbers = [r for e in self.counter_evs if "\\move(" in e for r in text_rects(e)]
        if numbers:
            boxes.append(union(numbers))
        self.cuts = [CAPTION_CUT] + [pad(r, LINE_CLEAR) for r in self.head_rects]
        self.counter_cuts = [pad(r, LINE_CLEAR) for r in boxes]
        self.top_line = (
            (GRID_COUNTER_CLEAR_Y if self.grid else COUNTER_CLEAR_Y)
            if self.counter
            else max((r[3] for r in self.head_rects), default=0.0) + HEAD_GAP
        )
        self.region = (self.top_line + (FIT_PAD if self.counter else 0), FIT_BOTTOM)
        theory = any(bt["frame"] == "theory" for bt in spec["beats"])
        self.tag_rect = text_rects(theory_tag(a, b))[0] if theory else None
        self.right = self.tag_rect[0] - HEAD_GAP if self.tag_rect else X_RANGE[1]
        self.home = WIDE
        if self.grid:
            self._grid_layout(self.counter_t, rng)
        else:
            layout(self.members, self.water, rng, self.region[0], right=self.right)
            self.home = self.fit(rng)
            self._limit_drops()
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
            # under every text shown with it: the headline, and a counter that shows before it ends
            above = self.head_rects + (self.counter_cuts if self.counter and self.counter_t < span[1] else [])
            top = max((r[3] for r in above), default=0.0) + LINE_CLEAR
            r0 = min(globe.R0, (CAPTION_BAND[0] - top) / 2 - LINE_PX)
            self.globe_view = (FOCUS[0], (top + CAPTION_BAND[0]) / 2, r0)
        self.dates = [d for d in times.get("dates", []) if not self.counter or d[2] < self.counter_t]
        self.shots = shots_for(self.members, beats, a, b, span)
        self.keep_out: list[
            tuple[float, float, Rect]
        ] = []  # round 10: calendar boxes close-ups keep clear of
        self.cams = cameras(self.shots, self)
        self.calendars = [self._place_calendar(*d) for d in self.dates]
        if any(c["rect"] is None for c in self.calendars):
            self._make_room()
        self.ground = ground_shapes(spec["ground"], random.Random(ENUMS["ground"].index(spec["ground"])))
        self.particles = particle_shapes(spec["particles"], rng, self.water)
        self.beat_times = times["beats"]
        self.shadow = sprites.shadow_chain()

    def _grid_layout(self, start: float, rng: random.Random) -> None:
        rows, cols, fill = self.spec["grid_rows"], self.spec["grid_cols"], self.spec["grid_fill"]
        m = self.members[0]
        box = (self.top_line, SUBJECT_BOTTOM)  # under a counter's number and label, over the captions
        pitch = min((X_RANGE[1] - X_RANGE[0]) / cols, (box[1] - box[0] - 10) / rows)
        c = pitch * 0.9  # a cell's side; the block of cells, gaps between, is centred
        gx, gy = FOCUS[0] - (pitch * (cols - 1) + c) / 2, (box[0] + box[1] - pitch * (rows - 1) - c) / 2
        aspect = m.sprite.w / m.sprite.h
        height = min(c * GRID_ICON, c * GRID_ICON / aspect)  # round 6: the icon fills its cell
        self.cells = [(gx + (k % cols) * pitch, gy + (k // cols) * pitch, c) for k in range(rows * cols)]
        m.insts = [Inst(x + c / 2, y + (c + height) / 2, height, 0.0) for x, y, _ in self.cells]
        order = rng.sample(range(rows * cols), fill)
        span = max(0.5, (self.b - start) * 0.7)
        m.fill_at = [math.inf] * (rows * cols)
        for i, k in enumerate(order):
            m.fill_at[k] = start + span * i / fill
        m.accent = False

    def extent(self) -> tuple[float, float]:
        """Top and bottom of every laid-out instance, at rest, in world px."""
        rects = [
            body_rect(m, i, State(i.x, i.y, 1.0, 0.0, "plain", 0, None), WIDE)
            for m in self.members
            for i in m.insts
        ]
        return min(r[1] for r in rects), max(r[3] for r in rects)

    def fit(self, rng: random.Random) -> Cam:
        """The home camera: the laid-out subjects, grown or shrunk toward FIT_FILL of the region's height
        (width caps or fixed places can stop it), then centred in it (under a counter's label, over the
        captions). A group still taller than the region keeps its top on the region's top."""
        lo, hi = self.region
        size, (top, bottom) = 1.0, self.extent()
        for _ in range(6):
            want = min(FIT_SIZE_MAX, max(FIT_SIZE_MIN, size * FIT_FILL * (hi - lo) / (bottom - top)))
            if abs(want - size) < 0.01 * size:
                break
            layout(self.members, self.water, rng, lo, want, self.right)
            new_top, new_bottom = self.extent()
            if abs((new_bottom - new_top) - (bottom - top)) < 1:  # size no longer moves the extent
                layout(self.members, self.water, rng, lo, size, self.right)
                break
            size, top, bottom = want, new_top, new_bottom
        shift = lo - top if bottom - top > hi - lo else (lo + hi) / 2 - (top + bottom) / 2
        return Cam(1.0, FOCUS[0], FOCUS[1] - shift)

    def clear(self, cam: Cam, t: float) -> bool:
        """Whether, through `cam`, no shown subject's centre box is in the caption zone, no subject (crack
        piece included) meets the headline and, in a counter scene, none is behind the number or its
        label; the waterline runs through no box the lines stop at; and (round 9) every shown subject and
        trail is inside the safe x range. A subject entering from off frame is free."""
        return self.water_clear(cam, t) and all(self.fits(cam, t, *x) for x in shown_subjects(self, t))

    def water_clear(self, cam: Cam, t: float) -> bool:
        return not self.water or not any(r[1] < cam(0, WATER_Y)[1] < r[3] for r in self.cuts_at(t))

    def fits(self, cam: Cam, t: float, m: Member, inst: Inst, s: State) -> bool:
        """`clear` for one shown instance."""
        r = body_rect(m, inst, s, cam)
        parts = silhouette(m, inst, s, cam)
        groove = [(x, y, x, y) for x, y in (cam(*p) for p in trail_pts(m, inst, t))]
        tag = [self.tag_rect] if self.tag_on(t) else []
        return (
            all(in_safe_x(p) for p in parts + groove)
            and not overlaps(centre_box(r), CAPTION_ZONE)
            and not (self.counter and overlaps(r, (0.0, 0.0, WIDTH, self.top_line)))
            and not any(overlaps(p, h) for p in parts for h in self.head_rects + tag + self.keep_at(t))
        )

    def leave_out(self, sh: Shot, cams: dict[int, Cam], k_i: int) -> bool:
        """Round 10: whether `cams` keep the shot's subject (its target's instance `k_i`) whole and clear in
        every frame once every other instance they would cut or put behind text is left out for the whole
        shot (so nothing pops mid-shot); it then sets those `off` spans. Never left out: a member cued
        inside the shot, a ghost unless the subject is one too (THEORY must stay), and anything in a
        pull_out (it ends wide, where all must show)."""
        out: set[tuple[Member, int]] = set()
        times = [k / FPS for k in cams if not self.globe_on(k / FPS)]
        target = sh.target.insts[k_i]
        ghost = all((s := state(sh.target, k_i, t)) is not None and s.tone == "ghost" for t in times)
        for t in times:
            cam = cams[round(t * FPS)]
            if not self.water_clear(cam, t):
                return False
            for m in self.members:
                if entering(m, t):
                    continue
                for i, inst in enumerate(m.insts):
                    s = state(m, i, t)
                    if s is None or s.scale <= 0.01 or (m, i) in out or self.fits(cam, t, m, inst, s):
                        continue
                    if inst is target or sh.kind == "pull_out" or not may_leave_out(m, i, sh, times, ghost):
                        return False
                    out.add((m, i))
        span = (min(cams) - 0.5) / FPS, (max(cams) + 0.5) / FPS
        for m, i in out:
            m.insts[i].off.append(span)
        return True

    def pull_back(self, cam: Cam, t: float) -> Cam:
        """`cam` clamped, eased toward home only as far as `clear` needs."""
        if self.clear(cam.clamped(), t):
            return cam.clamped()
        lo, hi = 0.0, 1.0
        for _ in range(10):
            mid = (lo + hi) / 2
            lo, hi = (lo, mid) if self.clear(blend(cam, self.home, mid).clamped(), t) else (mid, hi)
        return blend(cam, self.home, hi).clamped()

    def crack_moving(self, t: float) -> bool:
        """Whether a crack piece is still tilting and dropping (its tilt is CRACK_TILT x its progress)."""
        return any(
            s is not None and s.piece is not None and 0 < s.piece[0] < CRACK_TILT * 0.99
            for m in self.members
            for k in range(len(m.insts))
            for s in [state(m, k, t)]
        )

    def _limit_drops(self) -> None:
        """Round 7: a crack piece drops at most until, tilted all the way at the home camera, its box
        reaches FIT_BOTTOM, so the shard never falls onto the captions."""
        for m in self.members:
            if any(seg[1] == "crack" for seg in m.segs):
                tilted = [State(i.x, i.y, 1.0, 0.0, "plain", 0, (CRACK_TILT, 0.0)) for i in m.insts]
                low = max(piece_rect(m, i, s, self.home)[3] for i, s in zip(m.insts, tilted, strict=True))
                m.drop_max = max(0.0, (FIT_BOTTOM - low) / self.home.z)

    def shot_at(self, k: int) -> Shot:
        """The shot that draws frame `k` (frame_spans' rounding)."""
        return next(
            sh for sh in self.shots if math.ceil(sh.t0 * FPS - 1e-9) <= k < math.ceil(sh.t1 * FPS - 1e-9)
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
        wl = cam(0, WATER_Y)[1] / LAYER_DIV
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
        # runs split at the globe: a wide shot after it shares the globe's camera (round 4 lost its ground)
        # and at each change of the cut boxes (a label or the THEORY tag showing)
        runs = camera_runs(
            {k: (c, self.cuts_at(k / FPS)) for k, c in self.cams.items() if not self.globe_on(k / FPS)}
        )
        for k0, k1, (cam, cuts) in runs:
            t0, t1 = max(self.a, (k0 - 0.5) / FPS), min(self.b, (k1 + 0.5) / FPS)
            if self.ground:
                evs.append(
                    shape(t0, t1, U_GROUND, lines_path(self.ground, cam, LINE_PX, cuts), PAL["ground"])
                )
            if self.grid:  # through the camera, so auto detail shots keep the icons in their cells
                cells = [[(x, y), (x + c, y), (x + c, y + c), (x, y + c)] for x, y, c in self.cells]
                frames = "".join(poly([cam(*q) for q in pts]) for pts in cells)
                evs.append(outline(t0, t1, U_GRID, frames, PAL["ground"], 2))
        for k, t0, t1 in frame_spans(self.a, self.b):
            t, cam = k / FPS, self.cams[k]
            if self.globe_on(t):
                continue
            if self.ice:
                evs += self.ice.events(t, t0, t1, cam, self.cuts_at(t))
            for rings, rgb in ((self._ripples(k), PAL["line"]), (self._spreads(k), PAL["accent"])):
                evs += ring_events(rings, t0, t1, rgb)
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
            cuts = self.cuts_at(t)
            path = lines_path(lines, cam_p, LINE_PX, cuts)
            if path:
                evs.append(shape(t0, t1, O_PART, path, part_rgb))
            if ells and self.spec["particles"] == "bubbles":
                path = rings_path(ells, cam_p, 2 * LINE_PX, cuts)
                if path:
                    evs.append(shape(t0, t1, O_PART, path, part_rgb))
            elif ells:
                evs.append(shape(t0, t1, O_PART, ellipses_path(ells, cam_p), part_rgb))
            drops = self._splash(t)
            if drops:
                evs.append(shape(t0, t1, O_RING, ellipses_path(drops, cam), PAL["accent"]))
        evs += self._tag_events() + self._calendar_events()
        return evs + self.headline + self.counter_evs

    def _calendar_events(self) -> list[str]:
        return [e for c in self.calendars if c["rect"] for e in calendar_events(c)]

    def keep_at(self, t: float) -> list[Rect]:
        return [r for a, b, r in self.keep_out if a <= t < b]

    def _make_room(self) -> None:
        """Round 10: a close-up during a spoken date can fill the frame and leave its calendar no room. Such
        a calendar is placed as at the home camera, every shot is framed again to keep clear of it while it
        shows, and the calendars are placed again."""
        for m in self.members:
            for inst in m.insts:
                inst.off.clear()
        self.cams = dict.fromkeys(self.cams, self.home)
        for c in self.calendars:
            if c["rect"] is None:
                home = self._place_calendar(c["year"], c["month"], c["t"])
                if home["rect"]:
                    self.keep_out.append((home["start"], home["end"], pad(home["rect"], CAL_GAP)))
        self.cams = cameras(self.shots, self)
        self.calendars = [self._place_calendar(*d) for d in self.dates]

    def _place_calendar(self, year: str, month: str, t: float) -> dict:
        """A spoken date's flip calendar: its pages' reveal times (flip_times), when it shows (never past
        the scene, into its counter or over the globe) and its box, the first free one at the largest
        scale in CAL_SCALES, top down, right then left (rect None: no room, no calendar)."""
        reveals = flip_times(self.a, t)
        end = min(self.b, t + CAL_HOLD_S, self.counter_t if self.counter else math.inf)
        if self.locate:
            end = min(end, self.locate[1][0]) if reveals[0] < self.locate[1][0] else end
        out = {"year": year, "month": month, "t": t, "reveals": reveals, "start": reveals[0], "end": end}
        out |= {"rect": None, "scale": 0.0}
        if end <= t or any(self.globe_on(k / FPS) for k, _, _ in frame_spans(reveals[0], end)):
            return out
        keep = []
        for k, _, _ in frame_spans(reveals[0], end):
            cam, now = self.cams[k], k / FPS
            keep += [
                pad(r, CAL_GAP) for m, i, s in shown_subjects(self, now) for r in silhouette(m, i, s, cam)
            ]
            keep += [
                pad(r, CAL_GAP) for r in self.cuts_at(now) + ([self.tag_rect] if self.tag_on(now) else [])
            ]
        top = max(r[3] for r in self.head_rects) + HEAD_GAP
        for scale in CAL_SCALES:
            w, h = CAL_SIZE[0] * scale, CAL_SIZE[1] * scale
            for y in np.arange(top, FIT_BOTTOM - h + 1e-6, CAL_Y_STEP):
                for x in (constants.SAFE_RIGHT_PX - w, constants.SAFE_LEFT_PX):
                    r = (float(x), float(y), float(x + w), float(y + h))
                    if not any(overlaps(r, o) for o in keep):
                        return out | {"rect": r, "scale": scale}
        return out

    def _splash(self, t: float) -> list:
        drops = []
        for m in self.members:
            seg = m.seg_at(t)
            for i, inst in enumerate(m.insts):
                s = state(m, i, t)
                if (
                    s is not None
                    and seg is not None
                    and s.piece is not None
                    and self.water
                    and s.piece[1] > 0
                ):
                    u = t - seg[0] - CRACK_GROW_S
                    if u < 1.6:
                        px = s.x + m.sprite.w * 0.25 * inst.height / m.sprite.h
                        drops += splash(u, (px, WATER_Y), random.Random(i))
        return drops

    def cuts_at(self, t: float) -> list[Rect]:
        """The boxes backdrop lines stop at, at `t`: the captions and headline all scene, the counter's label
        and number from when they show (round 8: before it, its gap showed with nothing in it)."""
        tag = [pad(self.tag_rect, LINE_CLEAR)] if self.tag_on(t) else []
        return self.cuts + (self.counter_cuts if t >= self.counter_t - 1 / FPS else []) + tag

    def tag_on(self, t: float) -> bool:
        """Whether THEORY shows at `t` (_tag_events)."""
        return self.tag_rect is not None and self.ghost_on(t) and not self.globe_on(t)

    def rings_at(self, k: int) -> list[Ring]:
        """Frame `k`'s expanding rings in screen px (fading_rings): ripples on the water, and a spread
        around each instance of its member."""
        return self._ripples(k) + self._spreads(k)

    def _ripples(self, k: int) -> list[Ring]:
        t, cam = k / FPS, self.cams[k]
        if self.globe_on(t) or self.spec["particles"] != "ripples":
            return []
        # round 8: the rings are under the sprites, so they start at the ends of whatever floats (its
        # wake); with nothing afloat, RIPPLE_N spots spread over the water
        ends = [
            body_rect(m, inst, s, WIDE)[side]  # WIDE: world px
            for m in self.members
            if m.place == "on_water"
            for i, inst in enumerate(m.insts)
            if (s := state(m, i, t)) is not None
            for side in (0, 2)
        ]
        full = X_RANGE[1] - X_RANGE[0]
        spots = ends or [X_RANGE[0] + full * (j + 0.5) / RIPPLE_N for j in range(RIPPLE_N)]
        u = (t - self.a) / RIPPLE_S
        src = [
            (cam(x, WATER_Y), RIPPLE_RX * cam.z, 0.1 * RIPPLE_RX * cam.z, u + j / 7)
            for j, x in enumerate(spots)
        ]
        return fading_rings(src, RIPPLE_RY, self.cuts_at(t))

    def _spreads(self, k: int) -> list[Ring]:
        t, cam = k / FPS, self.cams[k]
        if self.globe_on(t):
            return []
        src = []
        for m in self.members:
            seg = m.seg_at(t)
            if seg is None or seg[1] != "spread":
                continue
            for i, inst in enumerate(m.insts):
                if (s := state(m, i, t)) is not None:
                    r = body_rect(m, inst, s, cam)
                    inner = max(r[2] - r[0], r[3] - r[1]) / 4  # rings start behind the body
                    c = ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)
                    src.append(
                        (c, SPREAD_R * inst.height * cam.z, inner, (t - seg[0]) / SPREAD_S + inst.phase)
                    )
        return fading_rings(src, 1.0, self.cuts_at(t))

    def _globe_events(self, t: float, t0: float, t1: float) -> list[str]:
        """The globe in its window (round 9): it zooms inside the window's circle, and a mask over the
        rest of the frame, its edge the window's outline, keeps the zoom off the headline and captions."""
        info, (g0, _) = self.locate
        cx, cy, r0 = self.globe_view
        p = globe.paths(info, t - g0, (cx, cy), r0)
        rim = [(cx + r0 * math.cos(a), cy - r0 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 96, False)]
        frame = [(-20, -20), (WIDTH + 20, -20), (WIDTH + 20, HEIGHT + 20), (-20, HEIGHT + 20)]
        mask = shape(t0, t1, O_GLOBE_MASK, poly(frame) + poly(rim), PAL["bg"], PAL["line"], LINE_PX)
        evs = [
            shape(
                t0,
                t1,
                O_GLOBE_BG,
                poly([(0, 0), (WIDTH, 0), (WIDTH, HEIGHT), (0, HEIGHT)]),
                PAL["bg"],
            ),
            shape(t0, t1, O_GLOBE, p["disc"], PAL["bg"], PAL["line"], LINE_PX),
        ]
        # round 8: under the land, which shapes its coasts; no border, so no hard edge. Round 9: fading
        # nested caps with soft edges, so it reads as the ocean's area, not a stamped disc; round 10: many
        # thin steps, each blurred across the gap to the next (globe.MARINE_RINGS), so no band shows
        for path, alpha in p["marine"]:
            if path:
                evs.append(shape(t0, t1, O_GLOBE, path, PAL["accent"], alpha=alpha, blur=p["marine_blur"]))
        evs.append(shape(t0, t1, O_GLOBE, p["land"], PAL["bg"], PAL["line"], 1.5))
        for key_, alpha in (("country", p["country_alpha"]), ("state", "00")):
            if p[key_]:
                evs.append(shape(t0, t1, O_GLOBE, p[key_], PAL["accent"], PAL["line"], 1.5, alpha))
        return [*evs, mask]

    def _tag_events(self) -> list[str]:
        """THEORY, fixed, while a theory subject is shown."""
        evs, on = [], None
        spans = frame_spans(self.a, self.b)
        for k, t0, _ in spans:
            shown = self.tag_on(k / FPS)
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
        label = self.label
        num_pos, (label_pos, label_size) = COUNTER_POS, (COUNTER_LABEL_POS, COUNTER_LABEL_SIZE)
        if self.grid and label:
            num_pos, label_pos, label_size = self._counter_row(label)
        else:
            label_size = diagram._fit([label], COUNTER_LABEL_SIZE, COUNTER_LABEL_W) if label else 0
        evs = overlays.count_up_events(
            self.spec["counter_kind"],
            self.spec["counter_value"],
            self.counter_t,
            self.b,
            pos=num_pos,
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
        if label:
            assert label_size >= constants.DIAGRAM_LABEL_MIN_PX, f"label too small: {label} at {label_size}px"
            x, y = label_pos
            block = (
                f"{{\\an5\\q2\\pos({x:g},{y:g})\\fs{label_size}\\1c{ass_colour(PAL['line'])}"
                f"\\3c{ass_colour(PAL['bg'])}\\bord{LABEL_BORD}\\shad0}}"
            )
            evs.append(
                dialogue(self.counter_t, self.b, TEXT_LAYER, block + escape_ass_text(label), CARD_STYLE)
            )
        return evs

    def _counter_row(self, label: str) -> tuple[tuple[float, float], tuple[float, float], int]:
        """A grid scene's number and label side by side on the number's row, ROW_GAP apart, the pair
        centred in the safe zone: (number position, label position, label size)."""
        left, right = constants.SAFE_LEFT_PX, constants.SAFE_RIGHT_PX
        num_w = diagram._px(self.spec["counter_value"], COUNTER_SIZE) + 2 * NUMBER_BORD
        size = diagram._fit([label], COUNTER_LABEL_SIZE, right - left - num_w - ROW_GAP - 2 * LABEL_BORD)
        label_w = diagram._px(label, size) + 2 * LABEL_BORD
        x0 = (left + right - num_w - ROW_GAP - label_w) / 2
        y = COUNTER_POS[1]
        return (x0 + num_w / 2, y), (x0 + num_w + ROW_GAP + label_w / 2, y), size


def trail_pts(m: Member, inst: Inst, t: float) -> list[Pt]:
    """The groove a shown ground slider leaves, in world px (none yet: empty): from its foot's back edge at
    the start to under its foot now, so the visible length is the distance slid, tapered toward the old
    end."""
    dx = slide_dx(m, t)
    if m.place != "ground" or dx < 1:
        return []
    foot, half = m.foot(inst), max(6.0, TRAIL_W * inst.height / 2)
    tail, head, y = inst.x - foot / 2, inst.x + dx - foot / 4, inst.y - half
    return [
        (tail, y - half * TRAIL_TAPER),
        (head, y - half),
        (head, y + half),
        (tail, y + half * TRAIL_TAPER),
    ]


def trail(m: Member, i: int, t: float, cam: Cam) -> str:
    # round 9: none while the subject enters from off frame, like the subject itself (shown_subjects)
    pts = trail_pts(m, m.insts[i], t) if state(m, i, t) is not None and not entering(m, t) else []
    return poly([cam(*p) for p in pts]) if pts else ""


def rot2(r: float) -> np.ndarray:
    return np.array([[math.cos(r), -math.sin(r)], [math.sin(r), math.cos(r)]])


def affine(origin: np.ndarray, size: float, rot: float, anchor: np.ndarray, cam: Cam) -> np.ndarray:
    """2x3 map from sprite px to layer px: `anchor` lands on world `origin`, then the camera."""
    lin = rot2(rot) * size * cam.z / LAYER_DIV
    sx, sy = cam(*origin)
    off = np.array([sx, sy]) / LAYER_DIV - lin @ anchor
    return np.hstack([lin, off[:, None]])


def camera_runs(cams: dict[int, tuple[Cam, list[Rect]]]) -> list[tuple[int, int, tuple[Cam, list[Rect]]]]:
    """Consecutive frames with the same camera and cut boxes, as (first, last, (camera, cuts))."""
    runs: list[tuple[int, int, tuple[Cam, list[Rect]]]] = []
    for k in sorted(cams):
        (cam, cuts), last = cams[k], runs[-1][2] if runs else None
        if runs and runs[-1][1] == k - 1 and last[0].key() == cam.key() and last[1] == cuts:
            runs[-1] = (runs[-1][0], k, runs[-1][2])
        else:
            runs.append((k, k, cams[k]))
    return runs


def theory_tag(a: float, b: float) -> str:
    x, y = THEORY_POS
    block = (
        f"{{\\an5\\pos({x},{y})\\fs{THEORY_SIZE}\\fsp8\\1c{ass_colour(PAL['ghost'])}"
        f"\\3c{ass_colour(PAL['ghost'])}\\bord0\\shad0}}"
    )
    return dialogue(a, b, TEXT_LAYER, block + "THEORY", CARD_STYLE)


def counter_label(spec: dict, headline: list[str]) -> str:
    """The counter's label in capitals, or "" when the headline already shows its whole phrase (owner,
    round 8: 'HEARD 3,219+ KM APART' over a second 'APART')."""
    label = spec.get("counter_label", "").upper() if spec["counter_kind"] != "none" else ""
    heads = re.sub(r"[^\w ]", "", " ".join(text_of(e) for e in headline))
    return "" if f" {label} " in f" {heads} " else label


def statement(text_: str, a: float, b: float) -> list[str]:
    """diagram.statement_events in capitals (a bold headline) at up to HEADLINE_SIZE, recoloured from the
    D3 palette to PAL, with a thin PAL["bg"] outline over the art; never cut, and over HEADLINE_BOTTOM."""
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
    assert joined.count("\\bord0\\shad0") == len(evs), "statement border changed upstream"
    edge = f"\\3c{ass_colour(PAL['bg'])}\\bord{HEAD_BORD}\\shad0"
    evs = [
        e.replace(old_text, ass_colour(PAL["line"]))
        .replace(old_acc, ass_colour(PAL["accent"]))
        .replace("\\bord0\\shad0", edge)
        for e in evs
    ]
    assert all(r[3] <= HEADLINE_BOTTOM for e in evs for r in text_rects(e)), f"headline too low: {text_}"
    return evs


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
    for c in (c for c in sc.calendars if c["rect"]):
        assert abs(c["reveals"][-1] - c["t"]) <= 1 / FPS, f"{where}: the calendar lands off {c['year']}"
    if sc.locate:
        info, (g0, _) = sc.locate
        lit = g0 + globe.highlight_at(info)
        assert abs(lit - times["locate"]) <= 1 / FPS, (
            f"{where}: globe lights {sc.spec['locate']['place']} at {lit:.2f}s, cue at {times['locate']:.2f}s"
        )


def body_rect(m: Member, inst: Inst, s: State, cam: Cam) -> Rect:
    """Screen box of an instance's sprite at state `s` (turned with it), without shadow or crack piece."""
    w, h = m.width(inst) * s.scale, inst.height * s.scale
    c, si = math.cos(s.rot), math.sin(s.rot)
    pts = [(s.x + dx * c - dy * si, s.y + dx * si + dy * c) for dx in (-w / 2, w / 2) for dy in (-h, 0.0)]
    xs, ys = zip(*(cam(*p) for p in pts), strict=True)
    return min(xs), min(ys), max(xs), max(ys)


def piece_rect(m: Member, inst: Inst, s: State, cam: Cam) -> Rect:
    """Screen box of a crack piece at state `s`, tilted and dropped as Scene._draw_inst draws it."""
    sp, (tilt, drop) = m.sprite, s.piece
    size = inst.height * s.scale / sp.h
    pivot = np.array([sp.pivot_x, sp.h])
    origin = np.array([s.x, s.y]) + rot2(s.rot) * size @ (pivot - np.array([sp.w / 2, sp.h])) + [0.0, drop]
    turn = rot2(s.rot + tilt) * size
    pts = [origin + turn @ (np.array([x, y]) - pivot) for x in (sp.piece_x0, sp.w) for y in (0.0, sp.h)]
    xs, ys = zip(*(cam(*p) for p in pts), strict=True)
    return min(xs), min(ys), max(xs), max(ys)


def silhouette(m: Member, inst: Inst, s: State, cam: Cam) -> list[Rect]:
    """Screen boxes of everything an instance draws at state `s`: its body and, cracked, its piece."""
    return [body_rect(m, inst, s, cam)] + ([piece_rect(m, inst, s, cam)] if s.piece else [])


def can_move(m: Member, t: float) -> bool:
    """Whether `m` may move during its beat at `t`: any motion but still, or a slide still to come."""
    seg = m.seg_at(t)
    return m.slides or (seg is not None and seg[1] != "still")


def centre_box(r: Rect) -> Rect:
    """The middle half of a box each way: what a caption may never cover."""
    w, h = (r[2] - r[0]) / 4, (r[3] - r[1]) / 4
    return r[0] + w, r[1] + h, r[2] - w, r[3] - h


def entering(m: Member, t: float) -> bool:
    """Whether `m` is still entering from off frame (a fall, a rise) at `t`."""
    seg = m.seg_at(t)
    return seg is not None and seg[1] in ENTERS and t - seg[0] < ENTERS[seg[1]]


def shown_subjects(sc: Scene, t: float) -> list[tuple[Member, Inst, State]]:
    """The instances shown at `t`, but not those still entering from off frame (a fall, a rise)."""
    out = []
    for m in sc.members:
        if entering(m, t):
            continue
        out += [(m, inst, s) for i, inst in enumerate(m.insts) if (s := state(m, i, t)) and s.scale > 0.01]
    return out


def text_of(e: str) -> str:
    return re.sub(r"\{[^}]*\}", "", e.split(",", 9)[9])


def text_rects(e: str) -> list[Rect]:
    """Boxes of a positioned text event, at both ends of a \\move: measured width (letter spacing
    included), CAP_LINE x size high, plus its border."""
    text = e.split(",", 9)[9]
    size = int(m.group(1)) if (m := re.search(r"\\fs(\d+)", text)) else constants.CAPTION_FONT_SIZE
    bord = float(m.group(1)) if (m := re.search(r"\\bord([\d.]+)", text)) else 0.0
    space = float(m.group(1)) if (m := re.search(r"\\fsp([\d.]+)", text)) else 0.0
    shown = text_of(e)
    w, h = (diagram._px(shown, size) + space * len(shown)) / 2 + bord, size * CAP_LINE / 2 + bord
    pos = re.search(r"\\pos\(([\d.]+),([\d.]+)", text)
    move = re.search(r"\\move\(([\d.]+),([\d.]+),([\d.]+),([\d.]+)", text)
    ends = [pos.groups()] if pos else [move.groups()[:2], move.groups()[2:]] if move else []
    return [(float(x) - w, float(y) - h, float(x) + w, float(y) + h) for x, y in ends]


def pad(r: Rect, px: float) -> Rect:
    return r[0] - px, r[1] - px, r[2] + px, r[3] + px


def overlaps(p: Rect, q: Rect) -> bool:
    return p[0] < q[2] and q[0] < p[2] and p[1] < q[3] and q[1] < p[3]


def crosses(polys: list[np.ndarray], r: Rect) -> bool:
    """Whether any closed polygon's outline enters `r` (Liang-Barsky on every edge at once)."""
    p0 = np.concatenate(polys)
    d = np.concatenate([np.roll(p, -1, axis=0) for p in polys]) - p0
    tmin, tmax = np.zeros(len(p0)), np.ones(len(p0))
    for p, q in (
        (-d[:, 0], p0[:, 0] - r[0]),
        (d[:, 0], r[2] - p0[:, 0]),
        (-d[:, 1], p0[:, 1] - r[1]),
        (d[:, 1], r[3] - p0[:, 1]),
    ):
        with np.errstate(divide="ignore", invalid="ignore"):
            u = q / p
        tmin = np.where(p < 0, np.maximum(tmin, u), tmin)
        tmax = np.where(p > 0, np.minimum(tmax, u), tmax)
        tmax = np.where((p == 0) & (q < 0), -1.0, tmax)
    return bool((tmin <= tmax).any())


def check_lines(scenes: list[Scene], under: str, over: str, boxes: list, where: str) -> None:
    """No backdrop line (waves, ground marks, wind, outlined ripples, bubbles and rings, the water's surface
    row in the sprite layer) crosses a text box shown at the same time, LINE_ALLOW px allowed. `boxes` is
    (start, end, box, name): the captions, headlines and counter labels. The ice's edges, cracks and glints
    are lines (U_ICE_LINE); filled dots (snow, dust, splash), the ice fill and subjects are not."""
    lines = [(e, (U_GROUND, U_ICE_LINE, U_RING)) for e in under.splitlines()] + [
        (e, (O_PART, O_RING)) for e in over.splitlines()
    ]
    for e, layers in lines:
        if not e.startswith("Dialogue:") or "\\p1}" not in e or int(e.split(",")[0].split()[1]) not in layers:
            continue
        path = e.split("\\p1}", 1)[1].split("{")[0]
        if " b " in f" {path}" and "\\1a&HFF&" not in e:
            continue
        s, t = secs(e.split(",")[1]), secs(e.split(",")[2])
        live = [
            ((c[0] + LINE_ALLOW, c[1] + LINE_ALLOW, c[2] - LINE_ALLOW, c[3] - LINE_ALLOW), name)
            for a, b, c, name in boxes
            if a < t and s < b
        ]
        polys = sprites.bezier_subpaths(path) if live else []
        hit = next(((r, name) for r, name in live if polys and crosses(polys, r)), None)
        assert hit is None, f"{where}: a line crosses {hit[1]} {hit[0]} at {s:.2f}s: {e[:60]}"
    for sc in (s for s in scenes if s.water):
        for k, cam in sc.cams.items():
            y = cam(0, WATER_Y)[1]
            hit = next(
                (
                    (c, name)
                    for a, b, c, name in boxes
                    if a <= k / FPS < b and c[1] + LINE_ALLOW < y < c[3] - LINE_ALLOW
                ),
                None,
            )
            assert hit is None or sc.globe_on(k / FPS), (
                f"{where}: the waterline crosses {hit[1]} {hit[0]} at {k / FPS:.2f}s"
            )


def check_overlays(scenes: list[Scene], under: str, over: str, captions: str, where: str) -> None:
    """The text over the art never hides a subject, and nothing cuts the art inside the frame:
    - no drawing has a clip;
    - every caption stays in the platform safe zone and, at every frame it shows, covers no shown
      subject's centre box, through the real camera; in a wide shot, none of a subject that can move
      during its beat (its whole silhouette, crack piece included);
    - no subject meets the headline, in any frame;
    - in a counter scene the number never meets its label, and no subject is behind either;
    - no backdrop line crosses a caption, a headline, a counter's label or number, or THEORY (check_lines);
    - round 9: every shown subject and trail stays inside the safe x range, X_RANGE, in every frame;
    - round 9: the globe meets no text box shown with it, at any zoom step (check_globe);
    - a calendar sits in free space and shows one whole date every frame (check_calendars).
    Ground, water and filled particles under the text are fine; a subject entering from off frame is free."""
    assert "\\clip(" not in under + over, f"{where}: a clip cuts the art inside the frame"
    caps = caption_rects(captions)
    for _, _, c in caps:
        assert c[3] <= constants.SAFE_BOTTOM_PX, f"{where}: caption below the safe zone: {c}"
    drawn = [e for e in over.splitlines() if e.startswith("Dialogue:")]
    texts = [e for e in drawn if "\\p1" not in e]
    tags = [
        (secs(e.split(",")[1]), secs(e.split(",")[2]), r, "THEORY")
        for e in texts
        if text_of(e) == "THEORY"
        for r in text_rects(e)
    ]
    line_boxes = [(a, b, c, "caption") for a, b, c in caps] + tags
    for sc in scenes:
        boxes = [(ca, cb, c, "caption") for ca, cb, c in caps if ca < sc.b and sc.a < cb]
        boxes += [x for x in tags if x[0] < sc.b and sc.a < x[1]]
        lines = {text_of(e) for e in sc.headline}
        heads = [
            (sc.a, sc.b, r, "headline")
            for e in texts
            if text_of(e) in lines and abs(secs(e.split(",")[1]) - sc.a) <= 1 / FPS
            for r in text_rects(e)
        ]
        boxes += heads
        line_boxes += heads
        if sc.counter:
            mine = [e for e in texts if sc.a <= secs(e.split(",")[1]) < sc.b]
            label = sc.label
            labels = [  # the headline can hold the same word, from the scene's start
                (e, r)
                for e in mine
                if label and text_of(e) == label and secs(e.split(",")[1]) >= sc.counter_t - 1 / FPS
                for r in text_rects(e)
            ]
            numbers = [(e, r) for e in mine if "\\move(" in e for r in text_rects(e)]
            for _, n in numbers:
                hit = next((r for _, r in labels if overlaps(n, r)), None)
                assert hit is None, f"{where}: the number {n} meets its label {hit}"
            boxes += [
                (secs(e.split(",")[1]), secs(e.split(",")[2]), r, text_of(e)) for e, r in labels + numbers
            ]
            line_boxes += [
                (secs(e.split(",")[1]), secs(e.split(",")[2]), r, name)
                for name, found in (("label", labels), ("number", numbers))
                for e, r in found
            ]
        for k, cam in sc.cams.items():
            t = k / FPS
            if sc.globe_on(t):
                continue
            live = [(r, name) for a, b, r, name in boxes if a <= t < b]
            wide = sc.shot_at(k).kind == "wide"
            for m, inst, s in shown_subjects(sc, t):
                parts = silhouette(m, inst, s, cam)
                out = next((p for p in parts if not in_safe_x(p)), None)
                assert out is None, f"{where}: {m.id} {out} leaves the safe frame at {t:.2f}s"
                whole = wide and can_move(m, t)
                for r, name in live:
                    if name == "caption":
                        hit = (
                            any(overlaps(p, r) for p in parts) if whole else overlaps(centre_box(parts[0]), r)
                        )
                        assert not hit, f"{where}: caption {r} covers {m.id} at {t:.2f}s"
                    else:
                        assert not any(overlaps(p, r) for p in parts), (
                            f"{where}: {name} {r}: {m.id} hides behind it at {t:.2f}s"
                        )
        if sc.locate:
            check_globe(sc, drawn, boxes, where)
    for sc in scenes:
        check_calendars(sc, drawn, where)
    for e in under.splitlines():
        if e.startswith(f"Dialogue: {U_TRAIL},"):
            out = next((b for b in subpath_boxes(e) if not in_safe_x(b)), None)
            assert out is None, (
                f"{where}: a trail {out} leaves the safe frame at {secs(e.split(',')[1]):.2f}s"
            )
    check_lines(scenes, under, over, line_boxes, where)


def in_safe_x(r: Rect) -> bool:
    """Round 9: whether a box is inside the safe x range, X_RANGE (1 px of rounding allowed), or wholly
    above or below the frame, where nothing of it shows."""
    return X_RANGE[0] - 1 <= r[0] and r[2] <= X_RANGE[1] + 1 or r[3] <= 0 or r[1] >= HEIGHT


def subpath_boxes(e: str) -> list[Rect]:
    """The box of each subpath of a drawing event."""
    out = []
    for sub in e.split("\\p1}", 1)[1].split("{")[0].split("m ")[1:]:
        nums = [float(v) for v in re.findall(r"-?[\d.]+", sub)]
        out.append((min(nums[0::2]), min(nums[1::2]), max(nums[0::2]), max(nums[1::2])))
    return out


def check_globe(sc: Scene, drawn: list[str], boxes: list, where: str) -> None:
    """Round 9: in every globe frame, read from its drawn layers, the globe (everything on O_GLOBE,
    trimmed to the mask's window, its outline included) meets no text box shown with it."""
    g0, g1 = sc.locate[1]
    mine = [
        e
        for e in drawn
        if "\\p1}" in e
        and O_GLOBE <= int(e.split(",")[0].split()[1]) <= O_GLOBE_MASK
        and secs(e.split(",")[1]) < g1
        and g0 < secs(e.split(",")[2])
    ]
    for k, _, _ in frame_spans(g0, g1):
        t = k / FPS
        live = [e for e in mine if secs(e.split(",")[1]) <= t < secs(e.split(",")[2])]
        box = union([path_box(e) for e in live if e.startswith(f"Dialogue: {O_GLOBE},")])
        for e in (e for e in live if e.startswith(f"Dialogue: {O_GLOBE_MASK},")):
            window = pad(union(subpath_boxes(e)[1:]), LINE_PX)  # the first subpath covers the frame
            box = (
                max(box[0], window[0]),
                max(box[1], window[1]),
                min(box[2], window[2]),
                min(box[3], window[3]),
            )
        hit = next(((r, name) for a, b, r, name in boxes if a <= t < b and overlaps(box, r)), None)
        assert hit is None, f"{where}: the globe {box} meets {hit[1]} {hit[0]} at {t:.2f}s"


def union(boxes: list[Rect]) -> Rect:
    return (
        min(b[0] for b in boxes),
        min(b[1] for b in boxes),
        max(b[2] for b in boxes),
        max(b[3] for b in boxes),
    )


def path_box(e: str) -> Rect:
    """The box of a drawing event's points."""
    return union(subpath_boxes(e))


def holds(outer: Rect, r: Rect) -> bool:
    return outer[0] <= r[0] and outer[1] <= r[1] and r[2] <= outer[2] and r[3] <= outer[3]


def calendar_texts(c: dict, cal: list[str], t: float, where: str) -> list[str]:
    """The texts calendar `c` shows at `t`, read from its drawn events `cal`: those no page on a higher
    layer meets (text boxes trimmed by LINE_ALLOW). A text half covered fails: half a date is no date."""
    live = [e for e in cal if secs(e.split(",")[1]) <= t < secs(e.split(",")[2])]
    pages = [(int(e.split(",")[0].split()[1]), path_box(e)) for e in live if "\\p1}" in e]
    shown = []
    for e in (e for e in live if "\\p1}" not in e):
        layer, r = int(e.split(",")[0].split()[1]), pad(text_rects(e)[0], -LINE_ALLOW)
        above = [p for up, p in pages if up > layer and overlaps(p, r)]
        assert all(holds(p, r) for p in above), (
            f"{where}: calendar {c['year']} half covers {text_of(e)} at {t:.2f}s"
        )
        if not above:
            shown.append(text_of(e))
    return shown


def check_calendars(sc: Scene, over: list[str], where: str) -> None:
    """Round 8: a calendar meets no subject silhouette and no line-cut box in any frame it shows, and
    never shows over the globe. Round 9: every frame it shows, read from its drawn layers, shows one
    whole date (round 8's falling page blanked it)."""
    for c in (c for c in sc.calendars if c["rect"]):
        r = c["rect"]
        cal = [
            e
            for e in over
            if O_CAL <= int(e.split(",")[0].split()[1]) <= O_CAL_RINGS
            and secs(e.split(",")[1]) < c["end"]
            and c["start"] < secs(e.split(",")[2])
        ]
        for k, _, _ in frame_spans(c["start"], c["end"]):
            t = k / FPS
            texts = calendar_texts(c, cal, t, where)
            years = [x for x in texts if YEAR_RE.match(x)]
            months = [x for x in texts if x.lower() in MONTHS]
            ok = (
                len(years) == 1
                and len(months) == (1 if c["month"] else 0)
                and len(texts) == len(years + months)
            )
            assert ok, f"{where}: calendar {c['year']} shows {texts} at {t:.2f}s"
            assert not sc.globe_on(t), f"{where}: calendar {c['year']} over the globe at {t:.2f}s"
            for m, inst, s in shown_subjects(sc, t):
                hit = any(overlaps(p, r) for p in silhouette(m, inst, s, sc.cams[k]))
                assert not hit, f"{where}: calendar {c['year']} {r} on {m.id} at {t:.2f}s"
            gap = next((b for b in sc.cuts_at(t) if overlaps(b, r)), None)
            assert gap is None, f"{where}: calendar {c['year']} on a line gap {gap} at {t:.2f}s"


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
    info: dict = {"cues": [], "shots": [], "dropped": [], "calendars": [], "trail_px": []}
    ranges = word_ranges(script)
    for i, (s, sc, (a, b)) in enumerate(zip(spec["scenes"], script.scenes, windows, strict=True)):
        where = f"scene {i + 1}"
        times = cue_times(s, words, ranges[i], timings, where)
        kept, kept_times, lost = drop_members(s, times, gone)
        scene = Scene(kept, sc.on_screen_text, a, b, kept_times, sprite_of, seed=i)
        check_camera(scene, where)
        check_cues(scene, kept_times, where)
        u, o = scene.under_events(), scene.over_events()
        check_events(u + o, a, b, where, s.get("counter_value") if s["counter_kind"] != "none" else None)
        under += u
        over += o
        scenes.append(scene)
        info["dropped"] += [{"scene": i + 1, **d} for d in lost]
        info["calendars"] += [  # a skipped calendar (no free room) is reported, never silent
            {"scene": i + 1, "date": f"{c['month']} {c['year']}".strip(), "scale": c["scale"] or "skipped"}
            for c in scene.calendars
        ]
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
    h, w = HEIGHT // LAYER_DIV, WIDTH // LAYER_DIV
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
        if i >= 3:  # the first three scenes' fake globe cues do not line up
            check_cues(sc, times, f"coverage {i}")
        under, over = sc.under_events(), sc.over_events()
        check_overlays([sc], "\n".join(under), "\n".join(over), "", f"coverage {i}")
        evs = under + over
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


def plain_captions(ass: str) -> str:
    """build_ass output as plain word captions over the art, at CAP_Y (as low as a two-line caption fits
    the platform safe zone): PAL text with a thin PAL["bg"] outline, no box or shadow, the accent as the
    word highlight."""
    text, bg = (f"&H00{PAL[k][4:6]}{PAL[k][2:4]}{PAL[k][0:2]}" for k in ("text", "bg"))
    old_style = f"{WHITE},{WHITE},{BLACK},{BLACK},1,0,0,0,100,100,0,0,1,6,0,5"
    new_style = f"{text},{text},{bg},{BLACK},1,0,0,0,100,100,0,0,1,{CAP_BORD},0,5"
    old_pos, new_pos = f"\\pos({CAP_X:g},{CAP_POS_Y:g})", f"\\pos({CAP_X:g},{CAP_Y:g})"
    assert ass.count(old_style) == 1, "caption style changed upstream"
    assert ass.count(old_pos) == ass.count("Dialogue:"), "caption position changed upstream"
    ass = ass.replace(old_style, new_style).replace(old_pos, new_pos)
    return ass.replace(f"{HIGHLIGHT}&", ass_colour(PAL["accent"]))


# ---------- FFmpeg ----------


def render_args(
    under: Path, over: Path, captions: Path, voice: Path, out: Path, measured: dict[str, str], n_frames: int
) -> list[str]:
    fonts = f":fontsdir={compose.subtitles_filter_value(ROOT / FONTS_DIR)}"

    def subs(p: Path) -> str:
        return f"subtitles=filename={compose.subtitles_filter_value(p)}{fonts}"

    lw, lh = WIDTH // LAYER_DIV, HEIGHT // LAYER_DIV
    scale = f"scale={WIDTH}:{HEIGHT}," if LAYER_DIV != 1 else ""
    graph = (
        f"[0:v]{subs(under)}[u];[1:v]{scale}format=rgba[s];"
        f"[u][s]overlay=0:0:eof_action=pass[o];"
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
    """Non-background bounding box of a half-size frame, in full-size px, between the headline and the
    caption zone."""
    top = HEADLINE_BOTTOM // 2
    bg = sprites.rgb(PAL["bg"]).astype(np.int32)
    mask = np.abs(img[top : int(CAPTION_TOP) // 2].astype(np.int32) - bg).sum(axis=2) > 60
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
        report.append(
            {
                "scene": i + 1,
                "fill": fill_box(settled[i]),
                "edge_black_share": round(float(edge.mean()), 4),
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
    captions = plain_captions(build_ass(timings))
    check_overlays(scenes, under, over, captions, tag)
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
        "calendars": info["calendars"],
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

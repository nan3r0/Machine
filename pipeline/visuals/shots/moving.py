"""Shots built on a movement or a reveal (Phase 3h, task p3h-shots-b): locate, timeline, xray, crack,
travel.

Each drawer follows shots.types.Drawer (see posed.py). A cast id with no sprite, or a place not in
assets/geo/world.json, raises ToonError. Contract: signatures and docstrings are the Architect's.
"""

import math

import numpy as np

from pipeline import constants as c
from pipeline.schema import CrackShot, LocateShot, TimelineShot, TravelShot, XrayShot
from pipeline.visuals import ass_kit, diagram
from pipeline.visuals.shots import draw, look
from pipeline.visuals.shots.types import Ctx, Layer, Picture
from pipeline.visuals.toon import globe
from pipeline.visuals.toon.sprites import Sprite
from pipeline.visuals.toon.types import ToonError, ease

Pt = tuple[float, float]
Rgb = tuple[int, int, int]
FOCUS = c.SHOT_FOCUS
BOX_W, BOX_H = c.SHOT_SUBJECT_BOX
_WHITE: Rgb = (255, 255, 255)

# The timeline page: TOON_CAL_SIZE fitted to the subject box (look.fit's rule), its header a share of it.
_PAGE_W = min(BOX_W, BOX_H * c.TOON_CAL_SIZE[0] / c.TOON_CAL_SIZE[1])
_PAGE_H = _PAGE_W * c.TOON_CAL_SIZE[1] / c.TOON_CAL_SIZE[0]
_PAGE_HEAD = _PAGE_H * c.TOON_CAL_HEAD / c.TOON_CAL_SIZE[1]
_BODY_Y = FOCUS[1] - _PAGE_H / 2 + _PAGE_HEAD + (_PAGE_H - _PAGE_HEAD) / 2  # where the date sits
_HEAD_TINTS = ("gold", "red")  # header colour of the start page, then of the end page

_TRAVEL_STEP = {"right": (1.0, 0.0), "left": (-1.0, 0.0), "down": (0.0, 1.0), "up": (0.0, -1.0)}


def _subject(ctx: Ctx, cast_id: str) -> tuple[Sprite, str]:
    if cast_id not in ctx.sprites:
        raise ToonError(f"shot: no sprite for cast id {cast_id!r}")
    if cast_id not in ctx.tints:
        raise ToonError(f"shot: no tint for cast id {cast_id!r}")
    return ctx.sprites[cast_id], ctx.tints[cast_id]


def _hex(rgb: Rgb) -> str:
    return "".join(f"{v:02X}" for v in rgb)


def _span(ts: float, span: tuple[float, float]) -> float:
    """Eased progress of the shot-clock time `ts` through `span` (start, end)."""
    return ease((ts - span[0]) / (span[1] - span[0]))


def _entrance(ts: float) -> tuple[float, float]:
    """(pop scale, px the subject still has to fall) `ts` s after the cut."""
    e = look.pop(ts / c.SHOT_ENTER_S)
    return e, (1 - e) * c.SHOT_ENTER_FALL_PX


def _rings(drawing: str) -> list[np.ndarray]:
    """The rings of an ASS drawing ("m x y l x y x y ..." per ring) as (n, 2) arrays."""
    return [
        np.array(chunk.replace("l", " ").split(), np.float64).reshape(-1, 2)
        for chunk in drawing.split("m")[1:]
    ]


def _on_screen(ring: np.ndarray, pad: float = 0.0) -> bool:
    lo, hi = ring.min(axis=0), ring.max(axis=0)
    return bool(hi[0] >= -pad and lo[0] <= c.WIDTH + pad and hi[1] >= -pad and lo[1] <= c.HEIGHT + pad)


def _ellipse(centre: Pt, rx: float, ry: float) -> np.ndarray:
    """A ring whose chords sit within a sub-sample (1 / POLYGON_SUPERSAMPLE px) of the curve."""
    r = max(rx, ry, 1.0)
    n = max(8, math.ceil(math.pi / math.acos(1 - 1 / (draw.POLYGON_SUPERSAMPLE * r))))
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return np.stack([centre[0] + rx * np.cos(a), centre[1] + ry * np.sin(a)], axis=1)


def _rect(x0: float, y0: float, x1: float, y1: float) -> np.ndarray:
    return np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], np.float64)


def _trace(layer: Layer, ring: np.ndarray, width: float, rgb: Rgb) -> None:
    """Stroke a closed ring one segment at a time, skipping segments off the frame (a stroke of a
    whole ring costs its bounding box per segment)."""
    pts = np.vstack([ring, ring[:1]])
    a, b = pts[:-1], pts[1:]
    pad = width + 2
    live = (
        (np.maximum(a[:, 0], b[:, 0]) >= -pad) & (np.minimum(a[:, 0], b[:, 0]) <= c.WIDTH + pad)
        & (np.maximum(a[:, 1], b[:, 1]) >= -pad) & (np.minimum(a[:, 1], b[:, 1]) <= c.HEIGHT + pad)
    )
    for p, q in zip(a[live], b[live], strict=True):
        draw.stroke(layer, [(float(p[0]), float(p[1])), (float(q[0]), float(q[1]))], width, rgb)


def _gradient_fill(layer: Layer, rings: list[np.ndarray], rows: Pt, stops: tuple[Rgb, Rgb],
                   opacity: float = 1.0) -> None:
    """The union of `rings` filled with a vertical two-stop gradient over `rows` (top, bottom) at
    `opacity`. draw.polygon fills one flat colour, so the rings go to a scratch mask first."""
    rings = [r for r in rings if _on_screen(r)]
    if not rings:
        return
    mask = look.new_layer()
    for ring in rings:
        draw.polygon(mask, [ring], _WHITE)
    every = np.concatenate(rings)
    x0, y0 = max(0, int(every[:, 0].min())), max(0, int(every[:, 1].min()))
    x1, y1 = min(c.WIDTH, int(every[:, 0].max()) + 2), min(c.HEIGHT, int(every[:, 1].max()) + 2)
    a = mask[y0:y1, x0:x1, 3:] / 255 * opacity
    y = np.arange(y0, y1, dtype=np.float32)[:, None, None]
    k = np.clip((y - rows[0]) / max(rows[1] - rows[0], 1), 0, 1)
    light, dark = (np.array(s, np.float32) for s in stops)
    dst = layer[y0:y1, x0:x1]
    dst *= 1 - a
    dst[..., :3] += (light + (dark - light) * k) * a
    dst[..., 3:] += 255 * a


def _light(layer: Layer, drawing: str, rows: Pt, opacity: float) -> None:
    """A lit place: filled gold, outlined in the highlight colour."""
    rings = _rings(drawing)
    _gradient_fill(layer, rings, rows, c.LOOK_TINTS["gold"], opacity)
    for ring in rings:
        _trace(layer, ring, c.SHOT_GLOBE_LINE_PX[1], c.LOOK_RGB["text"])


def locate(shot: LocateShot, t: float, ctx: Ctx) -> Picture:
    """A globe in numpy (toon.globe.find and toon.globe.paths rings, filled with shots.draw): sea
    LOOK_RGB["xray"], land a LOOK_LAND fill, outlines LOOK_RGB["line"], turning to the place and
    zooming in; the place's country (and region) filled LOOK_TINTS["gold"] and outlined in
    LOOK_RGB["text"]. Never dust."""
    place = globe.find(shot.place)
    ts = look.shot_time(t, ctx.length)
    layer = look.new_layer()
    r0 = c.GLOBE_R0 * look.pop(ts / c.SHOT_ENTER_S)
    if r0 < 1:  # globe.paths divides by r0
        return Picture(layer)
    g = globe.paths(place, ts, FOCUS, r0)
    rows = (FOCUS[1] - g.r, FOCUS[1] + g.r)
    rim = _ellipse(FOCUS, g.r, g.r)
    draw.polygon(layer, [rim], c.LOOK_RGB["xray"])
    land = _rings(g.land)
    _gradient_fill(layer, land, rows, c.LOOK_LAND)
    for ring in land:
        _trace(layer, ring, c.SHOT_GLOBE_LINE_PX[0], c.LOOK_RGB["line"])
    for cap in g.marine:
        _gradient_fill(layer, _rings(cap), rows, c.LOOK_TINTS["gold"], c.SHOT_GLOBE_CAP_ALPHA)
    _light(layer, g.country, rows, 1 - g.country_alpha / 255)
    _light(layer, g.state, rows, 1.0)
    _trace(layer, rim, c.SHOT_LINE_PX, c.LOOK_RGB["line"])
    return Picture(layer)


def _flip(shot: TimelineShot, ts: float) -> tuple[float, int]:
    """(the page's height as a share of its full height, 0 for the start page or 1 for the end page):
    the page turns about the date's line, showing the end page once past the halfway turn."""
    if not shot.end:
        return 1.0, 0
    p = min(1.0, max(0.0, (ts - c.SHOT_FLIP_S[0]) / (c.SHOT_FLIP_S[1] - c.SHOT_FLIP_S[0])))
    return abs(math.cos(math.pi * p)), int(p >= 0.5)


def timeline(shot: TimelineShot, t: float, ctx: Ctx) -> Picture:
    """A calendar page drawn in numpy (flat fill, outline) that enters and, when `end` is set, flips
    once toward the end date. The dates themselves are text (`timeline_texts`)."""
    ts = look.shot_time(t, ctx.length)
    scale, side = _flip(shot, ts)
    _, fall = _entrance(ts)
    ink, edge = c.LOOK_RGB["line"], c.SHOT_LINE_PX
    half_w, height = _PAGE_W / 2, max(_PAGE_H * scale, edge)  # edge on, the page never vanishes
    above = (_BODY_Y - FOCUS[1] + _PAGE_H / 2) / _PAGE_H  # share of the page above the date's line
    top = _BODY_Y - fall - height * above
    bottom = top + height
    layer = look.new_layer()
    draw.polygon(layer, [_rect(FOCUS[0] - half_w, top, FOCUS[0] + half_w, bottom)], ink)
    if height > 2 * edge:
        left, right = FOCUS[0] - half_w + edge, FOCUS[0] + half_w - edge
        head = top + _PAGE_HEAD * scale
        draw.polygon(layer, [_rect(left, top + edge, right, bottom - edge)], c.LOOK_RGB["text"])
        draw.polygon(layer, [_rect(left, top + edge, right, head)], c.LOOK_TINTS[_HEAD_TINTS[side]][0])
        hole = c.TOON_CAL_HOLE[0] * _PAGE_W / c.TOON_CAL_SIZE[0]
        for x in (FOCUS[0] - half_w / 2, FOCUS[0] + half_w / 2):
            draw.polygon(layer, [_ellipse((x, (top + head) / 2), hole, hole * scale)], ink)
    return Picture(layer)


def timeline_texts(shot: TimelineShot, start: float, end: float) -> list[str]:
    """ASS Dialogue events on the calendar page at SHOT_TEXT_SIZE, smaller when a date is too wide
    for the page: `start` from `start`, then, when `end` is set, `end` from the flip until `end`;
    ASS-escaped. Every event lies within [start, end]."""
    speed = look.shot_time(1.0, end - start)  # the drawer's shot clock, run backwards
    landed = start + c.SHOT_ENTER_S / speed  # the page has settled; the date sits still on it
    flip_from, flip_to = (start + s / speed for s in c.SHOT_FLIP_S)
    turn = (flip_from + flip_to) / 2
    ink, pos = _hex(c.LOOK_RGB["line"]), (FOCUS[0], _BODY_Y)

    def event(text: str, a: float, b: float, tags: str = "") -> str:
        line = " ".join(text.split())
        size = diagram._fit([line], c.SHOT_TEXT_SIZE, _PAGE_W - 4 * c.SHOT_LINE_PX)
        return ass_kit.text_event(line, a, b, 0, pos, size, ink, tags)

    if not shot.end:
        return [event(shot.start, landed, end)]
    flatten = f"\\t({(flip_from - landed) * 1000:.0f},{(turn - landed) * 1000:.0f},\\fscy0)"
    unfold = f"\\fscy0\\t(0,{(flip_to - turn) * 1000:.0f},\\fscy100)"
    return [event(shot.start, landed, turn, flatten), event(shot.end, turn, end, unfold)]


def _see_through(layer: Layer, shell: Sprite, inner: tuple[Sprite, str], inner_at: Pt, inner_w: float,
                 shell_w: float, y: int) -> None:
    """Replace the rows of `layer` above `y` with the shell drawn flat x-ray colour and the inner
    subject shown inside its silhouette."""
    flat = look.new_layer()
    look.put(flat, shell, "xray", FOCUS, shell_w)
    seen = look.new_layer()
    look.put(seen, inner[0], inner[1], inner_at, inner_w)
    seen *= flat[..., 3:] / 255
    flat *= 1 - seen[..., 3:] / 255
    flat += seen
    layer[:y] = flat[:y]


def _inner_width(inner: Sprite, outer: Sprite, outer_w: float) -> float:
    """The width of a subject hidden in `outer` drawn `outer_w` wide: it fits SHOT_XRAY_INNER_SHARE of
    the outer one's width and height."""
    share = c.SHOT_XRAY_INNER_SHARE
    return look.fit(inner, share * outer_w, share * outer_w * outer.h / outer.w)


def xray(shot: XrayShot, t: float, ctx: Ctx) -> Picture:
    """`inner` shows fitted to SHOT_XRAY_INNER_SHARE of the shell's width and height; the shell closes
    over it as two halves over SHOT_XRAY_CLOSE_S; a LOOK_RGB["scan"] line sweeps down over
    SHOT_XRAY_SCAN_S and the shell it has passed turns flat LOOK_RGB["xray"] with the inner subject
    visible inside."""
    shell, shell_tint = _subject(ctx, shot.shell)
    inner, inner_tint = _subject(ctx, shot.inner)
    ts = look.shot_time(t, ctx.length)
    shell_w = look.fit(shell, BOX_W, BOX_H) * look.push(t, ctx.length)
    e, fall = _entrance(ts)
    inner_w, inner_at = _inner_width(inner, shell, shell_w) * e, (FOCUS[0], FOCUS[1] - fall)
    layer = look.new_layer()
    look.put(layer, inner, inner_tint, inner_at, inner_w)
    close = _span(ts, c.SHOT_XRAY_CLOSE_S)
    if close >= 1:  # two halves would leave a faint seam
        look.put(layer, shell, shell_tint, FOCUS, shell_w)
    elif close > 0:
        reach = (1 - close) * c.WIDTH
        look.put(layer, shell, shell_tint, (FOCUS[0] - reach, FOCUS[1]), shell_w, part="main")
        look.put(layer, shell, shell_tint, (FOCUS[0] + reach, FOCUS[1]), shell_w, part="piece")
    scan = _span(ts, c.SHOT_XRAY_SCAN_S)
    if scan > 0:
        shell_h = shell_w * shell.h / shell.w
        y = round(FOCUS[1] - shell_h / 2 + shell_h * scan)
        _see_through(layer, shell, (inner, inner_tint), inner_at, inner_w, shell_w, y)
        if scan < 1:
            half = shell_w / 2
            draw.stroke(layer, [(FOCUS[0] - half, y), (FOCUS[0] + half, y)], c.SHOT_LINE_PX,
                        c.LOOK_RGB["scan"])
    return Picture(layer)


def _crack_seam(sprite: Sprite) -> tuple[float, float]:
    """(overlap, middle) of the crack's columns in sprite px: how far the main part runs past the
    piece's first column, and the column midway between those two edges. The crack is jagged, so the
    parts overlap in x until they are moved apart by at least the overlap."""
    main = np.nonzero((sprite.alpha * ~sprite.piece).max(axis=0) > 0)[0]
    piece = np.nonzero((sprite.alpha * sprite.piece).max(axis=0) > 0)[0]
    if not len(main) or not len(piece):
        return 0.0, sprite.w / 2
    main_end, piece_start = float(main[-1] + 1), float(piece[0])
    return max(0.0, main_end - piece_start), (main_end + piece_start) / 2


def crack(shot: CrackShot, t: float, ctx: Ctx) -> Picture:
    """The subject's crack (its Sprite.piece split) grows and the two parts move apart over
    SHOT_CRACK_S, leaving a clear gap between them; `inner`, when set, shows in the gap. Until
    SHOT_CRACK_S starts only the whole subject is drawn."""
    sprite, tint = _subject(ctx, shot.subject)
    inner = _subject(ctx, shot.inner) if shot.inner else None
    ts = look.shot_time(t, ctx.length)
    e, fall = _entrance(ts)
    overlap, middle = _crack_seam(sprite)
    zoom = look.push(t, ctx.length) * e
    # the fully opened crack, gap included, fits the subject box at the end of the push
    width = look.fit(sprite, (BOX_W - c.SHOT_PAIR_GAP) / (1 + overlap / sprite.w), BOX_H) * zoom
    scale = width / sprite.w
    apart = (overlap * scale + c.SHOT_PAIR_GAP * zoom) * _span(ts, c.SHOT_CRACK_S)
    centre = (FOCUS[0], FOCUS[1] - fall)
    layer = look.new_layer()
    if not apart:  # two parts side by side would show the seam
        look.put(layer, sprite, tint, centre, width)
        return Picture(layer)
    if inner:
        at = (centre[0] + (middle - sprite.w / 2) * scale, centre[1])
        look.put(layer, inner[0], inner[1], at, _inner_width(inner[0], sprite, width))
    look.put(layer, sprite, tint, (centre[0] - apart / 2, centre[1]), width, part="main")
    look.put(layer, sprite, tint, (centre[0] + apart / 2, centre[1]), width, part="piece")
    return Picture(layer)


def travel(shot: TravelShot, t: float, ctx: Ctx) -> Picture:
    """The subject moves in `direction` at SHOT_TRAVEL_PX_S (it enters from the opposite side), so its
    middle at a later t lies further that way."""
    sprite, tint = _subject(ctx, shot.subject)
    ts = look.shot_time(t, ctx.length)
    behind = max(0.0, c.SHOT_REVEAL_S - ts) * c.SHOT_TRAVEL_PX_S  # it reaches SHOT_FOCUS at SHOT_REVEAL_S
    dx, dy = _TRAVEL_STEP[shot.direction]
    layer = look.new_layer()
    look.put(layer, sprite, tint, (FOCUS[0] - dx * behind, FOCUS[1] - dy * behind),
             look.fit(sprite, BOX_W, BOX_H) * look.push(t, ctx.length))
    return Picture(layer)

"""Shots that pose cast sprites in frame (Phase 3h, task p3h-shots-a): hero, many, versus, cause, detail.

Each drawer follows shots.types.Drawer: one subject idea, its entrance over SHOT_ENTER_S (look.pop),
the slow push (look.push), sprites through look.put with the plan's tint, about SHOT_FOCUS, inside
SHOT_SUBJECT_BOX. A cast id with no sprite raises ToonError. Contract: signatures and docstrings are
the Architect's.
"""

import math
from collections.abc import Sequence

import numpy as np

from pipeline import constants as c
from pipeline.schema import CauseShot, DetailShot, HeroShot, ManyShot, VersusShot
from pipeline.visuals import ass_kit
from pipeline.visuals.shots import draw, look
from pipeline.visuals.shots.types import Ctx, Layer, Picture
from pipeline.visuals.toon.sprites import Sprite
from pipeline.visuals.toon.types import ToonError

Pt = tuple[float, float]
FOCUS = c.SHOT_FOCUS
BOX_W, BOX_H = c.SHOT_SUBJECT_BOX
_HALF_W = min(FOCUS[0] - c.SAFE_LEFT_PX, c.SAFE_RIGHT_PX - FOCUS[0])  # safe px either side of the centre

# Glyph geometry in glyph units (data, not tuning): marks and arrows are drawn as polylines times a size.
_ARC = np.radians(np.linspace(190, -70, 24))
_QUESTION = np.vstack([
    np.stack([0.5 * np.cos(_ARC), -0.45 - 0.5 * np.sin(_ARC)], 1),
    [[0.0, 0.32], [0.0, 0.42]],
])
_QUESTION_DOT = (0.0, 0.98, 0.15)  # x, y, radius
_CHECK = np.array([[-0.55, 0.0], [-0.15, 0.45], [0.6, -0.5]])
_CROSS = [np.array([[-0.5, -0.5], [0.5, 0.5]]), np.array([[0.5, -0.5], [-0.5, 0.5]])]
_ARROW_HEAD = np.array([[-0.5, -0.5], [0.0, 0.0], [0.5, -0.5]])  # points down at the origin
_MARKS = {"question": ("hot", [_QUESTION]), "check": ("gold", [_CHECK]), "cross": ("alert", _CROSS)}
# Where the focus part sits in the sprite, as shares of its width and height.
_FOCUS_AT = {"centre": (0.5, 0.5), "top": (0.5, 0.25), "bottom": (0.5, 0.75), "left": (0.25, 0.5),
             "right": (0.75, 0.5)}


def _subject(ctx: Ctx, cast_id: str) -> tuple[Sprite, str]:
    if cast_id not in ctx.sprites:
        raise ToonError(f"shot: no sprite for cast id {cast_id!r}")
    if cast_id not in ctx.tints:
        raise ToonError(f"shot: no tint for cast id {cast_id!r}")
    return ctx.sprites[cast_id], ctx.tints[cast_id]


def _rgb(name: str) -> tuple[int, int, int]:
    return c.LOOK_TINTS["gold"][0] if name == "gold" else c.LOOK_RGB[name]


def _glyph(layer: Layer, strokes: Sequence[np.ndarray], colour: str, origin: Pt, size: float) -> None:
    """Outline every stroke in the stroke colour, then draw them in `colour`."""
    for rgb, extra in ((c.LOOK_RGB["stroke"], c.SHOT_GLYPH_OUTLINE), (_rgb(colour), 0.0)):
        for pts in strokes:
            line = [(float(x), float(y)) for x, y in pts * size + origin]
            draw.stroke(layer, line, size * (c.SHOT_GLYPH_STROKE + extra), rgb)


def _mark(layer: Layer, kind: str, ts: float) -> None:
    if kind != "none" and kind not in _MARKS:
        raise ToonError(f"hero: unknown mark {kind!r}")
    s = look.pop((ts - c.SHOT_MARK_AT_S) / c.SHOT_ENTER_S)
    if kind == "none" or s <= 0:
        return
    colour, strokes = _MARKS[kind]
    size = c.SHOT_MARK_SIZE * s
    origin = (FOCUS[0] + c.SHOT_MARK_OFFSET[0], FOCUS[1] + c.SHOT_MARK_OFFSET[1])
    _glyph(layer, strokes, colour, origin, size)
    if kind == "question":
        x, y, r = _QUESTION_DOT
        for rgb, extra in ((c.LOOK_RGB["stroke"], c.SHOT_GLYPH_OUTLINE / 2), (c.LOOK_RGB["hot"], 0.0)):
            draw.disc(layer, (origin[0] + x * size, origin[1] + y * size), size * (r + extra), rgb)


def _drop(layer: Layer, sprite: Sprite, tint: str, centre: Pt, width: float, ts: float) -> None:
    """One subject popping in (scale and a short fall): `width` is its width once settled, with the
    camera push in it."""
    e = look.pop(ts / c.SHOT_ENTER_S)
    fall = (1 - e) * c.SHOT_ENTER_FALL_PX
    look.put(layer, sprite, tint, (centre[0], centre[1] - fall), width * e)


def hero(shot: HeroShot, t: float, ctx: Ctx) -> Picture:
    """The subject drops in centred on SHOT_FOCUS; its mark (question, check, cross; none draws
    nothing) pops in at SHOT_MARK_AT_S above and to the right of it: the question mark in
    LOOK_RGB["hot"], the check in a LOOK_TINTS["gold"] colour, the cross in LOOK_RGB["alert"], each
    outlined in LOOK_RGB["stroke"]. The mark never covers the subject's middle."""
    sprite, tint = _subject(ctx, shot.subject)
    ts = look.shot_time(t, ctx.length)
    layer = look.new_layer()
    _drop(layer, sprite, tint, FOCUS, look.fit(sprite, BOX_W, BOX_H) * look.push(t, ctx.length), ts)
    _mark(layer, shot.mark, ts)
    return Picture(layer)


def many(shot: ManyShot, t: float, ctx: Ctx) -> Picture:
    """Exactly `count` copies of the subject, all between SAFE_LEFT_PX and SAFE_RIGHT_PX,
    entering in a quick stagger, in the grid that lets them be biggest, centred on SHOT_FOCUS's x. The
    number, if any, is text (`many_texts`). With a number the copies stand under it. A count over
    SHOT_MANY_MAX raises ToonError."""
    sprite, tint = _subject(ctx, shot.subject)
    ts = look.shot_time(t, ctx.length)
    n = shot.count
    if n > c.SHOT_MANY_MAX:
        raise ToonError(f"many: {n} copies, at most {c.SHOT_MANY_MAX} can be drawn")
    top: float = c.SAFE_TOP_PX
    if shot.number.strip():
        top += c.SHOT_TEXT_SIZE + c.TOON_SUBJECT_GAP

    def cell(cols: int) -> tuple[float, float]:
        return 2 * _HALF_W / cols, (c.TOON_FIT_BOTTOM - top) / math.ceil(n / cols)

    cols = max(range(1, n + 1), key=lambda k: look.fit(sprite, *cell(k)))  # a tie goes to fewer columns
    cell_w, cell_h = cell(cols)
    width = look.fit(sprite, cell_w, cell_h) * c.SHOT_MANY_FIT * look.push(t, ctx.length)
    layer = look.new_layer()
    for i in range(n):
        row, col = divmod(i, cols)
        in_row = min(cols, n - row * cols)  # the last row is centred
        x = FOCUS[0] + (col - (in_row - 1) / 2) * cell_w
        y = top + (row + 0.5) * cell_h
        _drop(layer, sprite, tint, (x, y), width, ts - i * c.SHOT_ENTER_S / c.SHOT_MANY_MAX)
    return Picture(layer)


def many_texts(shot: ManyShot, start: float, end: float) -> list[str]:
    """One ASS Dialogue event from start to end showing `number` at SHOT_TEXT_SIZE in the upper third,
    ASS-escaped (no override braces or line breaks get through), or [] when `number` is empty."""
    text = " ".join(shot.number.split())
    if not text:
        return []
    white = "".join(f"{v:02X}" for v in c.LOOK_RGB["text"])
    pos = (FOCUS[0], c.SAFE_TOP_PX + c.SHOT_TEXT_SIZE / 2)
    return [ass_kit.text_event(text, start, end, 0, pos, c.SHOT_TEXT_SIZE, white)]


def _cross_out(layer: Layer, centre: Pt, size: float, s: float) -> None:
    _glyph(layer, _CROSS, "alert", centre, size * s)


def versus(shot: VersusShot, t: float, ctx: Ctx) -> Picture:
    """`left` in the left half and `right` in the right half, SHOT_PAIR_GAP apart; at SHOT_STRIKE_AT_S
    the struck side (none: neither) is crossed out in LOOK_RGB["alert"], the cross inside the subject's
    box so the subject still shows. Nothing is drawn across the other side."""
    ts = look.shot_time(t, ctx.length)
    half = _HALF_W - c.SHOT_PAIR_GAP / 2
    offset = (c.SHOT_PAIR_GAP + half) / 2
    sides = {"left": (shot.left, FOCUS[0] - offset), "right": (shot.right, FOCUS[0] + offset)}
    layer = look.new_layer()
    s = look.pop((ts - c.SHOT_STRIKE_AT_S) / c.SHOT_ENTER_S)
    for side, (cast_id, x) in sides.items():
        sprite, tint = _subject(ctx, cast_id)
        width = look.fit(sprite, half * c.SHOT_VERSUS_FIT, BOX_H) * look.push(t, ctx.length)
        _drop(layer, sprite, tint, (x, FOCUS[1]), width, ts)
        if side == shot.struck and s > 0:
            smaller = width * min(1.0, sprite.h / sprite.w)
            _cross_out(layer, (x, FOCUS[1]), smaller * c.SHOT_CROSS_SHARE, s)
    return Picture(layer)


def cause(shot: CauseShot, t: float, ctx: Ctx) -> Picture:
    """`cause` enters (top or left), an arrow grows toward the effect over SHOT_CAUSE_ARROW_S, then
    `effect` enters (bottom or right); before SHOT_CAUSE_ARROW_S[0] only the cause shows."""
    first, first_tint = _subject(ctx, shot.cause)
    second, second_tint = _subject(ctx, shot.effect)
    ts = look.shot_time(t, ctx.length)
    arrow_s = c.SHOT_CAUSE_ARROW_S
    # cause on top, effect below, the arrow in the room between them
    room = c.SHOT_CAUSE_ARROW_ROOM + 2 * c.SHOT_PAIR_GAP
    slot = (BOX_H - room) / 2
    top_y = FOCUS[1] - BOX_H / 2 + slot / 2
    bottom_y = FOCUS[1] + BOX_H / 2 - slot / 2
    push = look.push(t, ctx.length)
    layer = look.new_layer()
    _drop(layer, first, first_tint, (FOCUS[0], top_y), look.fit(first, BOX_W, slot) * push, ts)
    grown = min(1.0, max(0.0, (ts - arrow_s[0]) / (arrow_s[1] - arrow_s[0])))
    if grown > 0:
        y0, y1 = top_y + slot / 2 + c.SHOT_PAIR_GAP, bottom_y - slot / 2 - c.SHOT_PAIR_GAP
        head, length = c.SHOT_CAUSE_HEAD * grown, (y1 - y0) * grown
        shaft = np.array([[0.0, 0.0], [0.0, length / head]])  # in head units, so its stroke stays the head's
        _glyph(layer, [shaft], "hot", (FOCUS[0], y0), head)
        _glyph(layer, [_ARROW_HEAD], "hot", (FOCUS[0], y0 + length), head)
    width = look.fit(second, BOX_W, slot) * push
    _drop(layer, second, second_tint, (FOCUS[0], bottom_y), width, ts - arrow_s[1])
    return Picture(layer)


def detail(shot: DetailShot, t: float, ctx: Ctx) -> Picture:
    """The subject at SHOT_DETAIL_ZOOM times its hero size, framed on its `focus` part (centre, top,
    bottom, left or right of the sprite), so it overflows the frame at the sides and the top. It is cut
    along an inked edge at TOON_FIT_BOTTOM, clear of the captions."""
    sprite, tint = _subject(ctx, shot.subject)
    if shot.focus not in _FOCUS_AT:
        raise ToonError(f"detail: unknown focus {shot.focus!r}")
    ts = look.shot_time(t, ctx.length)
    e = look.pop(ts / c.SHOT_ENTER_S)
    width = look.fit(sprite, BOX_W, BOX_H) * look.push(t) * (1 + (c.SHOT_DETAIL_ZOOM - 1) * e)
    height = width * sprite.h / sprite.w
    ax, ay = _FOCUS_AT[shot.focus]
    centre = (FOCUS[0] + (0.5 - ax) * width * e, FOCUS[1] + (0.5 - ay) * height * e)
    layer = look.new_layer()
    look.put(layer, sprite, tint, centre, width, smooth=True)
    bottom = int(c.TOON_FIT_BOTTOM)
    layer[bottom:] = 0
    edge = layer[bottom - c.SHOT_LINE_PX : bottom]
    edge[..., :3] = np.array(c.LOOK_RGB["line"], np.float32) * edge[..., 3:] / 255  # premultiplied
    return Picture(layer)

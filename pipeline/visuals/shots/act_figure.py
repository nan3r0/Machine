"""The act shot's stickman (Phase 3h, task p3h-act; port of spike/act/figure.py): one head, limbs and
proportions for every outfit, only the outfit data changes. Colours are look names (act_stage.col), the
outline width is ACT_OUTLINE_PX; the sizes below are drawing data. Screen space, y down.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from pipeline import constants as c
from pipeline.visuals.shots import draw
from pipeline.visuals.shots.act_stage import col, poly, rect
from pipeline.visuals.shots.types import Layer

Pt = tuple[float, float]
Place = Callable[[float, float], Pt]
OL = c.ACT_OUTLINE_PX
LEG, ARM1, ARM2, SHOE_H = 125, 105, 100, 16
SHOULDER_Y, NECK_Y, HEAD_R = -160, -177, 62
TORSO_TOP, TORSO_WAIST = -172, -62


def rot(p: Pt, a: float) -> Pt:
    return (p[0] * math.cos(a) - p[1] * math.sin(a), p[0] * math.sin(a) + p[1] * math.cos(a))


def _band(y0: float, y1: float) -> list[Pt]:
    return [(-100, y0), (100, y0), (100, y1), (-100, y1)]


def _stripes() -> list[list[Pt]]:
    return [_band(y, y + 30) for y in range(TORSO_TOP + 30, 40, 60)]


def _belt() -> list[list[Pt]]:
    return [_band(52, 76)]


def _trim_doctor(layer: Layer, g: Place) -> None:
    for sx in (-1, 1):
        draw.stroke(layer, [g(sx * 20, -170), g(sx * 26, -122), g(sx * 8, -78)], 6, col("line"))
    draw.stroke(layer, [g(8, -78), g(0, -62)], 6, col("line"))
    draw.disc(layer, g(0, -52), 10, col("rock_hi"))
    draw.stroke(layer, [g(-26, -108), g(-26, -84)], 8, col("scan"))
    draw.stroke(layer, [g(-38, -96), g(-14, -96)], 8, col("scan"))


def _trim_sailor(layer: Layer, g: Place) -> None:
    poly(layer, [g(-24, -170), g(24, -170), g(0, -116)], col("hot"), 4)


def _trim_detective(layer: Layer, g: Place) -> None:
    for sx in (-1, 1):
        poly(layer, [g(sx * 18, -172), g(sx * 46, -160), g(sx * 12, -100)], col("gold_lo"), 4)


def _hat_sailor(layer: Layer, h: Place) -> None:
    poly(layer, [h(-58, -108), h(-54, -138), h(0, -152), h(54, -138), h(58, -108)], col("text"), OL)
    poly(layer, [h(-62, -108), h(62, -108), h(60, -122), h(-60, -122)], col("cloth"), OL)


def _hat_fedora(layer: Layer, h: Place) -> None:
    brim = [h(-86, -114), h(-50, -128), h(50, -128), h(86, -114), h(50, -108), h(-50, -108)]
    poly(layer, brim, col("gold_lo"), OL)
    crown = [h(-46, -126), h(-42, -162), h(-18, -172), h(18, -172), h(42, -162), h(46, -126)]
    poly(layer, crown, col("gold_lo"), OL)
    poly(layer, [h(-46, -126), h(46, -126), h(45, -140), h(-45, -140)], col("line"))


def _magnifier(layer: Layer, hand: Pt, ang: float) -> None:
    d = (math.cos(ang), math.sin(ang))
    draw.stroke(layer, [hand, (hand[0] + 44 * d[0], hand[1] + 44 * d[1])], 14, col("line"))
    ctr = (hand[0] + 74 * d[0], hand[1] + 74 * d[1])
    draw.disc(layer, ctr, 34, col("line"))
    draw.disc(layer, ctr, 28, col("gold_hi"))
    draw.disc(layer, ctr, 20, col("scan"))


@dataclass(frozen=True)
class Outfit:
    """Colour names, torso length (`hem`) and flare, the accent bands painted on the torso (in its own
    frame), and optional trim, hat and held prop drawn by their own functions."""

    coat: str
    sleeve: str
    accent: str
    pants: str
    hem: float
    flare: float
    bands: Callable[[], list[list[Pt]]] | None = None
    trim: Callable[[Layer, Place], None] | None = None
    hat: Callable[[Layer, Place], None] | None = None
    held: Callable[[Layer, Pt, float], None] | None = None


OUTFITS = {
    "doctor": Outfit("text", "text", "scan", "cloth", 128, 14, trim=_trim_doctor),
    "sailor": Outfit("text", "cloth", "cloth", "text", 36, 6, _stripes, _trim_sailor, _hat_sailor),
    "detective": Outfit("rock_hi", "rock_hi", "gold_lo", "rock_lo", 138, 24, _belt, _trim_detective,
                        _hat_fedora, _magnifier),
}


@dataclass(frozen=True)
class Face:
    eyes: str  # dot | wide | line
    brow: str  # flat | up | angry | skew
    look: float  # pupil shift, -1 back to 1 forward
    smile: float  # resting mouth curve, -1 to 1


FACES = {
    "calm": Face("dot", "flat", 0.4, 0.2),
    "smirk": Face("dot", "skew", 1.0, 0.8),
    "shock": Face("wide", "up", 0.0, 0.0),
    "grit": Face("dot", "angry", 1.0, -0.2),
    "strain": Face("line", "angry", 0.0, -0.4),
}
BROWS = {"flat": (0, 0), "up": (-14, -14), "angry": (-10, 6), "skew": (-4, -12)}


def draw_mouth(layer: Layer, head: Place, face: Face, mouth: tuple[int, float] | None) -> None:
    line = col("line")
    mx, my = 14, -34
    if mouth is None:
        if face.eyes == "wide":
            draw.disc(layer, head(mx, my), 10, line)
        else:
            curve = 7 * face.smile
            smile = [head(mx - 14, my), head(mx, my + curve), head(mx + 16, my - curve * 0.4)]
            draw.stroke(layer, smile, 6, line)
        return
    shape, amount = mouth
    if shape == 1:
        w, h = 20, 3 + 9 * amount
        poly(layer, [head(mx - w, my - h / 2), head(mx + w, my - h / 2), head(mx + w - 4, my + h),
                     head(mx - w + 4, my + h)], line, 2)
    else:
        draw.disc(layer, head(mx, my), (5 + 9 * amount) if shape == 0 else (4 + 4 * amount), line)


def draw_face(layer: Layer, head: Place, face: Face, blink: bool, mouth: tuple[int, float] | None) -> None:
    line, skin = col("line"), col("text")
    draw.disc(layer, head(0, -HEAD_R), HEAD_R + 8, line)
    draw.disc(layer, head(0, -HEAD_R), HEAD_R, skin)
    ey, ex = -66, (-6, 34)
    for x in ex:
        if blink or face.eyes == "line":
            draw.stroke(layer, [head(x - 9, ey), head(x + 9, ey)], 7, line)
        elif face.eyes == "wide":
            draw.disc(layer, head(x, ey), 18, line)
            draw.disc(layer, head(x, ey), 14, skin)
            draw.disc(layer, head(x + 3, ey), 6, line)
        else:
            draw.disc(layer, head(x + 3 * face.look, ey), 7.5, line)
    for x, dy in zip(ex, BROWS[face.brow], strict=True):
        draw.stroke(layer, [head(x - 11, ey - 24 + dy), head(x + 11, ey - 26 - dy * 0.4)], 6, line)
    draw_mouth(layer, head, face, mouth)


def draw_shoe(layer: Layer, ankle: Pt) -> None:
    pts = [(-11, -4), (9, -6), (22, 2), (34, 10), (34, 18), (-13, 18)]
    poly(layer, [(ankle[0] + x, ankle[1] + y) for x, y in pts], col("gold_lo"), OL - 1)


def limb(layer: Layer, pts: list[Pt], widths: list[float], rgb: tuple[int, int, int]) -> None:
    """Outlines first, fills second, so joints show no seam."""
    for grow, colour in ((OL, col("line")), (0, rgb)):
        for a, b, w in zip(pts, pts[1:], widths, strict=False):
            draw.stroke(layer, [a, b], w + 2 * grow, colour)


def _half_width(o: Outfit, y: float) -> float:
    k = min(1.0, max(0.0, (y - TORSO_TOP) / (o.hem - TORSO_TOP)))
    return 46 + (54 + o.flare - 46) * k


def draw_torso(layer: Layer, o: Outfit, g: Place) -> None:
    """The coat with its accent bands clipped to it, then the trim."""
    ys = (TORSO_TOP, TORSO_WAIST, o.hem)
    ring = np.array([g(-_half_width(o, y), y) for y in ys] + [g(_half_width(o, y), y) for y in reversed(ys)])
    draw.outline(layer, [ring], 2 * (OL + 1), col("line"))
    x0, y0 = (int(v) - 2 for v in ring.min(axis=0))
    x1, y1 = (int(v) + 3 for v in ring.max(axis=0))
    local = np.zeros((y1 - y0, x1 - x0, 4), np.float32)
    draw.polygon(local, [ring - (x0, y0)], col(o.coat))
    for band in o.bands() if o.bands else []:
        paint = np.zeros_like(local)
        draw.polygon(paint, [np.array([g(*p) for p in band]) - (x0, y0)], col(o.accent))
        local[...] = local * (1 - paint[..., 3:] / 255) + paint * (local[..., 3:] / 255)  # atop the coat
    dst = layer[y0:y1, x0:x1]
    dst[...] = dst * (1 - local[..., 3:] / 255) + local
    if o.trim:
        o.trim(layer, g)


def draw_bench(layer: Layer, centre_x: float, ground: float, rise: float) -> None:
    """The bench a sitting figure rests on, risen `rise` (0 to 1) of its height."""
    top = ground - 116 * rise
    rect(layer, centre_x - 200, top, centre_x + 120, top + 26, col("gold_lo"))
    for lx in (centre_x - 180, centre_x + 80):
        rect(layer, lx, top + 26, lx + 24, ground, col("rock_lo"), 5)

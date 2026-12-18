"""The stickman: one head, limbs and proportions for every outfit; only the outfit data changes."""

import math
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from spike.act.look import rgb
from spike.act.raster import Canvas

GROUND = 1400
CX = 540
LEG, ARM1, ARM2, SHOE_H = 125, 105, 100, 16
SHOULDER_Y, NECK_Y, HEAD_R = -160, -177, 62
OL = 6  # outline half-width, px


def rot(p: tuple[float, float], a: float) -> tuple[float, float]:
    return (p[0] * math.cos(a) - p[1] * math.sin(a), p[0] * math.sin(a) + p[1] * math.cos(a))


@dataclass(frozen=True)
class Outfit:
    """Palette names, never colours, so the look stays in one block. `paint(lx, ly, a, b)` colours the
    torso in its own frame (x across, y down from the hip) and is clipped to the torso mask."""

    coat: str
    sleeve: str
    accent: str
    pants: str
    hem: float
    flare: float
    paint: Callable[[np.ndarray, np.ndarray, np.ndarray, np.ndarray], np.ndarray]
    trim: Callable[[Canvas, Callable[[float, float], tuple[float, float]]], None] | None = None
    hat: Callable[[Canvas, Callable[[float, float], tuple[float, float]]], None] | None = None
    held: Callable[[Canvas, tuple[float, float], float], None] | None = None


def paint_plain(lx: np.ndarray, ly: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.broadcast_to(a, lx.shape + (3,))


def paint_stripes(lx: np.ndarray, ly: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    band = (np.floor((ly + 172) / 30).astype(int) % 2 == 1)[..., None]
    return np.where(band, b, a)


def paint_belt(lx: np.ndarray, ly: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.where(((ly > 52) & (ly < 76))[..., None], b, a)


def trim_doctor(c: Canvas, g: Callable[[float, float], tuple[float, float]]) -> None:
    for sx in (-1, 1):
        c.capsule(g(sx * 20, -170), g(sx * 26, -122), 3, rgb("line"))
        c.capsule(g(sx * 26, -122), g(sx * 8, -78), 3, rgb("line"))
    c.capsule(g(8, -78), g(0, -62), 3, rgb("line"))
    c.disc(g(0, -52), 10, rgb("rock_hi"))
    c.capsule(g(-26, -108), g(-26, -84), 4, rgb("scan"))
    c.capsule(g(-38, -96), g(-14, -96), 4, rgb("scan"))


def trim_sailor(c: Canvas, g: Callable[[float, float], tuple[float, float]]) -> None:
    c.polygon([g(-24, -170), g(24, -170), g(0, -116)], rgb("hot"), 4, rgb("line"))


def trim_detective(c: Canvas, g: Callable[[float, float], tuple[float, float]]) -> None:
    for sx in (-1, 1):
        c.polygon([g(sx * 18, -172), g(sx * 46, -160), g(sx * 12, -100)], rgb("gold_lo"), 4, rgb("line"))


def hat_sailor(c: Canvas, h: Callable[[float, float], tuple[float, float]]) -> None:
    c.polygon(
        [h(-58, -108), h(-54, -138), h(0, -152), h(54, -138), h(58, -108)], rgb("text"), OL, rgb("line")
    )
    c.polygon([h(-62, -108), h(62, -108), h(60, -122), h(-60, -122)], rgb("cloth"), OL, rgb("line"))


def hat_fedora(c: Canvas, h: Callable[[float, float], tuple[float, float]]) -> None:
    c.polygon(
        [h(-86, -114), h(-50, -128), h(50, -128), h(86, -114), h(50, -108), h(-50, -108)],
        rgb("gold_lo"),
        OL,
        rgb("line"),
    )
    c.polygon(
        [h(-46, -126), h(-42, -162), h(-18, -172), h(18, -172), h(42, -162), h(46, -126)],
        rgb("gold_lo"),
        OL,
        rgb("line"),
    )
    c.polygon([h(-46, -126), h(46, -126), h(45, -140), h(-45, -140)], rgb("line"), 0)


def magnifier(c: Canvas, hand: tuple[float, float], ang: float) -> None:
    d = (math.cos(ang), math.sin(ang))
    c.capsule(hand, (hand[0] + 44 * d[0], hand[1] + 44 * d[1]), 7, rgb("line"))
    ctr = (hand[0] + 74 * d[0], hand[1] + 74 * d[1])
    c.disc(ctr, 34, rgb("line"))
    c.disc(ctr, 28, rgb("gold_hi"))
    c.disc(ctr, 20, rgb("scan"), 0.55)


OUTFITS: dict[str, Outfit] = {
    "doctor": Outfit("text", "text", "scan", "cloth", 128, 14, paint_plain, trim=trim_doctor),
    "sailor": Outfit(
        "text", "cloth", "cloth", "text", 36, 6, paint_stripes, trim=trim_sailor, hat=hat_sailor
    ),
    "detective": Outfit(
        "rock_hi",
        "rock_hi",
        "gold_lo",
        "rock_lo",
        138,
        24,
        paint_belt,
        trim=trim_detective,
        hat=hat_fedora,
        held=magnifier,
    ),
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


def draw_face(
    c: Canvas,
    head: Callable[[float, float], tuple[float, float]],
    face: Face,
    blink: bool,
    mouth: tuple[int, float] | None,
) -> None:
    line = rgb("line")
    c.disc(head(0, -HEAD_R), HEAD_R + 8, line)
    c.disc(head(0, -HEAD_R), HEAD_R, rgb("text"))
    ey, ex = -66, (-6, 34)
    for x in ex:
        if blink or face.eyes == "line":
            c.capsule(head(x - 9, ey), head(x + 9, ey), 3.5, line)
        elif face.eyes == "wide":
            c.disc(head(x, ey), 18, line)
            c.disc(head(x, ey), 14, rgb("text"))
            c.disc(head(x + 3, ey), 6, line)
        else:
            c.disc(head(x + 3 * face.look, ey), 7.5, line)
    brow = {"flat": (0, 0), "up": (-14, -14), "angry": (-10, 6), "skew": (-4, -12)}[face.brow]
    for x, dy in zip(ex, brow, strict=False):
        c.capsule(head(x - 11, ey - 24 + dy), head(x + 11, ey - 26 - dy * 0.4), 3, line)
    mx, my = 14, -34
    if mouth is None:
        if face.eyes == "wide":
            c.disc(head(mx, my), 10, line)
        else:
            curve = 7 * face.smile
            c.capsule(head(mx - 14, my), head(mx, my + curve), 3, line)
            c.capsule(head(mx, my + curve), head(mx + 16, my - curve * 0.4), 3, line)
        return
    shape, amount = mouth
    if shape == 0:
        c.disc(head(mx, my), 5 + 9 * amount, line)
    elif shape == 1:
        w, h = 20, 3 + 9 * amount
        c.polygon(
            [
                head(mx - w, my - h / 2),
                head(mx + w, my - h / 2),
                head(mx + w - 4, my + h),
                head(mx - w + 4, my + h),
            ],
            line,
            2,
            line,
        )
    else:
        c.disc(head(mx, my), 4 + 4 * amount, line)


def draw_shoe(c: Canvas, ankle: tuple[float, float]) -> None:
    pts = [(-11, -4), (9, -6), (22, 2), (34, 10), (34, 18), (-13, 18)]
    c.polygon([(ankle[0] + x, ankle[1] + y) for x, y in pts], rgb("gold_lo"), OL - 1, rgb("line"))


def limb(
    c: Canvas, pts: list[tuple[float, float]], widths: list[float], color: tuple[float, float, float]
) -> None:
    """Outlines first, fills second, so joints show no seam."""
    for grow, col in ((OL, rgb("line")), (0, color)):
        for a, b, w in zip(pts, pts[1:], widths, strict=False):
            c.capsule(a, b, w / 2 + grow, col)


def draw_torso(
    c: Canvas,
    o: Outfit,
    hip: tuple[float, float],
    lean: float,
    g: Callable[[float, float], tuple[float, float]],
) -> None:
    def half(y: float) -> float:
        k = min(1.0, max(0.0, (y + 172) / (o.hem + 172)))
        return 46 + (54 + o.flare - 46) * k

    ys = (-172, -62, o.hem)
    left = [g(-half(y), y) for y in ys]
    outline = left + [g(half(y), y) for y in reversed(ys)]
    c.polygon(outline, rgb(o.coat), OL + 1, rgb("line"))
    got = c.polygon_cov(outline)
    if got is None:
        return
    cov, x0, y0 = got
    py, px = np.mgrid[y0 : y0 + cov.shape[0], x0 : x0 + cov.shape[1]]
    dx, dy = px + 0.5 - hip[0], py + 0.5 - hip[1]
    lx, ly = dx * math.cos(lean) + dy * math.sin(lean), -dx * math.sin(lean) + dy * math.cos(lean)
    colours = o.paint(lx, ly, np.asarray(rgb(o.coat), np.float32), np.asarray(rgb(o.accent), np.float32))
    c.paint(cov, x0, y0, colours)
    if o.trim:
        o.trim(c, g)

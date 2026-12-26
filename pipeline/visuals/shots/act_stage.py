"""The act shot's flat cartoon stages and the colour and box helpers they share with the figure (Phase 3h,
task p3h-act; port of spike/act/stages.py). The lab is opaque over the whole frame, the street
leaves its sky clear for the plan's setting; the layers scroll at different rates for depth. Building
sizes are drawing data, the tunables live in ACT_* constants.
"""

from collections.abc import Callable, Sequence
from functools import lru_cache

import numpy as np

from pipeline import constants as c
from pipeline.visuals.shots import draw
from pipeline.visuals.shots.look import new_layer
from pipeline.visuals.shots.types import Layer

Rgb = tuple[int, int, int]
Draw = Callable[[Layer, float, int], None]
GROUND = c.ACT_GROUND


def col(name: str, k: float = 1.0) -> Rgb:
    """A look colour by name, scaled darker (k < 1) or lighter (k > 1). "gold_hi", "rock_lo" and the
    like are the two stops of a LOOK_TINTS ramp; every other name is a LOOK_RGB key."""
    if name in c.LOOK_RGB:
        base = c.LOOK_RGB[name]
    else:
        tint, tone = name.split("_")
        base = c.LOOK_TINTS[tint][tone == "lo"]
    r, g, b = (min(255, round(v * k)) for v in base)
    return r, g, b


def fill(layer: Layer, x0: float, y0: float, x1: float, y1: float, rgb: Rgb) -> None:
    """An opaque axis-aligned box on whole pixels (edges snap, which a scrolling stage hides)."""
    xa, xb = max(0, round(x0)), min(layer.shape[1], round(x1))
    ya, yb = max(0, round(y0)), min(layer.shape[0], round(y1))
    if xa < xb and ya < yb:
        layer[ya:yb, xa:xb] = (*rgb, 255)


def rect(layer: Layer, x0: float, y0: float, x1: float, y1: float, rgb: Rgb, ol: float = 6) -> None:
    """A box with an outline `ol` px wide outside its edge."""
    if ol:
        fill(layer, x0 - ol, y0 - ol, x1 + ol, y1 + ol, col("line"))
    fill(layer, x0, y0, x1, y1, rgb)


def poly(layer: Layer, pts: Sequence[tuple[float, float]], rgb: Rgb, ol: float = 0) -> None:
    """A filled polygon with an outline `ol` px wide outside its edge."""
    ring = np.array(pts, np.float64)
    if ol:
        draw.outline(layer, [ring], 2 * ol, col("line"))
    draw.polygon(layer, [ring], rgb)


def _tiled(layer: Layer, period: int, par: float, scroll: float, one: Draw, pad: int = 1) -> None:
    """Draw `one(layer, x, i)` at every repeat of a layer that scrolls at `par` times the ground speed."""
    shift = (scroll * par) % period
    first = int(scroll * par // period)
    for k in range(-pad, c.WIDTH // period + 2 + pad):
        one(layer, k * period - shift, first + k)


SKYLINE = ((0, 120, 460), (150, 90, 620), (260, 130, 380), (420, 80, 700), (520, 140, 520), (690, 100, 430))
SHOPS = ("cloth", "rock_lo", "gold_lo")


def _skyline(layer: Layer, x: float, i: int) -> None:
    for dx, w, h in SKYLINE:
        rect(layer, x + dx, GROUND - 60 - h, x + dx + w, GROUND, col("xray", 1.5), 0)
        for wy in range(GROUND - 20 - h, GROUND - 100, 90):
            draw.disc(layer, (x + dx + w / 2, wy), 6, col("hot", 0.7))


def _shop(layer: Layer, x: float, i: int) -> None:
    h = 520 + 80 * (i % 3)
    rect(layer, x, GROUND - h, x + 700, GROUND, col(SHOPS[i % 3], 0.9))
    rect(layer, x - 14, GROUND - h - 40, x + 714, GROUND - h, col("rock_hi"))
    for k in range(7):
        xk = x + 20 + k * 94
        top, bottom = GROUND - 370, GROUND - 300
        awning = [(xk, top), (xk + 94, top), (xk + 100, bottom), (xk - 6, bottom)]
        poly(layer, awning, col("hot" if k % 2 else "text"), 5)
    rect(layer, x + 50, GROUND - 270, x + 330, GROUND - 90, col("scan", 0.7))
    rect(layer, x + 400, GROUND - 270, x + 520, GROUND, col("rock_hi", 0.8))
    rect(layer, x + 80, GROUND - h + 16, x + 620, GROUND - h + 100, col("text", 0.92))


def _lamp(layer: Layer, x: float, i: int) -> None:
    draw.stroke(layer, [(x, GROUND - 10), (x, GROUND - 640)], 16, col("line"))
    lamp = [(x - 36, GROUND - 640), (x + 36, GROUND - 640), (x + 46, GROUND - 720), (x - 46, GROUND - 720)]
    poly(layer, lamp, col("gold_hi"), 5)


def _dash(layer: Layer, x: float, i: int) -> None:
    rect(layer, x, c.SAFE_BOTTOM_PX + 40, x + 130, c.SAFE_BOTTOM_PX + 64, col("gold_hi"), 0)


def _street(layer: Layer, scroll: float) -> None:
    _tiled(layer, 780, 0.25, scroll, _skyline)
    _tiled(layer, 760, 0.6, scroll, _shop)
    rect(layer, -20, GROUND, c.WIDTH + 20, GROUND + 70, col("rock_hi"))
    rect(layer, -20, GROUND + 70, c.WIDTH + 20, c.HEIGHT + 20, col("rock_lo", 0.7), 0)
    _tiled(layer, 260, 1.0, scroll, _dash)
    _tiled(layer, 900, 1.0, scroll, _lamp)


def _wall(layer: Layer, x: float, i: int) -> None:
    draw.stroke(layer, [(x, GROUND - 1400), (x, GROUND)], 8, col("cloth", 0.3))


def _window(layer: Layer, x: float, i: int) -> None:
    rect(layer, x, GROUND - 980, x + 420, GROUND - 480, col("cloth", 1.3))
    rect(layer, x + 20, GROUND - 960, x + 400, GROUND - 500, col("scan", 0.85), 4)
    draw.stroke(layer, [(x + 210, GROUND - 960), (x + 210, GROUND - 500)], 10, col("line"))
    draw.disc(layer, (x + 320, GROUND - 860), 36, col("hot"))


def _shelf(layer: Layer, x: float, i: int) -> None:
    rect(layer, x, GROUND - 520, x + 560, GROUND - 496, col("gold_lo", 0.9))
    for k, name in enumerate(("gold_hi", "scan", "hot", "text")):
        jx = x + 30 + k * 128
        rect(layer, jx, GROUND - 610, jx + 76, GROUND - 520, col("text", 0.85))
        rect(layer, jx + 4, GROUND - 580, jx + 72, GROUND - 524, col(name), 0)


def _table(layer: Layer, x: float, i: int) -> None:
    rect(layer, x, GROUND - 190, x + 460, GROUND - 160, col("rock_hi"))
    for lx in (x + 20, x + 410):
        rect(layer, lx, GROUND - 160, lx + 30, GROUND, col("rock_lo"), 5)
    g = GROUND
    flask = [(x + 90, g - 190), (x + 170, g - 190), (x + 150, g - 330), (x + 110, g - 330)]
    poly(layer, flask, col("text", 0.85), 5)
    liquid = [(x + 96, g - 194), (x + 164, g - 194), (x + 154, g - 270), (x + 106, g - 270)]
    poly(layer, liquid, col("scan"))
    draw.disc(layer, (x + 320, GROUND - 235), 46, col("scan", 0.9))
    draw.disc(layer, (x + 320, GROUND - 235), 36, col("hot"))


def _seam(layer: Layer, x: float, i: int) -> None:
    draw.stroke(layer, [(x, c.SAFE_BOTTOM_PX + 40), (x - 90, c.HEIGHT + 20)], 6, col("rock_lo", 0.5))


def _lab(layer: Layer, scroll: float) -> None:
    rect(layer, -20, -20, c.WIDTH + 20, GROUND, col("cloth", 0.55), 0)
    _tiled(layer, 300, 0.3, scroll, _wall)
    _tiled(layer, 1100, 0.4, scroll, _window)
    _tiled(layer, 700, 0.6, scroll, _shelf)
    rect(layer, -20, GROUND, c.WIDTH + 20, c.HEIGHT + 20, col("rock_lo", 0.8), 0)
    rect(layer, -20, GROUND + 5, c.WIDTH + 20, GROUND + 31, col("rock_hi", 0.8), 5)
    fill(layer, 0, c.SAFE_BOTTOM_PX + 37, c.WIDTH, c.SAFE_BOTTOM_PX + 43, col("rock_lo", 0.5))
    _tiled(layer, 260, 1.0, scroll, _seam)
    _tiled(layer, 1200, 1.0, scroll, _table)


_STAGES: dict[str, Callable[[Layer, float], None]] = {"street": _street, "lab": _lab}


@lru_cache(maxsize=2)
def stage(name: str, scroll: float) -> Layer:
    """The stage picture after `scroll` px of ground. Cached, and read only: a still pose asks for
    the same stage every frame of its beat."""
    layer = new_layer()
    _STAGES[name](layer, scroll)
    layer.flags.writeable = False
    return layer

"""The seabed set (port of the seabed, water, weed, amphorae, coral and fish of spike/toon/b9/sample.py,
without its two ropes): sand under pale water with a rolling surface, a wreck's bow, jars, coral, swaying
weed, a chest and shells in the margins, a big rock for the name, bubbles and fish going back and forth in
the band above."""

import math
from collections.abc import Sequence

import numpy as np

from pipeline.visuals.board.scenery import kit
from pipeline.visuals.board.scenery.kit import (
    EDGE,
    INK,
    Plan,
    Sketch,
    Spot,
    loop,
    pal,
    rect,
    ring,
    rot,
    swing,
    wave,
)
from pipeline.visuals.board.types import Points, Rgb

FISH_LANES = (0.3, 0.55, 0.8)  # y of a fish's lane in the band above the free boxes, of the band's height
AMPHORA = [(-12, -74), (12, -74), (14, -52), (34, -28), (36, 4), (22, 40), (6, 66), (-6, 66), (-22, 40),
           (-36, 4), (-34, -28), (-14, -52)]


def fish(sk: Sketch, depth: int, cx: float, cy: float, way: float, size: float, rgb: Rgb,
         flick: float) -> None:
    """A fish with tail, fins, gill, eye and stripes, facing `way` (1 right, -1 left, between it turns)."""

    def at(pts: Sequence[tuple[float, float]]) -> Points:
        a = np.asarray(pts, np.float64)
        return np.asarray(np.c_[cx + way * a[:, 0] * size, cy + a[:, 1] * size], np.float64)

    body = at([(62, 0), (44, -24), (8, -34), (-30, -22), (-48, -5), (-48, 5), (-30, 22), (8, 34), (44, 24)])
    tail = at([(-46, 0), (-82, -30 + flick), (-70, flick * 0.6), (-82, 30 + flick)])
    back = at([(-8, -32), (-16, -54), (22, -31)])
    belly = at([(0, 33), (-12, 50), (18, 32)])
    for part in (tail, back, belly, body):
        sk.blob(depth, part, rgb, 4, 0)
    for px in (-24, -6):
        sk.line(depth, at([(px, -24), (px - 8, 0), (px, 24)]), pal("white"), 6, 0)
    sk.line(depth, at([(28, -24), (20, 0), (28, 24)]), INK, 4, 0)
    sk.line(depth, at([(8, 6), (-6, 18), (12, 14)]), INK, 4, 0)
    sk.blob(depth, ring(cx + way * 42 * size, cy - 7 * size, 10 * size, n=10), pal("white"), 3, 0)
    sk.blob(depth, ring(cx + way * 45 * size, cy - 7 * size, 5 * size, n=8), INK, 2, 0)
    sk.line(depth, at([(62, 2), (50, 8)]), INK, 4, 0)


def fishes(sk: Sketch, p: Plan, depth: int, count: int, band: tuple[float, float] | None = None) -> None:
    """`count` fish, each in a lane of a band across the whole width (the one above the free boxes unless
    given) that it never leaves."""
    top, bottom = band or p.band
    size = 0.9 * min(1.0, (bottom - top) / 500)
    for j in range(count):
        reach = 90 * size
        period = 14 + 3 * (j % 3)
        x, way = swing(sk.t, p.box[0] + EDGE + reach, p.box[2] - EDGE - reach, period, 1.7 * j + sk.seed)
        y = top + FISH_LANES[j % 3] * (bottom - top) + 14 * size * math.sin(3 * sk.t + j)
        rgb = pal("fish_orange" if j % 2 == 0 else "fish_blue")
        fish(sk, depth, x, y, way, size * (1 - 0.2 * (j % 2)), rgb, 14 * size * math.sin(11 * sk.t + j))


def bubbles(sp: Spot, depth: int, count: int = 4) -> None:
    """Rings that rise from the sand and sway, and start again at the bottom."""
    for j in range(count):
        y = loop(sp.sk.t, -40, -520, 4.0, j / count)
        x = (j - (count - 1) / 2) * 50 + 14 * math.sin(2.2 * sp.sk.t + j)
        r = 8 + 4 * (j % 3)
        sp.line(depth, np.vstack([ring(x, y, r, n=10), ring(x, y, r, n=10)[:1]]), pal("sea"), 5, 0)


def _amphora(sp: Spot, x: float, y: float, tilt: float) -> None:
    def at(pts: Sequence[tuple[float, float]]) -> Points:
        return rot(pts, tilt) + (x, y)

    for side in (-1, 1):
        sp.line(2, at([(side * 14, -62), (side * 40, -50), (side * 34, -26)]), INK, 8, 0.5)
    sp.blob(2, at(AMPHORA), pal("clay"), 6, 0.8)
    sp.line(2, at([(-20, -74), (20, -74)]), INK, 9, 0)
    for py in (-24, -10):
        sp.line(2, at([(-33, py), (0, py + 6), (33, py)]), INK, 4, 0.5)


def _coral(sp: Spot, x: float, branches: int) -> None:
    for k in range(branches + 1):
        a = -math.pi / 2 + (k - branches / 2) * 0.5
        mid = (x + 46 * math.cos(a), 56 * math.sin(a))
        tip = (mid[0] + 30 * math.cos(a - 0.5), mid[1] + 40 * math.sin(a - 0.5))
        twig = (mid[0] + 26 * math.cos(a + 0.6), mid[1] + 34 * math.sin(a + 0.6))
        sp.thick(2, [(x, 0), mid, tip], pal("coral"), 11, 3)
        sp.thick(2, [mid, twig], pal("coral"), 9, 3)


def _weed(sp: Spot, x: float, height: float, phase: float) -> None:
    t = sp.sk.t
    for dx, share in ((-22, 0.7), (0, 1.0), (24, 0.55)):
        up = np.linspace(0, 1, 8)
        sway = np.sin(2.4 * t + phase + up * 4 + dx) * 22 * up
        sp.thick(2, np.c_[x + dx + sway, -up * height * share], pal("weed"), 10, 3.5)


def _star(sp: Spot, x: float, y: float) -> None:
    a = np.linspace(-math.pi / 2, 3 * math.pi / 2, 10, endpoint=False)
    r = np.where(np.arange(10) % 2 == 0, 34, 13)
    sp.blob(2, np.c_[x + r * np.cos(a), y + 0.8 * r * np.sin(a)], pal("starfish"), 5, 0.5)


def _shell(sp: Spot, x: float, y: float) -> None:
    turn = np.linspace(math.pi, 2 * math.pi, 12)
    sp.blob(2, np.c_[x + 42 * np.cos(turn), y + 34 * np.sin(turn)], pal("sail"), 5, 0.8)
    for a in np.linspace(math.pi, 2 * math.pi, 6):
        sp.line(2, [(x, y), (x + 42 * math.cos(a), y + 34 * math.sin(a))], INK, 4, 0.5)


def _stones(sp: Spot, spots: Sequence[tuple[float, float, float, float]]) -> None:
    for x, y, rx, ry in spots:
        sp.blob(2, ring(x, y, rx, ry, 11), pal("stone"), 6, 2.0)
        glint = [(x - rx * 0.4, y - ry * 0.2), (x, y - ry * 0.55), (x + rx * 0.3, y - ry * 0.4)]
        sp.line(2, glint, INK, 3, 1.0)


def wreck_bow(sp: Spot) -> None:
    """A hull's bow half buried in the sand: planks, nails, a porthole, broken ribs, a stump of mast and a
    torn sail."""
    hull = [(-130, 12), (-132, -150), (-98, -186), (-76, -160), (-44, -204), (-8, -172), (22, -212),
            (62, -168), (110, -180), (130, -118), (122, 12)]
    sp.thick(2, [(-60, -170), (-68, -262)], pal("plank"), 12, 4)
    sp.thick(2, [(-14, -190), (-6, -270)], pal("plank"), 12, 4)
    sp.thick(2, [(66, -170), (112, -318)], pal("plank"), 18, 4)
    sp.blob(2, hull, pal("wood"), 7, 1.5)
    for y in (-60, -105, -150):
        sp.line(2, [(-124, y + 8), (-60, y - 6), (20, y + 8), (114, y - 4)], pal("plank"), 4, 1.0)
    for x, y in ((-100, -40), (-20, -80), (50, -30), (90, -125), (-90, -135)):
        sp.line(2, [(x, y - 12), (x + 3, y + 12)], pal("plank"), 4, 0)
        sp.dot(2, x + 14, y, 4)
    sp.blob(2, ring(-70, -100, 24, n=14), pal("brass"), 6, 0.5)
    sp.blob(2, ring(-70, -100, 13, n=12), pal("hole"), 3, 0)
    sp.blob(2, [(112, -312), (36, -286), (46, -236), (62, -250), (66, -206), (92, -232), (112, -208)],
            pal("sail"), 6, 1.0)
    sp.line(2, [(70, -270), (80, -240)], pal("sand_dark"), 4, 0.5)


def jars(sp: Spot) -> None:
    _coral(sp, -75, 3)
    _amphora(sp, 25, -34, 1.2)
    _stones(sp, ((-60, -14, 34, 20), (95, -10, 26, 16)))


def garden(sp: Spot) -> None:
    _weed(sp, -80, 240, 0.0)
    _weed(sp, 60, 190, 2.0)
    _weed(sp, -5, 90, 4.0)
    _star(sp, 105, -12)
    _shell(sp, -30, 0)


def chest(sp: Spot) -> None:
    sp.blob(2, rect(-70, -72, 70, 0), pal("wood"), 7, 1.0)
    sp.blob(2, [(-70, -72), (-56, -110), (0, -126), (56, -110), (70, -72)], pal("plank"), 7, 1.0)
    for x in (-40, 40):
        sp.line(2, [(x, -118), (x, 0)], pal("brass"), 10, 0.5)
    sp.blob(2, rect(-12, -86, 12, -60), pal("brass"), 4, 0)
    _stones(sp, ((-100, -14, 28, 18), (110, -12, 22, 14)))
    _weed(sp, 30, 120, 1.0)


def seabed(sk: Sketch, p: Plan) -> None:
    x0, y0, x1, y1 = p.box
    sk.fill(0, rect(*p.box), pal("globe_sea"))
    sk.line(0, wave(x0 + EDGE, x1 - EDGE, y0 + 50, 9, 55, 2.2 * sk.t, 30), pal("sea"), 9, 0)
    for _, _, a, b in p.slots():
        far = Spot(sk, (a + b) / 2, p.ground + 8, (b - a) / kit.SLOT_PX)
        far.blob(0, [(-132, 0), (-124, -70), (-80, -140), (-10, -165), (70, -130), (126, -60), (132, 0)],
                 pal("rock"), 5, 3.0)
    kit.earth(sk, p, 1, pal("sand"), pal("sand_dark"))
    kit.decorate(sk, p, (wreck_bow, jars, garden, chest))
    a, b = p.margin(0, 1)
    rock = Spot(sk, (a + b) / 2, p.ground, (b - a) / kit.SLOT_PX)
    crown = [(-130, -314), (-96, -352), (-30, -372), (40, -366), (104, -346), (132, -314)]
    kit.slab(rock, 2, pal("rock"), crown)
    moss = [(-90, -350), (-30, -376), (40, -372), (80, -350), (20, -346), (-40, -352)]
    rock.blob(2, moss, pal("moss"), 4, 0.5)
    rock.line(2, [(-60, -314), (-44, -334), (-52, -348)], INK, 4, 0.5)
    rock.line(2, [(70, -330), (84, -318)], INK, 4, 0.5)
    for i, side, a, b in p.slots():
        bubbles(Spot(sk, (a + b) / 2 + 30 * side, p.ground, (b - a) / kit.SLOT_PX), 3, 3 + (i + sk.seed) % 2)
    for x, y, rx, ry in ((-60, 34, 18, 10), (50, 52, 12, 7)):
        rock.blob(3, ring(x, y, rx, ry, 10), pal("stone"), 5, 1.0)
    fishes(sk, p, 3, 2 + p.stations)

"""The ice set: snow fields under ice peaks with falling snow, an igloo, waddling penguins, ice crystals and a
frosted fir in the margins, an ice cliff for the name and drifting snow across the band."""

import math

import numpy as np

from pipeline.visuals.board.scenery import air, kit
from pipeline.visuals.board.scenery.kit import EDGE, INK, Plan, Sketch, Spot, loop, pal, rect, ring, rot


def igloo(sp: Spot) -> None:
    arc = np.linspace(math.pi, 2 * math.pi, 16)
    sp.blob(2, np.c_[110 * np.cos(arc), 6 + 110 * np.sin(arc)], pal("snow"), 7, 1.0)
    for r in (40, 80):
        arc = np.linspace(math.pi * 1.08, math.pi * 1.92, 9)
        sp.line(2, np.c_[r * np.cos(arc) * 1.3, 6 + r * np.sin(arc) * 1.3], pal("ice"), 4, 0.5)
    sp.line(2, [(-100, -40), (100, -40)], pal("ice"), 4, 0.5)
    sp.blob(2, [(-30, 6), (-30, -34), (-14, -56), (14, -56), (30, -34), (30, 6)], pal("slate"), 6, 0.5)


def penguin(sp: Spot, x: float, size: float, phase: float) -> None:
    """A penguin that rocks from foot to foot."""
    tilt = 0.14 * math.sin(4 * sp.sk.t + phase)

    def at(pts: np.ndarray) -> np.ndarray:
        return rot(pts * size, tilt) + (x, 0)

    sp.blob(2, at(ring(0, -66, 38, 62, 14)), pal("charcoal"), 6, 0)
    sp.blob(2, at(ring(4, -58, 24, 48, 12)), pal("white"), 4, 0)
    sp.blob(2, at(np.array([(-6, -112), (22, -104), (-6, -96)])), pal("fish_orange"), 4, 0)
    sp.blob(2, at(ring(-14, -118, 6, n=8)), pal("white"), 3, 0)
    for dx in (-18, 10):
        sp.blob(2, at(np.array([(dx, 0), (dx + 26, 0), (dx + 14, -10)])), pal("fish_orange"), 4, 0)


def crystals(sp: Spot) -> None:
    for shape, rgb in (([(-60, 0), (-44, -150), (-22, -250), (-2, -130), (6, 0)], "ice"),
                       ([(-10, 0), (18, -190), (46, -300), (66, -160), (84, 0)], "glass"),
                       ([(70, 0), (92, -110), (116, 0)], "ice")):
        sp.blob(2, shape, pal(rgb), 6, 0.8)
    sp.line(2, [(-22, -250), (-26, -120)], pal("snow"), 6, 0)
    sp.line(2, [(46, -300), (40, -140)], pal("snow"), 6, 0)


def fir(sp: Spot) -> None:
    sp.thick(2, [(0, 0), (0, -70)], pal("plank"), 24, 4)
    for k, (y, w) in enumerate(((-60, 100), (-140, 80), (-214, 58))):
        sp.blob(2, [(-w, y), (0, y - 100), (w, y)], pal("leaf"), 6, 1.0)
        sp.blob(2, [(-w * 0.55, y - 54), (0, y - 100), (w * 0.55, y - 54), (w * 0.3, y - 44 - 4 * k),
                    (-w * 0.2, y - 52)], pal("snow"), 4, 0.5)


def snowfall(sk: Sketch, p: Plan, depth: int, count: int) -> None:
    """Flakes that fall through the band above the free boxes and start again at its top."""
    top, bottom = p.band
    for j in range(count):
        x = p.box[0] + EDGE + 20 + (p.box[2] - p.box[0] - 2 * EDGE - 40) * ((j * 0.618 + sk.seed * 0.13) % 1)
        y = loop(sk.t, top + 10, bottom - 10, 7 + j % 3, j / count)
        sk.blob(depth, ring(x + 14 * math.sin(1.5 * sk.t + j), y, 7, n=8), pal("snow"), 2, 0)


def ice(sk: Sketch, p: Plan) -> None:
    sk.fill(0, rect(*p.box), pal("sky"))
    air.sun(sk, p, 0, 0.2)
    air.clouds(sk, p, 0, 2)
    air.ridge(sk, p, 0, pal("grey"), 400, 220, sk.seed, 290.0, True)
    air.ridge(sk, p, 1, pal("snow"), 130, 50, 1.0 + sk.seed, 150.0)
    kit.earth(sk, p, 1, pal("snow"), pal("ice"), 8.0)
    kit.decorate(sk, p, (igloo, crystals, fir))
    for i, side, a, b in p.slots():
        if (i + side) % 2 == 0:
            sp = Spot(sk, (a + b) / 2, p.ground, (b - a) / kit.SLOT_PX, side)
            penguin(sp, 0, 0.9, i)
            penguin(sp, 60 * side, 0.6, i + 2)
    a, b = p.margin(0, 1)
    cliff = Spot(sk, (a + b) / 2, p.ground, (b - a) / kit.SLOT_PX)
    crown = [(-130, -322), (-100, -372), (-70, -334), (-30, -402), (10, -342), (50, -382), (100, -334),
             (130, -322)]
    kit.slab(cliff, 2, pal("ice"), crown)
    cliff.blob(2, [(-100, -372), (-70, -334), (-34, -400), (-34, -366)], pal("snow"), 4, 0)
    cliff.blob(2, [(40, -380), (10, -342), (50, -382)], pal("snow"), 3, 0)
    cliff.line(2, [(-60, -318), (-44, -340)], INK, 4, 0.5)
    cliff.line(2, [(70, -330), (84, -318)], pal("glass"), 5, 0.5)
    snowfall(sk, p, 3, 6 + 2 * p.stations)
    air.birds(sk, p, 3, 2)

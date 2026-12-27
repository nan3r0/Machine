"""The sea set: open water under a sky with a sun, clouds and birds, a sailboat, a buoy and a lighthouse rock
in the margins, a ship's hull for the name, swells that move and fish and a fin below the water line. Its
ground is the water line: the subject floats above it."""

import math
from dataclasses import replace

import numpy as np

from pipeline.visuals.board.scenery import air, kit, seabed
from pipeline.visuals.board.scenery.kit import EDGE, INK, Plan, Sketch, Spot, pal, rect, ring, swing


def _boat(sp: Spot, bob: float) -> None:
    sp = replace(sp, y=sp.y + bob)
    t = sp.sk.t
    sp.thick(2, [(0, -30), (0, -260)], pal("plank"), 10, 3)
    sp.blob(2, [(8, -250), (8, -56), (104, -56)], pal("sail"), 5, 0.5)
    sp.blob(2, [(-8, -236), (-8, -56), (-92, -56)], pal("white"), 5, 0.5)
    sp.blob(2, [(0, -262), (36, -268 + 6 * math.sin(6 * t)), (0, -280)], pal("clay"), 3, 0)
    sp.blob(2, [(-120, -34), (120, -34), (86, 10), (-86, 10)], pal("wood"), 7, 0.8)
    sp.line(2, [(-110, -20), (110, -20)], pal("plank"), 4, 0.5)


def _buoy(sp: Spot, bob: float) -> None:
    sp = replace(sp, y=sp.y + bob)
    sp.thick(2, [(0, -66), (0, -170)], pal("charcoal"), 8, 3)
    sp.blob(2, ring(0, -184, 16, n=10), pal("brass"), 4, 0)
    sp.blob(2, [(-34, 6), (-26, -70), (26, -70), (34, 6)], pal("clay"), 6, 0.8)
    sp.line(2, [(-30, -28), (30, -28)], pal("white"), 12, 0)
    sp.line(2, [(-60, 12), (-30, 18), (30, 18), (60, 12)], pal("sea"), 5, 0)


def _lighthouse(sp: Spot, bob: float) -> None:
    sp.blob(2, [(-130, 10), (-104, -64), (-44, -108), (60, -98), (118, -40), (130, 10)], pal("stone"), 7, 2.0)
    sp.blob(2, [(-34, -96), (-24, -300), (24, -300), (34, -96)], pal("white"), 6, 0.8)
    for y in (-150, -230):
        near, far = 34 + (y + 96) * 0.049, 34 + (y - 36 + 96) * 0.049
        sp.blob(2, [(-near, y), (near, y), (far, y - 36), (-far, y - 36)], pal("clay"), 4, 0)
    sp.blob(2, kit.rect(-18, -340, 18, -300), pal("glass"), 5, 0)
    sp.blob(2, [(-30, -340), (0, -372), (30, -340)], pal("brass"), 5, 0)
    sp.line(2, [(-110, 4), (-60, -4 + bob), (0, 4), (60, -4 - bob), (110, 4)], pal("sea"), 5, 0)


def _fin(sk: Sketch, p: Plan, depth: int) -> None:
    """A shark's fin going back and forth under the water line, with its wake."""
    x, way = swing(sk.t, p.box[0] + EDGE + 140, p.box[2] - EDGE - 140, 26, 0.9 + sk.seed)
    y = p.ground + 64
    sk.blob(depth, np.array([(x - 44 * way, y), (x + 8 * way, y - 54), (x + 44 * way, y)]), pal("grey"), 5, 0)
    wake = [(x - way * (50 + 26 * j), y + 4 + 3 * math.sin(5 * sk.t - j)) for j in range(1, 5)]
    sk.line(depth, np.array(wake), pal("white"), 6, 0)


def sea(sk: Sketch, p: Plan) -> None:
    x0, y0, x1, y1 = p.box
    sk.fill(0, rect(*p.box), pal("sky"))
    air.sun(sk, p, 0)
    air.clouds(sk, p, 0, 3)
    horizon = p.band[1] - 20
    sk.fill(0, rect(x0, horizon, x1, y1), pal("glass"))
    sk.line(0, np.array([(x0 + EDGE, horizon), (x1 - EDGE, horizon)]), INK, 5, 1.0)
    far, _ = swing(sk.t, x0 + EDGE + 200, x1 - EDGE - 200, 90, sk.seed)
    ship = Spot(sk, far, horizon + 4, 0.3)
    ship.blob(0, [(-100, -34), (100, -34), (70, 8), (-70, 8)], pal("charcoal"), 8, 0)
    ship.blob(0, [(0, -40), (0, -200), (80, -50)], pal("sail"), 8, 0)
    xs = np.linspace(x0, x1, int((x1 - x0) / 30) + 1)
    top = np.c_[xs, p.ground + 4 + 10 * np.sin(xs / 70 + 1.8 * sk.t)]
    sk.fill(1, np.vstack([top, [(x1, y1), (x0, y1)]]), pal("sea"))
    sk.line(1, top[1:-1], INK, 7, 0)
    for _, _, a, b in p.slots():
        crest = Spot(sk, (a + b) / 2, p.ground, (b - a) / kit.SLOT_PX)
        rows = [crest.at([(dx + 40 * (r % 2), -90 - 80 * r + 4 * math.sin(2 * sk.t + dx + r)),
                          (dx + 40 * (r % 2) + 28, -98 - 80 * r), (dx + 40 * (r % 2) + 56, -90 - 80 * r)])
                for r in range(5) for dx in (-110, -10)]
        sk.lines(1, rows, pal("sea"), 5)
    bob = 7 * math.sin(2 * sk.t)
    kit.decorate(sk, p, (lambda sp: _boat(sp, bob), lambda sp: _buoy(sp, -bob),
                         lambda sp: _lighthouse(sp, bob)))
    a, b = p.margin(0, 1)
    hull = Spot(sk, (a + b) / 2, p.ground + 6 * math.sin(1.6 * sk.t), (b - a) / kit.SLOT_PX)
    kit.slab(hull, 2, pal("wood"), [(-130, -314), (-96, -326), (0, -334), (96, -326), (130, -314)])
    hull.thick(2, [(0, -334), (0, -520)], pal("plank"), 14, 4)
    hull.blob(2, [(0, -516), (50, -504 + 8 * math.sin(5 * sk.t)), (0, -480)], pal("clay"), 4, 0)
    hull.line(2, [(-124, -14), (124, -14)], pal("brass"), 6, 0.5)
    for x in (-90, -30, 30, 90):
        hull.blob(2, ring(x, -36, 11, n=10), pal("glass"), 4, 0)
    hull.line(3, [(-150, 6), (-70, -2), (70, 6), (150, -2)], pal("sea"), 6, 0.5)
    air.birds(sk, p, 3, 3)
    seabed.fishes(sk, p, 3, 2 + p.stations, p.below)
    _fin(sk, p, 3)

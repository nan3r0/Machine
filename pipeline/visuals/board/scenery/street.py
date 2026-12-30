"""The street set: a skyline of windows under a sky with clouds, a pavement and a road, shopfronts, lamp posts
with a bench and a tree with a hydrant in the margins, a brick wall for the name and a car that drives to and
fro in front. No shop sign or number carries lettering."""

import math

import numpy as np

from pipeline.visuals.board.scenery import air, kit
from pipeline.visuals.board.scenery.kit import EDGE, INK, Plan, Sketch, Spot, pal, rect, ring, rot, swing


def skyline(sk: Sketch, p: Plan, depth: int) -> None:
    """Far buildings of different heights whose roofs stay in the band above the free boxes. None stands
    in a free box's width: the open sky there reaches the ground, so the subject has sky behind it."""
    x0, _, x1, _ = p.box
    bottom = p.band[1]
    edges, tops = [x0 + EDGE], []
    while edges[-1] < x1 - EDGE - 60:
        edges.append(min(edges[-1] + sk.rng.uniform(100, 160), x1 - EDGE))
        tops.append(bottom - 30 - sk.rng.uniform(60, 280))
    edges[-1] = x1 - EDGE
    houses = [(xl, xr, y) for xl, xr, y in zip(edges, edges[1:], tops, strict=False)
              if not any(xl < f[2] and xr > f[0] for f in p.free)]
    sk.fills(depth, [rect(xl, y, xr, p.ground) for xl, xr, y in houses], pal("plaster"))
    for xl, xr, y in houses:
        sk.line(depth, [(xl, bottom), (xl, y), (xr, y), (xr, bottom)], INK, 5, 1.0)
    panes = [rect(xl + 20 + 46 * c, y0, xl + 42 + 46 * c, y0 + 30)
             for xl, xr, y in houses
             for c in range(int((xr - xl - 30) // 46))
             for y0 in np.arange(y + 24, bottom - 40, 56)]
    sk.fills(depth, panes, pal("glass"))
    sk.lines(depth, [np.vstack([w, w[:1]]) for w in panes], INK, 3)


def shopfront(sp: Spot) -> None:
    sp.blob(2, rect(-120, -262, 120, 0), pal("brick"), 6, 1.0)
    sp.blob(2, rect(-128, -284, 128, -258), pal("stone"), 6, 0.5)
    for x in (-100, 44):
        sp.blob(2, rect(x, -112, x + 56, -34), pal("glass"), 4, 0)
        sp.blob(2, rect(x + 12, -62, x + 44, -34), pal("clay"), 3, 0)
    sp.blob(2, rect(-26, -118, 26, 0), pal("wood"), 5, 0.5)
    sp.blob(2, [(-130, -176), (130, -176), (118, -130), (-118, -130)], pal("clay"), 6, 0.5)
    for x in (-80, -20, 40, 100):
        sp.line(2, [(x, -176), (x - 2, -130)], pal("white"), 18, 0)
    sp.blob(2, rect(-100, -240, -44, -196), pal("glass"), 4, 0)
    sp.blob(2, rect(44, -240, 100, -196), pal("glass"), 4, 0)


def lamp_bench(sp: Spot) -> None:
    sp.thick(2, [(-70, 0), (-70, -340)], pal("charcoal"), 12, 3)
    sp.thick(2, [(-70, -340), (-30, -352)], pal("charcoal"), 8, 3)
    sp.blob(2, [(-48, -352), (-6, -352), (-16, -386), (-38, -386)], pal("brass"), 5, 0.5)
    sp.blob(2, rect(-92, -14, -48, 4), pal("charcoal"), 5, 0)
    sp.blob(2, rect(10, -56, 120, -40), pal("wood"), 5, 0.5)
    sp.blob(2, rect(10, -110, 120, -66), pal("plank"), 5, 0.5)
    for x in (20, 110):
        sp.thick(2, [(x, -40), (x, 0)], pal("charcoal"), 8, 3)


def street_tree(sp: Spot) -> None:
    sp.thick(2, [(-40, 0), (-38, -150)], pal("plank"), 24, 4)
    sway = 6 * math.sin(1.4 * sp.sk.t)
    sp.blob(2, ring(-40 + sway, -230, 76, 64, 14), pal("leaf"), 6, 2.0)
    sp.blob(2, rect(54, -64, 88, 0), pal("clay"), 5, 0.5)
    sp.blob(2, ring(71, -66, 22, 12, 10), pal("clay"), 5, 0)
    for x in (40, 88):
        sp.blob(2, rect(x - 8 + (x > 60) * 8, -44, x + (x > 60) * 8, -30), pal("brass"), 3, 0)


def car(sk: Sketch, p: Plan, depth: int) -> None:
    """A car that drives to and fro along the road, its wheels turning."""
    x, way = swing(sk.t, p.box[0] + EDGE + 110, p.box[2] - EDGE - 110, 21, 0.7 * sk.seed)
    sp = Spot(sk, x, p.ground + 235 + 2 * math.sin(14 * sk.t), 1.0, way)
    body = [(-98, -24), (-98, -56), (-58, -66), (-38, -104), (38, -104), (62, -66), (98, -56), (98, -24)]
    sp.blob(depth, body, pal("blue"), 6, 0)
    sp.blob(depth, [(-30, -98), (30, -98), (48, -70), (-48, -70)], pal("glass"), 4, 0)
    sp.line(depth, [(0, -98), (0, -70)], INK, 4, 0)
    sp.blob(depth, ring(92, -44, 8, n=8), pal("brass"), 3, 0)
    for wx in (-55, 55):
        sp.blob(depth, ring(wx, -20, 22, n=12), pal("charcoal"), 5, 0)
        sp.blob(depth, ring(wx, -20, 10, n=8), pal("grey"), 3, 0)
        spin = x / 22
        for k in range(2):
            sp.line(depth, rot([(-10, 0), (10, 0)], spin + k * math.pi / 2) + (wx, -20), INK, 3, 0)


def street(sk: Sketch, p: Plan) -> None:
    x0, _, x1, y1 = p.box
    sk.fill(0, rect(*p.box), pal("sky"))
    air.clouds(sk, p, 0, 2)
    skyline(sk, p, 0)
    kit.earth(sk, p, 1, pal("stone"), pal("grey"), 4.0)
    kerb = p.ground + 70
    sk.fill(1, rect(x0, kerb, x1, y1), pal("asphalt"))
    sk.line(1, np.array([(x0 + EDGE, kerb), (x1 - EDGE, kerb)]), INK, 7, 1.0)
    sk.lines(1, [np.array([(x, p.ground + 235), (x + 80, p.ground + 235)])
                 for x in np.arange(x0 + 40, x1 - 120, 180)], pal("white"), 10)
    kit.decorate(sk, p, (shopfront, lamp_bench, street_tree))
    a, b = p.margin(0, 1)
    wall = Spot(sk, (a + b) / 2, p.ground, (b - a) / kit.SLOT_PX)
    parapet = [(-132, -318), (-132, -340), (-90, -340), (-90, -326), (90, -326), (90, -340), (132, -340),
               (132, -318)]
    kit.slab(wall, 2, pal("brick"), parapet)
    wall.blob(2, rect(50, -400, 92, -326), pal("brick"), 5, 0.5)
    wall.line(2, [(-132, -312), (132, -312)], pal("plaster"), 5, 0.5)
    for y in (-14, -34):
        wall.line(2, [(-128, y), (128, y)], pal("plaster"), 4, 0.5)
    for j in range(3):
        puff = kit.circle(71 + 8 * math.sin(2 * sk.t + j), kit.loop(sk.t, -410, -520, 3.0, j / 3), 10 + 3 * j)
        wall.line(2, puff, pal("grey"), 5, 0)
    air.birds(sk, p, 3, 2)
    car(sk, p, 3)

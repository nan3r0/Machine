"""The land set: fields under mountains and a sun, with a windmill that turns, a farmhouse with chimney
smoke, a tree in the breeze and a fence with sunflowers in the margins, a big boulder for the name, grass
tufts in front and birds above."""

import math
from dataclasses import replace

import numpy as np

from pipeline.visuals.board.scenery import air, kit
from pipeline.visuals.board.scenery.kit import INK, Plan, Sketch, Spot, circle, loop, pal, rect, ring, rot


def tree(sp: Spot) -> None:
    sp.thick(2, [(0, 0), (4, -90), (0, -170)], pal("plank"), 30, 5)
    crown = replace(sp, x=sp.x + sp.flip * sp.k * 5 * math.sin(1.5 * sp.sk.t))
    crown.blob(2, ring(0, -250, 88, 76, 14), pal("leaf"), 6, 3.0)
    crown.blob(2, ring(-40, -210, 44, 36, 10), pal("grass"), 5, 1.0)
    for x, y in ((-30, -280), (34, -250), (6, -214)):
        crown.blob(2, ring(x, y, 9, n=8), pal("clay"), 3, 0)


def windmill(sp: Spot) -> None:
    sp.blob(2, [(-50, 0), (-34, -200), (34, -200), (50, 0)], pal("plaster"), 6, 1.0)
    sp.blob(2, rect(-12, -70, 12, 0), pal("wood"), 4, 0)
    sp.blob(2, [(-44, -200), (0, -262), (44, -200)], pal("clay"), 6, 0.5)
    sp.blob(2, ring(0, -150, 9, n=8), pal("glass"), 3, 0)
    turn = 0.8 * sp.sk.t
    for k in range(4):
        a = turn + k * math.pi / 2
        sp.line(2, rot([(0, 0), (104, 0)], a) + (0, -214), pal("plank"), 8, 0)
        sp.blob(2, rot([(20, -2), (104, -2), (104, -30), (20, -30)], a) + (0, -214), pal("sail"), 4, 0)
    sp.blob(2, ring(0, -214, 10, n=8), pal("brass"), 4, 0)


def farmhouse(sp: Spot) -> None:
    sp.blob(2, [(63, -186), (63, -140), (89, -140), (89, -186)], pal("brick"), 5, 0.5)
    sp.blob(2, rect(-100, -120, 100, 0), pal("plaster"), 6, 1.0)
    sp.blob(2, [(-116, -120), (0, -204), (116, -120)], pal("clay"), 6, 1.0)
    sp.blob(2, rect(-22, -72, 22, 0), pal("wood"), 5, 0.5)
    for x in (-70, 56):
        sp.blob(2, rect(x - 14, -88, x + 14, -56), pal("glass"), 4, 0)
    for j in range(3):
        y = loop(sp.sk.t, -200, -340, 3.0, j / 3)
        sp.line(2, circle(76 + 10 * math.sin(2 * sp.sk.t + j), y, 12 + 3 * j), pal("grey"), 5, 0)


def meadow(sp: Spot) -> None:
    for x in (-110, -40, 30, 100):
        sp.thick(2, [(x, 4), (x, -92)], pal("wood"), 12, 3)
    for y in (-30, -66):
        sp.line(2, [(-118, y), (108, y)], pal("plank"), 6, 1.0)
    for j, x in enumerate((-70, -4, 66)):
        sway = 12 * math.sin(1.8 * sp.sk.t + j)
        sp.thick(2, [(x, 0), (x + sway / 2, -90), (x + sway, -170)], pal("weed"), 8, 3)
        sp.blob(2, ring(x + sway, -190, 24, n=12), pal("brass"), 4, 0)
        sp.blob(2, ring(x + sway, -190, 10, n=8), pal("plank"), 3, 0)


def land(sk: Sketch, p: Plan) -> None:
    sk.fill(0, rect(*p.box), pal("sky"))
    air.sun(sk, p, 0, 0.15)
    air.clouds(sk, p, 0, 3)
    air.ridge(sk, p, 0, pal("lilac"), 380, 200, sk.seed, 290.0, True)
    air.ridge(sk, p, 1, pal("leaf"), 130, 50, 1.0 + sk.seed, 150.0)
    kit.earth(sk, p, 1, pal("grass"), pal("leaf"))
    kit.decorate(sk, p, (windmill, tree, farmhouse, meadow))
    a, b = p.margin(0, 1)
    rock = Spot(sk, (a + b) / 2, p.ground, (b - a) / kit.SLOT_PX)
    crown = [(-128, -316), (-80, -346), (-20, -358), (50, -350), (112, -330), (132, -316)]
    kit.slab(rock, 2, pal("stone"), crown)
    rock.blob(2, [(-70, -350), (-20, -362), (30, -356), (10, -340), (-40, -340)], pal("moss"), 4, 0.5)
    rock.line(2, [(60, -318), (76, -336), (70, -348)], INK, 4, 0.5)
    for x, rgb in ((-100, "coral"), (-60, "brass"), (50, "coral"), (96, "brass")):
        rock.line(2, [(x, -4), (x, -30)], pal("weed"), 5, 0)
        rock.blob(2, ring(x, -38, 8, n=8), pal(rgb), 3, 0)
    air.birds(sk, p, 3, 3)
    tufts = []
    for x in sk.rng.uniform(p.box[0] + 30, p.box[2] - 30, int((p.box[2] - p.box[0]) / 60)):
        y = sk.rng.uniform(p.ground + 60, p.box[3] - 40)
        sway = 5 * math.sin(2 * sk.t + x)
        blades = [(x - 12, y), (x - 4 + sway, y - 26), (x, y), (x + 4 + sway, y - 30), (x + 12, y)]
        tufts.append(np.array(blades))
    sk.lines(3, tufts, pal("leaf"), 5)

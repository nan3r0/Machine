"""The room set: a plaster wall with a window whose curtains stir, a lamp that swings on its cord and pictures
above a wooden floor, a clock with a swinging pendulum, a bookshelf and an armchair with a plant in the
margins, a wall section for the name, a rug and a cat with a swishing tail in front. No clock face, book or
picture carries lettering."""

import math

import numpy as np

from pipeline.visuals.board.scenery import kit
from pipeline.visuals.board.scenery.kit import Plan, Sketch, Spot, pal, rect, ring, rot

BOOKS = ("clay", "blue", "weed", "leather", "navy", "lilac", "coral", "brass")


def window(sk: Sketch, p: Plan, cx: float) -> None:
    top, bottom = p.band[0] + 70, p.band[1] - 30
    sk.blob(0, rect(cx - 100, top, cx + 100, bottom), pal("wood"), 8, 0.5)
    sk.blob(0, rect(cx - 84, top + 16, cx + 84, bottom - 16), pal("glass"), 5, 0)
    sk.line(0, np.array([(cx, top + 16), (cx, bottom - 16)]), pal("wood"), 8, 0)
    sk.line(0, np.array([(cx - 84, (top + bottom) / 2), (cx + 84, (top + bottom) / 2)]), pal("wood"), 8, 0)
    sk.line(0, np.array([(cx - 150, top - 14), (cx + 150, top - 14)]), pal("brass"), 8, 0.5)
    sway = 10 * math.sin(1.1 * sk.t + cx)
    for side in (-1, 1):
        edge = [(cx + side * 140, top - 6), (cx + side * (84 + sway), top - 6),
                (cx + side * (76 + 1.6 * sway), (top + bottom) / 2), (cx + side * (88 + sway), bottom + 8),
                (cx + side * 140, bottom + 8)]
        sk.blob(0, np.array(edge), pal("clay"), 6, 0)


def hanging_lamp(sk: Sketch, p: Plan, cx: float) -> None:
    ceiling = p.band[0]
    a = 0.14 * math.sin(1.6 * sk.t + cx)
    shade = rot([(-50, 160), (50, 160), (30, 110), (-30, 110)], a) + (cx, ceiling)
    sk.line(0, np.array([(cx, ceiling), shade[2:4].mean(axis=0)]), pal("charcoal"), 4, 0)
    sk.blob(0, shade, pal("brass"), 6, 0)


def picture(sk: Sketch, cx: float, y: float) -> None:
    sk.blob(0, rect(cx - 50, y, cx + 50, y + 80), pal("wood"), 6, 0.5)
    sk.blob(0, rect(cx - 40, y + 10, cx + 40, y + 70), pal("sky"), 4, 0)
    hill = [(cx - 40, y + 70), (cx - 10, y + 36), (cx + 14, y + 56), (cx + 26, y + 44), (cx + 40, y + 70)]
    sk.blob(0, hill, pal("leaf"), 4, 0)


def clock(sp: Spot) -> None:
    sp.blob(2, [(-50, 0), (-50, -330), (-30, -372), (30, -372), (50, -330), (50, 0)], pal("wood"), 7, 1.0)
    sp.blob(2, ring(0, -310, 34, n=16), pal("white"), 5, 0)
    marks = []
    for k in range(12):
        s, co = math.sin(k * math.pi / 6), math.cos(k * math.pi / 6)
        marks.append(sp.at([(30 * s, -310 - 30 * co), (24 * s, -310 - 24 * co)]))
    sp.sk.lines(2, marks, pal("charcoal"), 4)
    t = sp.sk.t
    for reach, rate in ((18, 0.05), (26, 0.6)):
        tip = (reach * math.sin(rate * t), -310 - reach * math.cos(rate * t))
        sp.line(2, [(0, -310), tip], pal("charcoal"), 5, 0)
    sp.blob(2, rect(-44, -250, 44, -40), pal("glass"), 5, 0)
    a = 0.18 * math.sin(4.2 * t)
    sp.line(2, [(0, -250), (150 * math.sin(a), -250 + 150 * math.cos(a))], pal("charcoal"), 4, 0)
    sp.blob(2, ring(150 * math.sin(a), -250 + 150 * math.cos(a), 14, n=10), pal("brass"), 4, 0)


def bookshelf(sp: Spot) -> None:
    sp.blob(2, rect(-100, -300, 100, 0), pal("wood"), 7, 1.0)
    for row, floor in enumerate((-204, -104, -4)):
        sp.line(2, [(-100, floor), (100, floor)], pal("plank"), 8, 0.5)
        x = -90
        for j in range(8):
            w, h = 14 + 3 * ((j + row) % 3), 52 + 9 * ((j * 2 + row) % 4)
            if x + w > 90:
                break
            sp.blob(2, rect(x, floor - 4 - h, x + w, floor - 4), pal(BOOKS[(j + 3 * row) % len(BOOKS)]), 3, 0)
            x += w + 4


def armchair(sp: Spot) -> None:
    sp.blob(2, rect(-100, -180, -20, -40), pal("clay"), 6, 1.0)
    sp.blob(2, rect(-100, -90, 30, -40), pal("coral"), 6, 1.0)
    sp.blob(2, rect(-106, -110, -80, -40), pal("clay"), 5, 0.5)
    for x in (-94, 18):
        sp.line(2, [(x, -40), (x - 2, 0)], pal("plank"), 8, 0)
    sp.blob(2, [(60, 0), (66, -60), (104, -60), (110, 0)], pal("clay"), 5, 0.5)
    for k, dx in enumerate((-50, -16, 18, 50)):
        sway = 8 * math.sin(2 * sp.sk.t + k)
        sp.thick(2, [(85, -60), (85 + dx / 2 + sway / 2, -120), (85 + dx + sway, -150 - 14 * (k % 2))],
                 pal("weed"), 8, 3)


def rug_and_cat(sk: Sketch, p: Plan, cx: float) -> None:
    rug = Spot(sk, cx, p.ground + 180, 1.0)
    rug.blob(3, ring(0, 0, 260, 66, 24), pal("blue"), 6, 2.0)
    rug.line(3, np.vstack([ring(0, 0, 200, 46, 20), ring(0, 0, 200, 46, 20)[:1]]), pal("sail"), 5, 0.5)
    cat = Spot(sk, cx + 70, p.ground + 205, 0.8)
    swish = 22 * math.sin(2.6 * sk.t)
    cat.thick(3, [(44, -20), (92, -26), (118 + swish, -70), (112 + swish, -96)], pal("fish_orange"), 12, 3)
    cat.blob(3, ring(0, -30, 50, 32, 14), pal("fish_orange"), 6, 0)
    cat.blob(3, ring(-46, -48, 24, n=12), pal("fish_orange"), 5, 0)
    cat.blob(3, np.array([(-62, -66), (-58, -92), (-44, -70)]), pal("fish_orange"), 4, 0)
    cat.blob(3, np.array([(-40, -70), (-30, -92), (-28, -62)]), pal("fish_orange"), 4, 0)


def room(sk: Sketch, p: Plan) -> None:
    x0, _, x1, _ = p.box
    sk.fill(0, rect(*p.box), pal("plaster"))
    for i in range(p.stations):
        cx = x0 + (i + 0.5) * p.sw
        window(sk, p, cx)
        hanging_lamp(sk, p, cx + 330)
        picture(sk, cx - 330, p.band[0] + 110)
    kit.earth(sk, p, 1, pal("wood"), pal("plank"), 0.0)
    kit.decorate(sk, p, (clock, bookshelf, armchair))
    a, b = p.margin(0, 1)
    wall = Spot(sk, (a + b) / 2, p.ground, (b - a) / kit.SLOT_PX)
    kit.slab(wall, 2, pal("sail"), [(-130, -318), (-60, -322), (0, -324), (60, -322), (130, -318)])
    wall.blob(2, rect(-140, -50, 140, 10), pal("wood"), 5, 0.5)
    wall.line(2, [(-128, -312), (128, -312)], pal("plank"), 5, 0.5)
    wall.blob(2, [(-14, -324), (14, -324), (8, -362), (-8, -362)], pal("brass"), 4, 0)
    for i in range(p.stations):
        rug_and_cat(sk, p, x0 + (i + 0.5) * p.sw)

"""Throwaway spike: the whole antikythera script in the sample's style, one continuous take.

The first 14 s are sample.py; this adds the rest of the story below it on the same paper.
`python spike/toon/b9/full.py` writes out/b9full/sample.mp4; `--stills 20 40` writes PNGs only.
"""

import math
import multiprocessing
import subprocess
import sys

import numpy as np

sys.path.insert(0, "spike/toon/b9")
import sample as s  # noqa: E402
from sample import (  # noqa: E402
    BRONZE, DARK, GREY, INK, PAPER, PLANK, RED, SAND, SEA, WEED, WOOD,
    amphora, blob, calendar, diver, dyn, ease, fill, fish, line, mix, person, ring, rng, stand, weed, write,
)

s.GLYPHS.update({
    "7": [[(0, 0), (4, 0), (1.4, 6)]],
    "8": [[(2, 0), (3.6, 1), (3.4, 2.4), (2, 3), (0.4, 4), (0.4, 5.2), (2, 6), (3.6, 5.2), (3.6, 4), (2, 3),
           (0.6, 2.4), (0.4, 1), (2, 0)]],
    "D": [[(0, 0), (0, 6), (2.2, 6), (4, 4.2), (4, 1.8), (2.2, 0), (0, 0)]],
    "L": [[(0, 0), (0, 6), (3.8, 6)]],
    "M": [[(0, 6), (0, 0), (2, 3), (4, 0), (4, 6)]],
    "O": [[(1, 0), (3, 0), (4, 1.5), (4, 4.5), (3, 6), (1, 6), (0, 4.5), (0, 1.5), (1, 0)]],
    "P": [[(0, 6), (0, 0), (3, 0.3), (4, 1.6), (3, 3), (0, 3.2)]],
    "S": [[(3.8, 0.8), (2.2, 0), (0.4, 1), (0.8, 2.6), (3.2, 3.4), (3.8, 4.8), (2, 6), (0.2, 5.2)]],
    "U": [[(0, 0), (0, 4.4), (1.2, 6), (2.8, 6), (4, 4.4), (4, 0)]],
    "X": [[(0, 0), (4, 6)], [(4, 0), (0, 6)]],
    "?": [[(0.4, 1.4), (1.4, 0), (3, 0), (4, 1.4), (3.2, 2.8), (2, 3.6), (2, 4.4)], [(2, 5.6), (2, 6)]],
})
s.LOOKS["scientist"] = (s.WHITE, s.WHITE, (70, 84, 108), (40, 40, 46), "none")
s.LOOKS["athlete"] = (s.WHITE, s.SKIN, s.SKIN, (176, 112, 40), "none")

# the pictures keep their own clock; these knots map it to the retimed narration
OLD = [0.0, 64.0, 69.5, 71.65, 74.1, 80.4]
NEW = [0.0, 64.0, 68.583, 69.38, 71.421, 77.721]
s.LENGTH, s.OUT, s.VOICE, s.TIMINGS = NEW[-1], s.Path("out/b9full"), "voice-post.wav", "timings-post.json"
NAME = ("DAILY", "MYSTERIES", "EXPLAINED")


def box(cx, cy, w, h):
    return [(cx - w, cy - h), (cx + w, cy - h), (cx + w, cy + h), (cx - w, cy + h), (cx - w, cy - h)]


def gear_points(x, y, r, teeth=10, turn=0.0):
    a = np.linspace(0, 2 * math.pi, teeth * 4 + 1) + turn
    rad = np.array([r if i % 4 < 2 else r * 0.78 for i in range(len(a))])
    return np.c_[x + rad * np.cos(a), y + rad * np.sin(a)]


def gear(x, y, r, t0, teeth=10, rgb=BRONZE, until=99):
    fill(gear_points(x, y, r, teeth), t0 + 0.2, rgb, until)
    line(gear_points(x, y, r, teeth), t0, 0.3, width=5, amp=0.4, until=until)
    fill(ring(x, y, r * 0.3, n=14), t0 + 0.35, PAPER, until)
    line(ring(x, y, r * 0.3, n=14), t0 + 0.2, 0.15, width=5, amp=0.4, until=until)


def spinner(x, y, r, teeth, speed, t0, rgb=BRONZE, phase=0.0):
    """A turning gear with spokes."""

    def build(t):
        turn = phase + speed * max(t - t0, 0)
        out = [("fill", gear_points(x, y, r, teeth, turn), rgb, 0), ("line", gear_points(x, y, r, teeth, turn), INK, 5),
               ("fill", ring(x, y, r * 0.55, n=24), (236, 198, 128), 0), ("line", ring(x, y, r * 0.55, n=24), INK, 4)]
        for k in range(4):
            a = turn + k * math.pi / 2
            out.append(("line", np.array([(x, y), (x + r * 0.55 * math.cos(a), y + r * 0.55 * math.sin(a))]), INK, 6))
        out.append(("fill", ring(x, y, r * 0.13, n=12), INK, 0))
        return out

    dyn(build, t0)


def seafloor(y, t0, span=900):
    top = [(x, y + 20 * math.sin(x / 120)) for x in range(-span, span + 1, 40)]
    fill(top + [(span, y + 900), (-span, y + 900)], t0 + 0.3, SAND)
    line(top, t0, 0.7)
    for x, dy in zip(rng.uniform(-span * 0.8, span * 0.8, 50), rng.uniform(45, 150, 50)):
        line([(x, y + dy), (x + rng.uniform(3, 12), y + dy + rng.uniform(-3, 3))], t0 + rng.uniform(0.3, 1.0), 0.1,
             DARK, 5, amp=0)
    for x, dy, rx, ry in ((-560, 36, 54, 30), (-490, 54, 28, 18), (540, 46, 62, 32)):
        blob(ring(x, y + dy, rx, ry, 11), t0 + 0.4, 0.3, (170, 166, 160), width=6, amp=3)


def crusted(cx, cy, k, t0, bits=True):
    """The lump of rock and bronze, `k` times its base size."""

    def at(pts):
        return [(cx + x * k, cy + y * k) for x, y in pts]

    blob(at([(-150, 40), (-132, -40), (-78, -88), (0, -104), (76, -80), (132, -18), (122, 56), (58, 92), (-60, 96),
             (-150, 40)]), t0, 0.5, (160, 164, 140), width=10, amp=5)
    for crack in ([(-128, -20), (-96, 6), (-110, 44)], [(72, -70), (64, -40), (100, -18)],
                  [(-40, 92), (-20, 60), (-44, 34)], [(40, 20), (72, 40), (66, 74)]):
        line(at(crack), t0 + 0.6, 0.2, width=6)
    for x, y, r in ((-96, -44, 12), (100, 24, 15), (20, 68, 10), (-30, -70, 9), (-110, 30, 8), (58, -52, 7)):
        fill(ring(cx + x * k, cy + y * k, r * k, n=10), t0 + 0.7, (112, 124, 96))
        line(ring(cx + x * k, cy + y * k, r * k, n=10), t0 + 0.7, 0.1, width=4, amp=0.3)
    if bits:
        gear(cx - 30 * k, cy - 6 * k, 52 * k, t0 + 0.9)
        gear(cx + 52 * k, cy + 34 * k, 32 * k, t0 + 1.1, teeth=8)


def walk_in(x0, x1, start, stop, ground, then):
    """Walks from x0 to x1, with `then(t)` giving the hands and face."""

    def pose(t):
        walk = 1 - ease(t, stop - 0.25, stop)
        x = x0 + (x1 - x0) * ease(t, start, stop)
        step = 10 * t
        feet = [(68 * math.sin(step + k) * walk + side * 30 * (1 - walk), 42 * max(0, math.cos(step + k)) * walk)
                for k, side in ((math.pi, -1), (0, 1))]
        q = stand(x, ground, **then(t))
        q["bf"], q["ff"] = feet
        return q

    return pose


def looker(x, ground, at, side):
    """Stands breathing, then at `at` points to one side, surprised."""

    def pose(t):
        u = ease(t, at, at + 0.3)
        out_ = (side * 180, -60 + 8 * math.sin(3 * t))
        fh = mix((80, 190), out_, u if side > 0 else 0)
        bh = mix((-80, 190), out_, u if side < 0 else 0)
        return stand(x, ground + 5 * math.sin(2.4 * t), fh=fh, bh=bh, face="shock" if u > 0.5 else "calm")

    return pose


def cheer(x, ground, at):
    def pose(t):
        u = ease(t, at, at + 0.3)
        hop = 55 * abs(math.sin(5 * (t - at))) * u * (1 - ease(t, at + 1.4, at + 1.8))
        return stand(x, ground - hop, fh=mix((80, 190), (110, -150), u), bh=mix((-80, 190), (-110, -150), u),
                     face="smile")

    return pose


# the channel's name on a board across the hull
board = [(-275, 2515), (-5, 2515), (-5, 2625), (-275, 2625), (-275, 2515)]
blob(board, 8.1, 0.3, (244, 222, 176), width=6, amp=1)
for row, word in enumerate(("DAILY", "MYSTERIES", "EXPLAINED")):
    write(word, -140, 2538 + row * 32, 24, 8.7 + row * 0.12, 0.25, INK, 4)

# S2 (14.4 to 23): the crusted lump and its dates
seafloor(4240, 14.0)
crusted(0, 4060, 1.9, 14.3)
weed(-420, 4250, 260, 1.0, 14.6)
weed(430, 4260, 200, 3.0, 14.8)
amphora(-500, 4190, -1.2, 15.0)
amphora(520, 4200, 0.9, 15.2)
for i in range(6):
    line(ring(-330 + 40 * math.sin(i * 2.1), 3900 - i * 55, 10 + i % 3 * 6), 15.0 + i * 0.25, 0.2, SEA, 5,
         move=lambda t: (0, -35 * (t - 15.0)), amp=0.3, until=23)
fish(560, 3760, -1, 60, (242, 156, 62), 1.0, 14.6)
fish(640, 3860, -1, 60, (242, 156, 62), 0.6, 14.6)
person("diver", 0.75, 15.2, diver(-430, 3760, 40, 15.2, aim=(16.6, 17.2)))
calendar(-200, 4720, ["205", "BC"], 20.4)
calendar(200, 4720, ["87", "BC"], 21.6)

# S3 (23.8 to 34): silence, then Derek de Solla Price in 1951
S3 = 6400


def clock(cx, cy, r, t0):
    blob(ring(cx, cy, r, n=40), t0, 0.5, (255, 255, 255), width=12, amp=1)
    for k in range(12):
        a = k * math.pi / 6
        line([(cx + r * 0.78 * math.cos(a), cy + r * 0.78 * math.sin(a)),
              (cx + r * 0.9 * math.cos(a), cy + r * 0.9 * math.sin(a))], t0 + 0.4, 0.1, width=7, amp=0)

    def hands(t):
        spin = 0.6 * t + 18 * ease(t, t0 + 0.6, t0 + 2.4)
        out = [("line", np.array([(cx, cy), (cx + r * f * math.cos(a), cy + r * f * math.sin(a))]), INK, w)
               for a, f, w in ((spin * 3, 0.72, 8), (spin / 3, 0.46, 12))]
        return out + [("fill", ring(cx, cy, 12, n=12), RED, 0)]

    dyn(hands, t0 + 0.5)


clock(0, S3 - 420, 190, 23.5)
blob(box(0, S3 + 190, 330, 22), 24.6, 0.3, WOOD, width=8, amp=1)
for x in (-290, 290):
    blob(box(x, S3 + 370, 18, 160), 24.8, 0.2, PLANK, width=7, amp=1)
crusted(30, S3 + 66, 1.05, 24.7, bits=False)
gear(10, S3 + 60, 46, 25.3)
for dx in (-300, 250):  # cobwebs of the silent years
    for k in range(4):
        line([(dx, S3 + 170), (dx + 30 * k - 45, S3 + 80 - 10 * k)], 25.0, 0.2, GREY, 3, until=27.0, amp=1)
calendar(-520, S3 - 180, ["1951"], 26.7)
person("detective", 0.95, 27.8, walk_in(-900, -440, 28.0, 29.6, S3 + 540, lambda t: {
    "fh": mix(mix((80, 190), (190, -10), ease(t, 29.6, 30.0)), (80, -175), ease(t, 31.6, 31.9)),
    "face": "shock" if 31.6 < t < 33.0 else "smile"}))
for text, y, t0 in (("DEREK", -200, 29.5), ("PRICE", -120, 30.3)):
    write(text, 500, S3 + y, 58, t0, 0.5, INK, 8)
write("?", 40, S3 - 110, 130, 32.3, 0.5, RED, 14)

# S4 (35.2 to 43.9): what is inside, the X-ray
S4 = 8300
crusted(0, S4, 2.2, 35.0, bits=False)
for i, word in enumerate(NAME):  # the channel's name, carved large on the rock
    write(word, 0, S4 + (i - 1) * 72, 54, 35.7 + i * 0.15, 0.35, INK, 8)
write("?", 0, S4 - 390, 150, 35.6, 0.6, RED, 16, until=39.0)
for x in (-430, 430):
    blob(box(x, S4 + 20, 34, 330), 39.1, 0.4, (150, 164, 184), width=8, amp=1)
blob(box(0, S4 - 340, 470, 44), 39.3, 0.4, (150, 164, 184), width=8, amp=1)
blob(box(0, S4 + 370, 520, 26), 39.4, 0.3, (110, 122, 140), width=8, amp=1)
write("X RAY", 0, S4 - 340, 52, 39.6, 0.5, INK, 8)
INSIDE = ((-150, -30, 96, 0.7), (40, -80, 66, -1.0), (60, 70, 100, 0.5), (190, -10, 54, -1.2), (-60, 100, 58, -0.8),
          (-200, 100, 40, 1.4), (180, 120, 44, 1.1))
OUTLINE = ((-134, 34), (-118, -36), (-70, -78), (0, -92), (68, -70), (116, -16), (108, 50), (52, 82), (-54, 84))


def xray(t):
    edge = -300 + 600 * ease(t, 39.9, 43.2)
    if edge <= -299:
        return []
    seen = [(min(x * 2.2, edge), y * 2.2 + S4) for x, y in OUTLINE]
    out = [("fill", np.array(seen, float), (22, 52, 92), 0)]
    for x, y, r, speed in INSIDE:
        if x + r < edge:
            pts = gear_points(x, S4 + y, r, 12, speed * t)
            out += [("fill", pts, (120, 220, 214), 0), ("line", pts, (232, 255, 250), 4),
                    ("fill", ring(x, S4 + y, r * 0.3, n=14), (22, 52, 92), 0)]
    return out + [("thick", np.array([(edge, S4 - 250), (edge, S4 + 250)], float), (90, 250, 220), 14)]


dyn(xray, 39.9)
person("scientist", 0.85, 39.6, looker(-560, S4 + 560, 41.6, 1))
person("scientist", 0.85, 39.9, looker(560, S4 + 560, 42.3, -1))

# S5 (44.7 to 53.9): thirty survive, thirty-five in all
S5 = 10200
write("30", 0, S5 - 500, 200, 45.7, 0.6, RED, 16, until=50.9)
write("35", 0, S5 - 500, 200, 51.0, 0.5, RED, 16)
for i in range(35):
    x, y = (i % 7) * 140 - 420, S5 - 260 + (i // 7) * 140
    if i < 30:
        gear(x, y, 60, 44.6 + i * 0.045)
    else:
        line(gear_points(x, y, 60), 49.2 + (i - 30) * 0.1, 0.3, GREY, 4, until=51.0 + (i - 30) * 0.12, amp=0.4)
        gear(x, y, 60, 51.0 + (i - 30) * 0.12, rgb=(236, 196, 120))
TRAIN = S5 + 900
spinner(-260, TRAIN, 190, 24, 0.7, 51.6)
spinner(62, TRAIN + 56, 137, 17, -0.99, 51.8, (200, 140, 70), 0.14)
spinner(300, TRAIN - 70, 133, 16, 1.02, 52.1)
spinner(238, TRAIN + 250, 104, 13, 1.3, 52.4, (222, 176, 96), 0.1)

# S6 (54.5 to 63.5): the oldest analogue computer
S6 = 13000
blob(ring(0, S6, 380, n=72), 54.4, 0.8, BRONZE, width=12, amp=1)
for r, t0 in ((320, 54.8), (235, 55.1), (150, 55.4)):
    line(ring(0, S6, r, n=60), t0, 0.5, width=6, amp=0.7)
for k in range(48):
    a = k * math.pi / 24
    line([(322 * math.cos(a), S6 + 322 * math.sin(a)), (374 * math.cos(a), S6 + 374 * math.sin(a))],
         55.0 + k * 0.015, 0.08, width=6 if k % 4 == 0 else 3, amp=0)


def pointers(t):
    out = []
    for speed, length, rgb, r, moon in ((0.55, 275, (250, 196, 40), 40, False), (1.9, 195, (228, 232, 240), 30, True)):
        a = speed * (t - 55.6) - 1.9
        end = (length * math.cos(a), S6 + length * math.sin(a))
        out += [("thick", np.array([(0, S6), end], float), INK, 16), ("fill", ring(*end, r, n=24), rgb, 0),
                ("line", ring(*end, r, n=24), INK, 6)]
        if moon:
            out.append(("fill", ring(end[0] + 13, end[1] - 8, r * 0.75, n=20), (150, 120, 90), 0))
    return out + [("fill", ring(0, S6, 30, n=18), INK, 0)]


dyn(pointers, 55.6)
for i, (x, y) in enumerate(((-520, -300), (-440, -430), (480, -360), (540, -180), (-560, 120), (520, 250), (390, -470))):
    star = [(x + r * math.cos(a), S6 + y + r * math.sin(a))
            for k, a in enumerate(np.linspace(-1.57, 4.71, 11)) for r in [34 if k % 2 == 0 else 14]]
    blob(star, 58.0 + i * 0.12, 0.3, (250, 208, 60), width=5, amp=0.4)


def planets(t):
    out = []
    for i, (orbit, speed, r, rgb) in enumerate(((450, 0.5, 30, (196, 90, 60)), (520, 0.3, 44, (90, 150, 190)),
                                                (590, 0.2, 36, (206, 160, 110)))):
        a = speed * t + i * 2.2
        x, y = orbit * math.cos(a), S6 + orbit * math.sin(a)
        out += [("fill", ring(x, y, r, n=20), rgb, 0), ("line", ring(x, y, r, n=20), INK, 5)]
    return out


dyn(planets, 58.2)
REAR = S6 + 900
blob(ring(0, REAR, 230, n=56), 59.7, 0.6, (224, 180, 100), width=10, amp=1)
line(ring(0, REAR, 150, n=44), 60.0, 0.3, width=5, amp=0.6)
for a in (0, math.pi / 2, math.pi, -math.pi / 2):
    line([(150 * math.cos(a), REAR + 150 * math.sin(a)), (228 * math.cos(a), REAR + 228 * math.sin(a))], 60.2, 0.15,
         width=6, amp=0)
dyn(lambda t: [("thick", np.array([(0, REAR), (135 * math.cos(1.3 * t), REAR + 135 * math.sin(1.3 * t))], float), INK,
                14), ("fill", ring(0, REAR, 20, n=14), RED, 0)], 60.4)
for side in (-1, 1):  # a laurel wreath round the games dial
    stem = [(side * 290 * math.sin(a), REAR + 290 * math.cos(a)) for a in np.linspace(0.15, 2.4, 14)]
    line(stem, 61.4, 0.6, WEED, 9, amp=0.5)
    for k, (x, y) in enumerate(stem[1:]):
        turn = math.atan2(y - REAR, x) + side * 0.9
        leaf = [(x + px * math.cos(turn) - py * math.sin(turn), y + px * math.sin(turn) + py * math.cos(turn))
                for px, py in ((0, 0), (22, -13), (54, 0), (22, 13), (0, 0))]
        blob(leaf, 61.5 + k * 0.05, 0.15, (86, 160, 100), width=4, amp=0.3)
write("OLYMPIC GAMES", 0, REAR + 390, 56, 62.0, 0.7, INK, 8)


def runner(t):
    step = 11 * t
    feet = [(105 * math.sin(step + k), 80 * max(0, math.cos(step + k))) for k in (0, math.pi)]
    return stand(-560, REAR + 260 - 14 * abs(math.sin(step)), bf=feet[0], ff=feet[1], lean=0.2,
                 fh=(40 + 90 * math.sin(step + math.pi), 80), bh=(40 + 90 * math.sin(step), 80), face="smile")


person("athlete", 0.75, 61.6, runner)

# S7 (64 to 77): the 2021 rebuild at University College London
S7 = 16000
calendar(0, S7 - 720, ["2021"], 64.0)
blob([(-470, S7 - 320), (0, S7 - 500), (470, S7 - 320), (-470, S7 - 320)], 66.3, 0.5, (226, 214, 190), width=9, amp=1)
blob(box(0, S7 - 285, 450, 36), 66.6, 0.3, (236, 226, 204), width=8, amp=1)
for i, x in enumerate((-360, -180, 0, 180, 360)):
    blob(box(x, S7 - 130, 34, 120), 66.8 + i * 0.1, 0.3, (244, 236, 218), width=7, amp=1)
    for dx in (-12, 12):
        line([(x + dx, S7 - 232), (x + dx, S7 - 28)], 67.2, 0.2, GREY, 3, amp=0.5)
blob(box(0, S7 + 8, 470, 22), 66.9, 0.3, (226, 214, 190), width=8, amp=1)
write("UCL", 0, S7 - 374, 70, 67.0, 0.5, INK, 10)
CASE = S7 + 520  # the rebuilt machine: a wooden case the gears arrive in one by one
blob(box(0, CASE, 340, 320), 69.0, 0.7, WOOD, width=12, amp=1.5)
blob(box(0, CASE, 296, 276), 69.4, 0.5, (246, 234, 206), width=8, amp=1)
for x in (-318, 318):
    for y in (-298, 298):
        fill(ring(x, CASE + y, 12, n=10), 69.8, INK)
for x, y, r, teeth, speed, t0 in ((-120, -80, 140, 20, 0.6, 70.2), (108, -110, 92, 13, -0.92, 71.2),
                                  (96, 100, 128, 18, -0.66, 72.2), (-130, 150, 82, 12, 1.03, 73.0),
                                  (232, -10, 42, 8, 1.6, 73.8), (-236, 60, 40, 8, -1.6, 74.4)):
    spinner(x, CASE + y, r, teeth, speed, t0)
person("scientist", 0.9, 69.0, cheer(-560, CASE + 330, 76.1))
person("detective", 0.9, 69.3, cheer(560, CASE + 330, 76.3))

# loop: the same nine gears the video opens on
END = 19000
for row in range(3):
    for col in range(3):
        gear(col * 120 - 360, row * 120 - 240 + END, 52, 76.0)

s.CAMERA.extend([
    (15.6, 0, 3980, 0.95), (16.6, 0, 4020, 1.1), (17.6, -20, 4040, 1.9), (18.7, -20, 4045, 2.0),
    (20.4, 0, 4700, 1.0), (23.4, 0, 4760, 1.02),
    (24.7, 0, S3 - 200, 1.0), (26.2, 0, S3 - 180, 1.05), (27.2, -460, S3 - 120, 1.35), (28.4, -460, S3 - 100, 1.35),
    (29.6, 0, S3 + 110, 0.82), (31.4, 0, S3 + 100, 0.85), (32.4, 30, S3, 1.6), (34.2, 30, S3 + 10, 1.75),
    (35.6, 0, S4 - 100, 1.0), (38.6, 0, S4 - 80, 1.1), (40.0, 0, S4 + 140, 0.66), (41.8, 0, S4 + 80, 0.68),
    (43.9, 0, S4 + 30, 1.2),
    (45.6, 0, S5 - 90, 0.92), (50.6, 0, S5 - 80, 0.95), (51.6, 0, S5 - 200, 1.0), (52.6, 20, TRAIN + 40, 1.1),
    (54.0, 20, TRAIN + 40, 1.2),
    (55.4, 0, S6 + 60, 1.05), (57.6, 0, S6 + 40, 1.2), (59.0, 0, S6, 0.72), (59.8, 0, S6 + 40, 0.72),
    (61.0, 0, REAR + 40, 1.1), (61.8, -200, REAR + 80, 0.8), (63.6, 0, REAR + 170, 0.82),
    (65.0, 0, S7 - 700, 1.5), (65.9, 0, S7 - 700, 1.5), (67.0, 0, S7 - 230, 0.92), (68.6, 0, S7 - 220, 0.95),
    (70.2, 0, CASE + 90, 0.72), (73.0, 0, CASE, 1.15), (74.6, 0, CASE + 10, 1.2), (76.2, 0, CASE + 170, 0.66),
    (77.7, 0, CASE + 170, 0.68), (80.0, -240, END - 140, 3.4),
])


def raw_frame(i):
    return s.frame(float(np.interp(i / s.FPS, NEW, OLD))).tobytes()


def main():
    s.OUT.mkdir(parents=True, exist_ok=True)
    if sys.argv[1:2] == ["--stills"]:
        for t in map(float, sys.argv[2:]):
            s.png(s.OUT / f"still-{t:04.1f}.png", s.frame(t))
        return
    (s.OUT / "captions.ass").write_text(s.captions(), encoding="utf-8")
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{s.W}x{s.H}", "-r", str(s.FPS), "-i", "-", "-i", str(s.HERE / s.VOICE),
           "-vf", "ass=out/b9full/captions.ass:fontsdir=assets/fonts", "-c:v", "libx264", "-crf", "18",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-t", str(s.LENGTH), str(s.OUT / "sample.mp4")]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as ffmpeg:
        with multiprocessing.get_context("fork").Pool() as pool:  # runs on the Linux runner only
            for data in pool.imap(raw_frame, range(round(s.LENGTH * s.FPS)), chunksize=4):
                ffmpeg.stdin.write(data)
    if ffmpeg.returncode:
        sys.exit(f"ffmpeg failed: {ffmpeg.returncode}")


if __name__ == "__main__":
    main()

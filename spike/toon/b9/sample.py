"""Throwaway spike: 14 s of the antikythera script as a whiteboard stickman in one continuous take.

Everything is strokes in one world; a camera glides and zooms over it, so there is no cut.
`python spike/toon/b9/sample.py` writes out/b9/sample.mp4; `--stills 1 5 9` writes PNGs only.
"""

import json
import math
import struct
import subprocess
import sys
import zlib
from pathlib import Path

import numpy as np

sys.path.insert(0, ".")
from pipeline.visuals.shots import draw  # noqa: E402
from pipeline.visuals.shots.act import ik  # noqa: E402
from pipeline.visuals.shots.act_figure import rot  # noqa: E402

HERE = Path("spike/toon/b9")
OUT = Path("out/b9")
W, H, FPS, LENGTH = 1080, 1920, 30, 14.2
CENTRE = np.array([540.0, 820.0])
PAPER, INK, RED = (251, 252, 251), (22, 22, 24), (164, 30, 52)
BRONZE, ROCK, SEA, GREY = (214, 160, 80), (214, 208, 200), (40, 110, 160), (130, 130, 134)
rng = np.random.default_rng(7)
ITEMS = []


def wobble(points, amp=2.2):
    """Resample a polyline and shake it a little, so it looks drawn by hand."""
    pts = np.asarray(points, float)
    out = [pts[0]]
    for a, b in zip(pts[:-1], pts[1:]):
        n = max(1, int(np.linalg.norm(b - a) // 45))
        for i in range(1, n + 1):
            out.append(a + (b - a) * i / n + (rng.normal(0, amp, 2) if i < n else 0))
    return np.array(out)


def line(points, t0, dur=0.3, rgb=INK, width=8, until=99, move=None, amp=2.2):
    ITEMS.append(("line", wobble(points, amp), rgb, width, t0, dur, until, move))


def fill(points, t0, rgb, until=99, move=None):
    ITEMS.append(("fill", np.asarray(points, float), rgb, 0, t0, 0, until, move))


def ring(cx, cy, rx, ry=None, n=22, start=-1.6):
    a = np.linspace(start, start + 2 * math.pi, n)
    return np.c_[cx + rx * np.cos(a), cy + (ry or rx) * np.sin(a)]


def blob(points, t0, dur, rgb, **kw):
    """A filled shape with an inked edge."""
    fill(points, t0 + dur * 0.6, rgb, kw.get("until", 99), kw.get("move"))
    line(points, t0, dur, **kw)


GLYPHS = {  # strokes on a 4 wide, 6 high grid
    "0": [[(1, 0), (3, 0), (4, 1.5), (4, 4.5), (3, 6), (1, 6), (0, 4.5), (0, 1.5), (1, 0)]],
    "1": [[(1, 1.2), (2.2, 0), (2.2, 6)]],
    "2": [[(0.2, 1.4), (1.4, 0), (3, 0), (4, 1.4), (3.4, 2.8), (0, 6), (4, 6)]],
    "4": [[(3, 6), (3, 0), (0, 4), (4, 4)]],
    "3": [[(0, 0.6), (2, 0), (4, 1.2), (1.6, 2.9), (4, 4.5), (2, 6), (0, 5.4)]],
    "5": [[(3.8, 0), (0.4, 0), (0.2, 2.7), (2.4, 2.3), (4, 4), (2.2, 6), (0, 5.3)]],
    "6": [[(3.4, 0), (1, 2), (0, 4.2), (1.6, 6), (3.6, 5.2), (3.7, 3.4), (2, 2.8), (0.4, 3.6)]],
    "9": [[(3.8, 2.4), (2, 3.2), (0.4, 2.2), (0.6, 0.6), (2.4, 0), (3.8, 1), (3.8, 3), (2, 6)]],
    "A": [[(0, 6), (2, 0), (4, 6)], [(0.8, 3.8), (3.2, 3.8)]],
    "B": [[(0, 6), (0, 0), (3, 0.6), (2.8, 2.6), (0, 3), (3.4, 3.4), (3.6, 5.4), (0, 6)]],
    "C": [[(4, 0.8), (2.4, 0), (0.6, 1), (0, 3), (0.6, 5), (2.4, 6), (4, 5.2)]],
    "E": [[(3.8, 0), (0, 0), (0, 6), (3.8, 6)], [(0, 3), (2.8, 3)]],
    "G": [[(4, 0.8), (2.4, 0), (0.6, 1), (0, 3), (0.6, 5), (2.4, 6), (4, 5), (4, 3.4), (2.4, 3.4)]],
    "H": [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    "I": [[(2, 0), (2, 6)]],
    "K": [[(0, 0), (0, 6)], [(4, 0), (0, 3.4), (4, 6)]],
    "N": [[(0, 6), (0, 0), (4, 6), (4, 0)]],
    "R": [[(0, 6), (0, 0), (3, 0.3), (3.8, 1.6), (3, 3), (0, 3.2), (4, 6)]],
    "T": [[(0, 0), (4, 0)], [(2, 0), (2, 6)]],
    "Y": [[(0, 0), (2, 3), (4, 0)], [(2, 3), (2, 6)]],
}


def letters(text, cx, cy, size):
    """The strokes of `text` centred on (cx, cy), `size` high: (letter index, points)."""
    u = size / 6
    x = cx - (len(text) * 5.4 - 1.4) * u / 2
    for i, ch in enumerate(text):
        for part in GLYPHS.get(ch, []):
            yield i, np.array([(x + px * u, cy - size / 2 + py * u) for px, py in part], float)
        x += 5.4 * u


def dyn(build, t0, until=99):
    """A drawing that changes shape: build(t) returns (kind, points, rgb, width) each frame."""
    ITEMS.append(("dyn", build, None, 0, t0, 0, until, None))


def calendar(cx, cy, pages, t0, land, until=99):
    """A tear-off calendar that flips through `pages` (lines of text) and stops on the last at `land`."""
    w, h = 150, 140
    sheet = np.array([(cx - w, cy - h), (cx + w, cy - h), (cx + w, cy + h), (cx - w, cy + h), (cx - w, cy - h)], float)
    head = np.array([(cx - w, cy - h), (cx + w, cy - h), (cx + w, cy - h + 62), (cx - w, cy - h + 62),
                     (cx - w, cy - h)], float)
    step = (land - t0 - 0.2) / (len(pages) - 1)

    def page(lines, drop=0.0, slide=0.0):
        move = np.array([slide, drop])
        out = [("fill", sheet + move, (255, 255, 255), 0), ("fill", head + move, RED, 0),
               ("line", sheet + move, INK, 8), ("line", head + move, INK, 8)]
        size = 92 if len(lines) == 1 else 80
        top = cy + 30 - (len(lines) - 1) * 48
        for row, text in enumerate(lines):
            out += [("line", pts + move, INK, 10) for _, pts in letters(text, cx, top + row * 96, size)]
        return out

    def build(t):
        at = max(0.0, t - t0 - 0.2) / step
        i = min(int(at), len(pages) - 1)
        out = page(pages[i])
        since = (at - i) * step
        if 0 < i and t < land + 0.25 and since < 0.22:  # the torn page falls away
            out += page(pages[i - 1], 900 * since * since + 260 * since, 500 * since)
        for x in (cx - 70, cx + 70):
            out.append(("line", np.array([(x, cy - h - 26), (x, cy - h + 22)], float), INK, 11))
        return out

    dyn(build, t0, until)


def globe(cx, cy, r, t0, land):
    """An inked globe that turns from the Atlantic to Antikythera by `land`, with Greece in red."""
    world = json.loads(Path("assets/geo/world.json").read_text(encoding="utf-8"))["countries"]
    shapes = [(c["name"] == "Greece", np.radians(np.array(ring, float).reshape(-1, 2) / 10))
              for c in world for ring in c["rings"] if len(ring) >= 8]
    rim = ring(cx, cy, r, n=64)

    def build(t):
        u = min(max((t - t0) / (land - t0), 0), 1)
        u = u * u * (3 - 2 * u)
        lon0, lat0 = math.radians(-70 + u * 93.3), math.radians(5 + u * 30.9)
        out = [("fill", rim, (232, 242, 248), 0)]
        for greece, shape in shapes:
            lon, lat = shape[:, 0] - lon0, shape[:, 1]
            facing = np.sin(lat0) * np.sin(lat) + np.cos(lat0) * np.cos(lat) * np.cos(lon)
            if not (facing > 0).any():
                continue
            x = np.cos(lat) * np.sin(lon)
            y = np.cos(lat0) * np.sin(lat) - np.sin(lat0) * np.cos(lat) * np.cos(lon)
            hidden = facing <= 0
            norm = np.where(hidden, np.maximum(np.hypot(x, y), 1e-6), 1)  # hidden points sit on the rim
            pts = np.c_[cx + r * x / norm, cy - r * y / norm]
            out.append(("fill", pts, (222, 110, 110) if greece else (240, 236, 224), 0))
            if not hidden.any():
                out.append(("line", np.vstack([pts, pts[:1]]), INK, 2.4))
        out.append(("line", rim, INK, 9))
        return out

    dyn(build, t0)


def write(text, cx, cy, size, t0, dur, rgb=INK, width=8, until=99):
    """Hand-letter `text` centred on (cx, cy), `size` high, one letter after another."""
    each = dur / len(text)
    for i, pts in letters(text, cx, cy, size):
        line(pts, t0 + i * each, each, rgb, width, until, amp=1.2)


SKIN, WHITE = (255, 236, 214), (255, 255, 255)
LOOKS = {  # coat, sleeves, trousers, shoes, hat
    "detective": ((168, 158, 176), (168, 158, 176), (92, 84, 116), (176, 112, 40), "fedora"),
    "sailor": (WHITE, (52, 96, 150), (52, 96, 150), (40, 40, 46), "cap"),
    "diver": ((206, 160, 84), (206, 160, 84), (176, 130, 62), (70, 70, 80), "helmet"),
}


def ease(t, a, b):
    u = min(max((t - a) / (b - a), 0), 1)
    return u * u * (3 - 2 * u)


def mix(a, b, u):
    return (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)


def person(look, s, t0, pose, until=99):
    """The earlier cartoon figure (coat, face, hat), jointed and posed afresh every frame.

    `pose(t)` returns x, ground, lean, spin, bf, ff (feet as x, lift), bh, fh (hands from the
    shoulders) and face ("calm", "smile", "shock")."""
    coat, sleeve, pants, shoe, hat = LOOKS[look]

    def build(t):
        q = pose(t)
        hip = q.get("hip", 242)
        base = (q["x"], q["ground"] - hip * s)

        def at(x, y):  # figure px from the hip to world, turned by `spin`
            rx, ry = rot((x, y), q.get("spin", 0))
            return (base[0] + rx * s, base[1] + ry * s)

        def lean(x, y):
            return at(*rot((x, y), q.get("lean", 0)))

        out = []

        def poly(pts, rgb, edge=9):
            ring_ = np.array([*pts, pts[0]], float)
            out.append(("fill", ring_, rgb, 0))
            out.append(("thick", ring_, INK, edge * s))

        def limb(pts, width, rgb):
            out.append(("thick", np.array(pts, float), INK, (width + 16) * s))
            out.append(("thick", np.array(pts, float), rgb, width * s))

        def circle(c, r, rgb, edge=9):
            poly([(c[0] + r * s * math.cos(a), c[1] + r * s * math.sin(a))
                  for a in np.linspace(0, 2 * math.pi, 28)[:-1]], rgb, edge)

        def arm(sx, hand):
            shoulder = rot((sx, -160), q.get("lean", 0))
            elbow, end = ik(shoulder, (shoulder[0] + hand[0], shoulder[1] + hand[1]), 105, 100, bend=1)
            limb([at(*shoulder), at(*elbow), at(*end)], 24, sleeve)
            circle(at(*end), 16, SKIN, 8)

        arm(-26, q["bh"])
        for side, (fx, lift) in ((-1, q["bf"]), (1, q["ff"])):
            root = (side * 16, 0)
            knee, foot = ik(root, (root[0] + fx, hip - 16 - lift), 125, 125, bend=-1)
            limb([at(*root), at(*knee), at(*foot)], 30, pants)
            poly([at(foot[0] + dx, foot[1] + dy) for dx, dy in ((-14, -10), (14, -8), (40, 8), (40, 18), (-16, 18))],
                 shoe, 7)
        poly([lean(*v) for v in ((-44, -174), (44, -174), (58, -40), (66, 40), (-66, 40), (-58, -40))], coat)
        if look == "sailor":
            for y in (-120, -60, 0):
                out.append(("thick", np.array([lean(-48, y), lean(48, y)], float), sleeve, 18 * s))
        if look == "detective":
            out.append(("thick", np.array([lean(-60, -6), lean(60, -6)], float), (176, 112, 40), 20 * s))
            out.append(("thick", np.array([lean(0, -170), lean(0, 36)], float), INK, 7 * s))
        head = lean(0, -238)
        circle(head, 66, SKIN, 12)
        blink = (t + q["x"] / 97) % 2.7 < 0.12
        face = q.get("face", "calm")
        for dx in (-4, 34):
            eye = lean(dx, -246)
            if blink:
                out.append(("thick", np.array([lean(dx - 10, -246), lean(dx + 10, -246)], float), INK, 8 * s))
            elif face == "shock":
                circle(eye, 17, WHITE, 7)
                circle(eye, 6, INK, 2)
            else:
                circle(eye, 8, INK, 2)
            high = -288 if face == "shock" else -270
            out.append(("thick", np.array([lean(dx - 13, high + 2), lean(dx + 13, high - 2)], float), INK, 8 * s))
        if face == "shock":
            circle(lean(16, -212), 12, INK, 2)
        else:
            curve = 16 if face == "smile" else 5
            out.append(("thick", np.array([lean(-2, -216), lean(16, -216 + curve), lean(36, -218)], float), INK,
                        8 * s))
        if hat == "fedora":
            poly([lean(*v) for v in ((-48, -296), (-44, -348), (-16, -360), (20, -360), (44, -348), (48, -296))],
                 (176, 112, 40))
            poly([lean(*v) for v in ((-92, -284), (-52, -302), (52, -302), (92, -284), (52, -276), (-52, -276))],
                 (176, 112, 40))
        elif hat == "cap":
            poly([lean(*v) for v in ((-60, -282), (-56, -318), (0, -334), (56, -318), (60, -282))], WHITE)
            poly([lean(*v) for v in ((-66, -280), (66, -280), (64, -296), (-64, -296))], sleeve)
        else:  # diver's helmet: a brass ring and collar round the face
            ring_ = [(head[0] + 98 * s * math.cos(a), head[1] + 98 * s * math.sin(a))
                     for a in np.linspace(0, 2 * math.pi, 40)]
            out.append(("thick", np.array(ring_, float), INK, 30 * s))
            out.append(("thick", np.array(ring_, float), (206, 160, 84), 18 * s))
            poly([lean(*v) for v in ((-70, -168), (70, -168), (84, -130), (-84, -130))], (206, 160, 84))
        arm(26, q["fh"])
        return out

    dyn(build, t0, until)


def stand(x, ground, **more):
    return {"x": x, "ground": ground, "bf": (-30, 0), "ff": (30, 0), "bh": (-24, 185), "fh": (24, 185), **more}


def investigator(t):
    """Walks in, points at the gears, then jumps back as the rock closes over them."""
    walk = 1 - ease(t, 2.2, 2.45)
    x = -560 + 330 * ease(t, 1.3, 2.4)
    step = 11 * t
    feet = [(70 * math.sin(step + k) * walk + side * 30 * (1 - walk), 44 * max(0, math.cos(step + k)) * walk)
            for k, side in ((math.pi, -1), (0, 1))]
    point = ease(t, 2.35, 2.65)
    scare = ease(t, 3.15, 3.35)
    hop = 70 * math.sin(math.pi * ease(t, 3.15, 3.65))
    fh = mix(mix((55 * math.sin(step + math.pi) * walk + 24, 182), (185, -90), point), (90, -185), scare)
    bh = mix((55 * math.sin(step) * walk - 24, 182), (-95, -180), scare)
    return {"x": x, "ground": 600 - hop, "bf": feet[0], "ff": feet[1], "fh": fh, "bh": bh,
            "lean": -0.22 * scare + 0.06 * walk, "face": "shock" if scare else "smile"}


def waver(t):
    wave_ = 45 * math.sin(9 * t)
    return stand(-420, 1440 + 6 * math.sin(2.2 * t), fh=(115 + wave_, -120), face="smile")


def diver(x, y, speed, start, aim=None):
    """Kicks and strokes while sinking; with `aim`, stops and points."""

    def pose(t):
        kick = 8 * t + start
        down = min(max(t - start, 0), 3.0) * speed
        stop = ease(t, *aim) if aim else 0
        swim = 1 - stop
        feet = [(side * 20 + 55 * math.sin(kick + k) * swim, 40 + 40 * math.cos(kick + k) * swim)
                for k, side in ((0, -1), (math.pi, 1))]
        stroke_ = math.sin(kick / 2)
        fh = mix((120 + 60 * stroke_, -40 - 110 * abs(stroke_)), (190, 60), stop)
        bh = (-120 - 60 * stroke_, -40 - 110 * abs(stroke_))
        return {"x": x + 18 * math.sin(2.2 * t + start), "ground": y + down, "bf": feet[0], "ff": feet[1],
                "fh": fh, "bh": bh, "spin": 0.35 * math.sin(1.6 * t + start) * swim + 0.15, "hip": 160}

    return pose


def gears():
    spots = [(c * 120 - 360, r * 120 - 240) for r in range(5) for c in range(7)]
    for i, (x, y) in enumerate(spots):
        t0 = -1.0 if i in (0, 1, 2, 7, 8, 9, 14, 15, 16) else 0.2 + i * 0.03
        teeth = []
        for k in range(10):
            for da, rad in ((0.0, 52), (0.22, 52), (0.34, 40), (0.52, 40)):
                a = 2 * math.pi * (k + da / 0.63) / 10 if da < 0.6 else 0
                teeth.append((x + rad * math.cos(a), y + rad * math.sin(a)))
        teeth.append(teeth[0])
        fill(teeth, t0 + 0.2, BRONZE)
        line(teeth, t0, 0.3, width=5, amp=0.4)
        fill(ring(x, y, 17, n=14), t0 + 0.2, PAPER)
        line(ring(x, y, 17, n=14), t0 + 0.2, 0.1, width=5, amp=0.4)


# 1. thirty-five gears, a man pointing up at them
# 2. the rock closes around them (its fill goes first, so it sits behind)
rock = [(-520, -520), (-200, -660), (180, -610), (500, -450), (590, -80), (540, 300), (610, 560), (240, 660),
        (-150, 640), (-520, 590), (-580, 250), (-500, -90), (-520, -520)]
fill(rock, 3.5, ROCK)
line(rock, 2.75, 0.9, width=13, amp=9)
for crack in ([(-520, -200), (-430, -150), (-460, -60)], [(400, -480), (380, -380), (440, -330)],
              [(560, 330), (460, 340), (430, 420)]):
    line(crack, 3.55, 0.2, width=6)
gears()
# poses change by swapping figures, never by moving a mouth
write("35", 0, -420, 190, 0.9, 0.6, RED, 14)
person("detective", 0.48, 1.3, investigator)

# the trail from the rock down to the sea, drawn as the camera travels
for i in range(7):
    line([(0, 720 + i * 105), (0, 775 + i * 105)], 4.7 + i * 0.09, 0.1, GREY, 8, amp=1)

# 3. 1901, divers, the wreck
water = [(x, 1500 + 16 * math.sin(x / 55)) for x in range(-1000, 341, 30)]
line(water, 4.9, 0.9, SEA, 9, amp=0.5)
blob([(-520, 1440), (-180, 1440), (-240, 1520), (-460, 1520), (-520, 1440)], 5.0, 0.4, (232, 222, 205))
person("sailor", 0.5, 5.2, waver)
calendar(60, 1210, [["1990"], ["1960"], ["1930"], ["1901"]], 4.9, 6.1, until=8.3)


def sink(speed, start):
    return lambda t: (18 * math.sin(2.2 * t + start), min(max(t - start, 0), 3.0) * speed)


person("diver", 0.6, 6.0, diver(-290, 1900, 110, 6.0), until=8.8)
person("diver", 0.6, 6.3, diver(270, 1800, 150, 6.3), until=8.8)
for i, (bx, by) in enumerate([(-260, 1700), (-230, 1640), (330, 1620), (350, 1560), (300, 1520)]):
    line(ring(bx, by, 14 + i % 3 * 6), 6.6 + i * 0.15, 0.2, SEA, 6, until=8.8, move=sink(-55, 6.6 + i * 0.15),
         amp=0.5)

# 4. the globe turns to Greece, and the camera dives into it
GX, GY = 650, 1380
globe(GX, GY, 330, 7.6, 8.8)
line([(GX - 9, GY - 9), (GX + 9, GY + 9)], 9.0, 0.15, RED, 3.4, amp=0)
line([(GX + 9, GY - 9), (GX - 9, GY + 9)], 9.15, 0.15, RED, 3.4, amp=0)
for text, dy, size, rgb, t0 in (("ANTIKYTHERA", 34, 14, INK, 9.0), ("GREECE", -52, 17, RED, 9.4)):
    half, top = len(text) * 5.4 * size / 12 + 5, GY + dy - size / 2 - 5
    plate = [(GX - half, top), (GX + half, top), (GX + half, top + size + 10), (GX - half, top + size + 10),
             (GX - half, top)]
    fill(plate, t0, (255, 255, 255))
    line(plate, t0, 0.2, width=2, amp=0.6)
    write(text, GX, GY + dy, size, t0, 0.7, rgb, 2.6)

# 3 and 5. the wreck on the seabed, with the rock in it
bed = [(x, 2640 + 22 * math.sin(x / 130)) for x in range(-800, 801, 60)]
line(bed, 6.4, 0.8)
hull = [(-340, 2460), (-280, 2600), (-90, 2650), (200, 2620), (330, 2520), (360, 2420), (210, 2480),
        (60, 2455), (-10, 2530), (-90, 2470), (-200, 2500), (-340, 2460)]
blob(hull, 6.8, 0.9, (203, 172, 132))
for plank in ([(-290, 2540), (-120, 2560)], [(60, 2560), (280, 2530)], [(-240, 2590), (90, 2600)]):
    line(plank, 7.5, 0.2, width=5)
line([(-90, 2470), (-200, 2230)], 7.6, 0.25, width=12)
line([(-175, 2275), (-60, 2250), (-105, 2350), (-165, 2320)], 7.8, 0.3, width=6)
lump = [(70, 2600), (95, 2535), (165, 2515), (225, 2550), (235, 2610), (150, 2635), (70, 2600)]
blob(lump, 11.0, 0.4, ROCK)
line(ring(152, 2575, 24), 11.5, 0.3, (150, 100, 40), 7)
for fx, fy, d in ((-430, 2330, 1), (390, 2260, -1)):
    swim = lambda t, d=d: (d * 40 * (t - 11.0), 12 * math.sin(3 * t))
    line([(fx - d * 60, fy - 28), (fx - d * 30, fy), (fx - d * 60, fy + 28), (fx - d * 60, fy - 28)], 10.9, 0.2,
         SEA, 6, move=swim)
    line(ring(fx + d * 12, fy, 44, 24), 10.9, 0.25, SEA, 6, move=swim)

person("diver", 0.55, 10.4, diver(-340, 2150, 90, 10.4, aim=(12.0, 12.6)))

# 5. the date
calendar(0, 2900, [["1", "BC"], ["20", "BC"], ["40", "BC"], ["60", "BC"]], 11.2, 12.7)

CAMERA = [  # time, centre x, centre y, zoom
    (0.0, -240, -140, 3.4), (1.8, 0, -20, 1.14), (2.7, 0, -20, 1.1), (3.8, 0, -10, 0.82),
    (4.6, 0, 20, 0.8), (6.3, -40, 1850, 0.66), (7.8, -20, 2000, 0.68), (8.7, 650, 1380, 1.3), (9.6, 650, 1380, 5.4),
    (10.4, 650, 1383, 5.7), (11.9, 0, 2560, 1.1), (14.2, 20, 2700, 1.2),
]


def camera(t):
    """Centre and zoom at t: eased between keys, zoom in log space, so it never jumps."""
    if t >= CAMERA[-1][0]:
        return np.array(CAMERA[-1][1:3], float), CAMERA[-1][3]
    i = next(i for i in range(len(CAMERA) - 1) if t < CAMERA[i + 1][0])
    (t0, x0, y0, z0), (t1, x1, y1, z1) = CAMERA[i], CAMERA[i + 1]
    u = (t - t0) / (t1 - t0)
    u = u * u * (3 - 2 * u)
    zoom = z0 * (z1 / z0) ** u
    return np.array([x0 + (x1 - x0) * u, y0 + (y1 - y0) * u]), zoom


def cut(points, share):
    """The first `share` of a polyline by length."""
    if share >= 1:
        return points
    lengths = np.linalg.norm(np.diff(points, axis=0), axis=1)
    want = lengths.sum() * share
    total = np.r_[0, np.cumsum(lengths)]
    i = int(np.searchsorted(total, want, "right")) - 1
    end = points[i] + (points[i + 1] - points[i]) * (want - total[i]) / max(lengths[i], 1e-6)
    return np.vstack([points[: i + 1], end])


def paint(layer, kind, pts, rgb, width, share, at, zoom):
    pts = (pts - at) * zoom + CENTRE
    lo, hi = pts.min(0), pts.max(0)
    if hi[0] < -20 or hi[1] < -20 or lo[0] > W + 20 or lo[1] > H + 20:
        return
    if kind == "fill":
        draw.polygon(layer, [pts], rgb)
        return
    pts = cut(pts, share)
    thick = float(width * zoom) if kind == "thick" else float(np.clip(width * zoom, 1.6, width * 2.2))
    for a, b in zip(pts[:-1], pts[1:]):
        if (np.maximum(a, b) > -20).all() and min(a[0], b[0]) < W + 20 and min(a[1], b[1]) < H + 20:
            draw.stroke(layer, [tuple(a), tuple(b)], thick, rgb)


def frame(t):
    layer = np.zeros((H, W, 4), np.float32)
    layer[...] = (*PAPER, 255)
    at, zoom = camera(t)
    for kind, points, rgb, width, t0, dur, until, move in ITEMS:
        if not t0 <= t < until:
            continue
        if kind == "dyn":
            for part, pts, ink, thick in points(t):
                paint(layer, part, pts, ink, thick, 1, at, zoom)
            continue
        pts = points + move(t) if move else points
        paint(layer, kind, pts, rgb, width, (t - t0) / dur if dur else 1, at, zoom)
    return np.clip(layer[..., :3] + 0.5, 0, 255).astype(np.uint8)


def png(path, rgb):
    raw = b"".join(b"\x00" + row.tobytes() for row in rgb)

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    head = struct.pack(">IIBBBBB", rgb.shape[1], rgb.shape[0], 8, 2, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def captions():
    """One grey line at a time, broken at sentence ends and every five words."""
    words = json.loads((HERE / "timings.json").read_text(encoding="utf-8"))
    chunks, now = [], []
    for w in words:
        now.append(w)
        if w["word"][-1] in ".?!," or len(now) == 5:
            chunks.append(now)
            now = []
    chunks += [now] if now else []

    def stamp(s):
        return f"0:00:{s:05.2f}"

    head = ("[Script Info]\nPlayResX: 1080\nPlayResY: 1920\n\n[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, Bold, Alignment, BorderStyle, Outline, Shadow\n"
            "Style: D,Montserrat,64,&H00555555,0,5,1,0,0\n\n[Events]\nFormat: Layer, Start, End, Style, Text\n")
    events = []
    for i, c in enumerate(chunks):
        end = chunks[i + 1][0]["start"] if i + 1 < len(chunks) else LENGTH
        text = " ".join(w["word"] for w in c)
        events.append(f"Dialogue: 0,{stamp(c[0]['start'])},{stamp(end)},D,{{\\pos(540,1500)}}{text}")
    return head + "\n".join(events) + "\n"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if sys.argv[1:2] == ["--stills"]:
        for t in map(float, sys.argv[2:]):
            png(OUT / f"still-{t:04.1f}.png", frame(t))
        return
    (OUT / "captions.ass").write_text(captions(), encoding="utf-8")
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", str(HERE / "voice.wav"),
           "-vf", "ass=out/b9/captions.ass:fontsdir=assets/fonts", "-c:v", "libx264", "-crf", "18",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-t", str(LENGTH), str(OUT / "sample.mp4")]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as ffmpeg:
        for i in range(round(LENGTH * FPS)):
            ffmpeg.stdin.write(frame(i / FPS).tobytes())
    if ffmpeg.returncode:
        sys.exit(f"ffmpeg failed: {ffmpeg.returncode}")


if __name__ == "__main__":
    main()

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


def write(text, cx, cy, size, t0, dur, rgb=INK, width=8, until=99):
    """Hand-letter `text` centred on (cx, cy), `size` high, one letter after another."""
    u = size / 6
    x = cx - (len(text) * 5.4 - 1.4) * u / 2
    each = dur / len(text)
    for i, ch in enumerate(text):
        for part in GLYPHS.get(ch, []):
            line([(x + px * u, cy - size / 2 + py * u) for px, py in part], t0 + i * each, each, rgb, width, until,
                 amp=1.2)
        x += 5.4 * u


def man(x, ground, t0, arms, legs, s=1.0, until=99, move=None, face="calm", helmet=False):
    """A stickman `230 * s` high standing on `ground`. arms and legs: two polylines each, relative
    to the shoulder and the hip."""
    neck = np.array([x, ground - 150 * s])
    hip = np.array([x, ground - 70 * s])
    head = np.array([x, ground - 208 * s])
    kw = {"until": until, "move": move}
    blob(ring(head[0], head[1], 56 * s, 58 * s), t0, 0.25, (255, 255, 255), **kw)
    for dx in (-19, 19):
        line([head + (dx * s, -10 * s), head + (dx * s, 2 * s)], t0 + 0.25, 0.05, width=11 * s, amp=0, **kw)
    mouth = {"calm": [(-14, 26), (14, 24)], "smile": [(-18, 20), (0, 30), (18, 20)], "o": None}[face]
    if mouth:
        line([head + (mx * s, my * s) for mx, my in mouth], t0 + 0.3, 0.05, width=6, amp=0, **kw)
    else:
        line(ring(head[0], head[1] + 26 * s, 10 * s), t0 + 0.3, 0.05, width=6, amp=0, **kw)
    line([neck, hip], t0 + 0.3, 0.12, **kw)
    for arm in arms:
        line([neck + (0, 12 * s)] + [neck + (ax * s, ay * s) for ax, ay in arm], t0 + 0.4, 0.15, **kw)
    for leg in legs:
        line([hip] + [hip + (lx * s, ly * s) for lx, ly in leg], t0 + 0.5, 0.15, **kw)
    if helmet:
        line(ring(head[0], head[1], 82 * s), t0 + 0.55, 0.2, SEA, 9, **kw)


STAND = [[(-20, 40), (-30, 70)], [(20, 40), (30, 70)]]
SWIM = [[(-50, 30), (-95, 5)], [(55, 25), (100, 55)]]
KICK = [[(-25, 45), (-65, 70)], [(30, 40), (25, 85)]]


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
man(-200, 580, 0.5, [[(-35, 35), (-40, 75)], [(60, -10), (105, -65)]], STAND, 1.05, until=3.2, face="smile")
man(-200, 580, 3.2, [[(-55, -5), (-70, -55)], [(55, -5), (70, -55)]], STAND, 1.05, face="o")

# the trail from the rock down to the sea, drawn as the camera travels
for i in range(7):
    line([(0, 720 + i * 105), (0, 775 + i * 105)], 4.7 + i * 0.09, 0.1, GREY, 8, amp=1)

# 3. 1901, divers, the wreck
water = [(x, 1500 + 16 * math.sin(x / 55)) for x in range(-1000, 341, 30)]
line(water, 4.9, 0.9, SEA, 9, amp=0.5)
line([(x, 1500 + 16 * math.sin(x / 55)) for x in range(860, 1301, 30)], 5.4, 0.5, SEA, 9, amp=0.5)
blob([(-520, 1440), (-180, 1440), (-240, 1520), (-460, 1520), (-520, 1440)], 5.0, 0.4, (232, 222, 205))
man(-420, 1440, 5.2, [[(30, 25), (70, 20)], [(40, 45), (85, 45)]], STAND, 0.7, face="o")
write("1901", 60, 1250, 150, 5.0, 0.9, width=12, until=8.6)


def sink(speed, start):
    return lambda t: (18 * math.sin(2.2 * t + start), min(max(t - start, 0), 3.0) * speed)


man(-310, 1900, 6.0, SWIM, KICK, 1.1, move=sink(110, 6.0), helmet=True, until=8.8)
man(260, 1800, 6.3, [[(-45, -20), (-90, -40)], [(50, 40), (80, 85)]], KICK, 1.1, move=sink(150, 6.3), helmet=True, until=8.8)
for i, (bx, by) in enumerate([(-260, 1700), (-230, 1640), (330, 1620), (350, 1560), (300, 1520)]):
    line(ring(bx, by, 14 + i % 3 * 6), 6.6 + i * 0.15, 0.2, SEA, 6, until=8.8, move=sink(-55, 6.6 + i * 0.15),
         amp=0.5)

# 4. the island
island = [(380, 1500), (450, 1420), (540, 1385), (610, 1405), (700, 1370), (780, 1440), (840, 1500), (380, 1500)]
blob(island, 7.9, 0.6, (228, 214, 170))
line([(690, 1372), (680, 1300), (700, 1245)], 8.3, 0.2)
for leaf in ([(700, 1245), (640, 1225), (605, 1265)], [(700, 1245), (760, 1215), (800, 1260)],
             [(700, 1245), (700, 1185), (660, 1165)]):
    line(leaf, 8.45, 0.15, (60, 130, 70), 9)
line([(500, 1432), (560, 1492)], 9.0, 0.15, RED, 14)
line([(560, 1432), (500, 1492)], 9.15, 0.15, RED, 14)
write("ANTIKYTHERA", 580, 1600, 62, 8.9, 0.9, width=8)
write("GREECE", 580, 1700, 48, 9.5, 0.4, GREY, 6)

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

man(-340, 2280, 10.6, [[(-45, -20), (-85, -35)], [(45, 25), (90, 65)]], KICK, 0.85, helmet=True,
    move=lambda t: (0, 10 * math.sin(2.5 * t)))

# 5. the date ruler
line([(-280, 2780), (280, 2780)], 11.6, 0.4, width=9)
for x in range(-280, 281, 56):
    line([(x, 2780), (x, 2808)], 11.8, 0.2, width=6)
blob([(-25, 2720), (25, 2720), (0, 2775), (-25, 2720)], 12.2, 0.25, RED)
write("60 BC", 0, 2890, 100, 12.3, 0.8, RED, 11)

CAMERA = [  # time, centre x, centre y, zoom
    (0.0, -240, -140, 3.4), (1.8, 0, -20, 1.14), (2.7, 0, -20, 1.1), (3.8, 0, -10, 0.82),
    (4.6, 0, 20, 0.8), (6.3, -40, 1850, 0.66), (7.8, -20, 2000, 0.68), (9.3, 580, 1500, 1.3),
    (10.4, 585, 1510, 1.36), (11.9, 0, 2560, 1.1), (14.2, 20, 2640, 1.3),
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


def frame(t):
    layer = np.zeros((H, W, 4), np.float32)
    layer[...] = (*PAPER, 255)
    at, zoom = camera(t)
    for kind, points, rgb, width, t0, dur, until, move in ITEMS:
        if not t0 <= t < until:
            continue
        pts = points + move(t) if move else points
        pts = (pts - at) * zoom + CENTRE
        lo, hi = pts.min(0), pts.max(0)
        if hi[0] < -20 or hi[1] < -20 or lo[0] > W + 20 or lo[1] > H + 20:
            continue
        if kind == "fill":
            draw.polygon(layer, [pts], rgb)
            continue
        pts = cut(pts, (t - t0) / dur if dur else 1)
        thick = float(np.clip(width * zoom, 2.5, width * 2.2))
        for a, b in zip(pts[:-1], pts[1:]):
            draw.stroke(layer, [tuple(a), tuple(b)], thick, rgb)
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
            "Style: D,Montserrat,56,&H00555555,0,5,1,0,0\n\n[Events]\nFormat: Layer, Start, End, Style, Text\n")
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

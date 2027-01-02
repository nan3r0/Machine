"""What hangs in the band above the free boxes, shared by the outdoor sets, and the sky set itself: a sun
with turning rays, clouds drifting to and fro, birds, a balloon and a kite."""

import math
from dataclasses import replace

import numpy as np

from pipeline.visuals.board.scenery import kit
from pipeline.visuals.board.scenery.kit import EDGE, INK, Plan, Sketch, Spot, pal, rect, ring, swing
from pipeline.visuals.board.types import Rgb

CLOUD = [(-60, 0), (-72, -20), (-46, -40), (-18, -56), (12, -48), (32, -62), (62, -42), (76, -20), (68, 0)]


def sun(sk: Sketch, p: Plan, depth: int, at: float = 0.82) -> None:
    x, y = p.box[0] + at * (p.box[2] - p.box[0]), p.band[0] + 120
    sk.blob(depth, ring(x, y, 52, n=20), pal("brass"), 6, 0)
    turn = 0.4 * sk.t
    angles = [turn + k * math.pi / 6 for k in range(12)]
    rays = [np.array([(x + 70 * math.cos(a), y + 70 * math.sin(a)),
                      (x + 98 * math.cos(a), y + 98 * math.sin(a))]) for a in angles]
    sk.lines(depth, rays, pal("brass"), 9)


def clouds(sk: Sketch, p: Plan, depth: int, count: int, rgb: Rgb | None = None) -> None:
    """`count` clouds drifting to and fro across the band, each in a lane of its own."""
    top, bottom = p.band
    size = min(1.2, (bottom - top) / 400)
    for j in range(count):
        x, _ = swing(sk.t, p.box[0] + EDGE + 80 * size, p.box[2] - EDGE - 80 * size, 46 + 11 * (j % 4),
                     2.1 * j + sk.seed)
        y = top + (0.3 + 0.28 * (j % 3)) * (bottom - top)
        sk.blob(depth, np.asarray(CLOUD) * size + (x, y), rgb or pal("white"), 5, 0)


def birds(sk: Sketch, p: Plan, depth: int, count: int) -> None:
    top, bottom = p.band
    for j in range(count):
        x, _ = swing(sk.t, p.box[0] + EDGE + 40, p.box[2] - EDGE - 40, 17 + 4 * (j % 3), 1.3 * j + sk.seed)
        y = top + (0.45 + 0.17 * (j % 3)) * (bottom - top)
        flap = 10 * math.sin(8 * sk.t + j)
        sk.line(depth, np.array([(x - 22, y - flap), (x, y), (x + 22, y - flap)]), INK, 5, 0)


def balloon(sp: Spot) -> None:
    """A hot-air balloon that rises and sinks a little."""
    sp = replace(sp, y=sp.y + 16 * math.sin(1.3 * sp.sk.t + sp.x))
    sp.line(2, [(-28, -222), (-22, -170)], INK, 3, 0)
    sp.line(2, [(28, -222), (22, -170)], INK, 3, 0)
    sp.blob(2, rect(-24, -170, 24, -140), pal("wood"), 5, 0.5)
    sp.blob(2, ring(0, -330, 78, 108, 18), pal("clay"), 6, 0.5)
    stripe = [(0, -438), (34, -420), (46, -330), (28, -228), (0, -222), (-28, -228), (-46, -330), (-34, -420)]
    sp.blob(2, stripe, pal("sail"), 4, 0.5)
    sp.line(2, [(-60, -300), (0, -290), (60, -300)], INK, 4, 0.5)


def kite(sp: Spot) -> None:
    """A kite whose tail wiggles."""
    t = sp.sk.t
    tilt = 0.12 * math.sin(1.7 * t)
    body = kit.rot([(0, -70), (46, -20), (0, 70), (-46, -20)], tilt) + (0, -300)
    sp.blob(2, body, pal("leather"), 6, 0.5)
    sp.line(2, kit.rot([(0, -70), (0, 70)], tilt) + (0, -300), INK, 4, 0)
    tail = [(5 * j * math.sin(3 * t - j), -228 + 26 * j) for j in range(7)]
    sp.line(2, tail, pal("clay"), 8, 0)


def hills(sk: Sketch, p: Plan, depth: int, rgb: Rgb, drop: float, amp: float, phase: float) -> None:
    """A ridge under the free boxes: flat colour below a rolling line at `drop` px under the ground."""
    x0, _, x1, y1 = p.box
    xs = np.arange(x0 + EDGE, x1 - EDGE + 1, 40.0)
    ridge = np.c_[xs, p.ground + drop + amp * np.sin(xs / 170 + phase) + 0.4 * amp * np.sin(xs / 61 + phase)]
    sk.fill(depth, np.vstack([[(x0, ridge[0, 1])], ridge, [(x1, ridge[-1, 1]), (x1, y1), (x0, y1)]]), rgb)
    sk.line(depth, ridge, INK, 6, 1.0)


def sky(sk: Sketch, p: Plan) -> None:
    sk.fill(0, rect(*p.box), pal("sky"))
    sun(sk, p, 0)
    clouds(sk, p, 0, 3)
    hills(sk, p, 1, pal("lilac"), 30, 28, 0.0)
    hills(sk, p, 2, pal("leaf"), 120, 24, 2.0)
    kit.decorate(sk, p, (balloon, kite))
    birds(sk, p, 3, 3)
    hills(sk, p, 3, pal("grass"), 210, 18, 4.0)


def ridge(sk: Sketch, p: Plan, depth: int, rgb: Rgb, height: float, amp: float, phase: float, ramp: float,
          peaky: bool = False) -> None:
    """A far skyline that stands on the ground: the flat colour runs down to it, its crest `height` px over
    the ground and rising `amp`, and parts in a valley around each free box down to the ground, the flanks
    falling over `ramp` px (kit.valley_top). The outline follows the crest and the flanks, and stops EDGE px
    from each free box."""
    x0, _, x1, _ = p.box
    xs = np.arange(x0 + EDGE, x1 - EDGE + 1, 45.0)
    wave = np.abs(np.sin(xs / 230 + phase)) if peaky else (1 + np.sin(xs / 170 + phase)) / 2
    crest = np.c_[xs, p.ground - height - amp * wave]
    top = kit.valley_top(p, np.vstack([[(x0, crest[0, 1])], crest, [(x1, crest[-1, 1])]]), ramp)
    sk.fill(depth, np.vstack([top, [(x1, p.ground), (x0, p.ground)]]), rgb)
    for run in kit.beside_free(p, top):
        sk.line(depth, run, INK, 5, 1.0)

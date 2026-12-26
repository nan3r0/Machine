"""The act shot (Phase 3h, task p3h-act; port of spike/act): a code-drawn stickman in a closed-list
outfit on a flat cartoon stage. Same head, limbs and proportions in every outfit. Drawn with
shots.draw, coloured from LOOK_RGB and LOOK_TINTS, numbers in ACT_* constants (the pose vectors below
are drawing data). One pose per beat (no cue list); the mouth opens on the beat's words (`ctx.words`).
Outfits, stages, poses and expressions are the schema's Literals; more are a contract change.
Contract: signatures and docstrings are the Architect's.
"""

import math
from collections.abc import Sequence

import numpy as np

from pipeline import constants as c
from pipeline.schema import ActShot, WordTiming
from pipeline.visuals.shots import draw
from pipeline.visuals.shots.act_figure import (
    ARM1,
    ARM2,
    FACES,
    HEAD_R,
    LEG,
    NECK_Y,
    OL,
    OUTFITS,
    SHOE_H,
    SHOULDER_Y,
    draw_bench,
    draw_face,
    draw_shoe,
    draw_torso,
    limb,
    rot,
)
from pipeline.visuals.shots.act_stage import GROUND, col, rect, stage
from pipeline.visuals.shots.look import new_layer
from pipeline.visuals.shots.types import Ctx, Layer, Picture

Pt = tuple[float, float]
FIELDS = ("hip", "lean", "tilt", "ff_x", "ff_lift", "bf_x", "bf_lift", "fh_x", "fh_y", "bh_x", "bh_y")


def _ease(kind: str, u: float) -> float:
    if kind == "back":
        return 1 + 2.70158 * (u - 1) ** 3 + 1.70158 * (u - 1) ** 2
    if kind == "elastic":
        if u <= 0 or u >= 1:
            return min(1.0, max(0.0, u))
        return 2 ** (-10 * u) * math.sin((u * 10 - 0.75) * 2 * math.pi / 3) + 1
    return u


def _kf(t: float, end: float, kind: str) -> float:
    """0 to 1 over `end` seconds, shaped by the ease `kind`."""
    return _ease(kind, min(1.0, max(0.0, t / end)))


def ik(root: Pt, target: Pt, l1: float, l2: float, bend: int = 1) -> tuple[Pt, Pt]:
    """Two-bone chain from `root`: (joint, end). Out of reach the chain stretches straight at `target`.
    `bend` +1 puts the joint on the left of the root-to-target ray in screen space (an elbow below a
    forward arm), -1 on the other side (a knee in front of a downward leg)."""
    dx, dy = target[0] - root[0], target[1] - root[1]
    d = math.hypot(dx, dy)
    if d < 1e-9:
        dx, dy, d = 1.0, 0.0, 1.0
    ux, uy = dx / d, dy / d
    if d >= l1 + l2:
        return (root[0] + ux * l1, root[1] + uy * l1), (root[0] + ux * (l1 + l2), root[1] + uy * (l1 + l2))
    along = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
    off = math.sqrt(max(l1 * l1 - along * along, 0.0)) * bend
    return (root[0] + ux * along - uy * off, root[1] + uy * along + ux * off), (root[0] + dx, root[1] + dy)


def _vec(**kw: float) -> np.ndarray:
    return np.array([kw.get(f, 0.0) for f in FIELDS], np.float64)


IDLE = _vec(hip=248, ff_x=32, bf_x=-32, fh_y=182, bh_x=-24, bh_y=185)


def _pose(name: str, u: float, ph: float) -> np.ndarray:
    """The pose vector `u` seconds after it began, at walk phase `ph`."""
    s_f, s_b = math.sin(ph), math.sin(ph + math.pi)
    lift_f, lift_b = max(0.0, math.cos(ph)), max(0.0, math.cos(ph + math.pi))
    if name == "walk":
        return _vec(hip=244 + 5 * math.cos(2 * ph), lean=0.05, ff_x=65 * s_f, ff_lift=36 * lift_f,
                    bf_x=65 * s_b, bf_lift=36 * lift_b, fh_x=55 * s_b, fh_y=182, bh_x=55 * s_f, bh_y=182)
    if name == "run":
        return _vec(hip=226 + 12 * math.cos(2 * ph), lean=0.24, tilt=0.05, ff_x=115 * s_f,
                    ff_lift=95 * lift_f, bf_x=115 * s_b, bf_lift=95 * lift_b, fh_x=40 + 85 * s_b, fh_y=85,
                    bh_x=40 + 85 * s_f, bh_y=85)
    if name == "point":
        k = _kf(u, 0.35, "back")
        return _vec(hip=248, lean=0.05 * k, tilt=0.08 * k, ff_x=32, bf_x=-32, fh_x=195 * k,
                    fh_y=182 - 222 * k, bh_x=-24, bh_y=185)
    if name == "carry":
        return _vec(hip=240 + 4 * math.cos(2 * ph), lean=-0.1, ff_x=50 * s_f, ff_lift=28 * lift_f,
                    bf_x=50 * s_b, bf_lift=28 * lift_b, fh_x=128, fh_y=62, bh_x=98, bh_y=78)
    if name == "react":
        k = _kf(u, 0.35, "elastic")
        hop = 34 * math.sin(math.pi * min(1.0, u / 0.4))
        return _vec(hip=248 - 8 * k, lean=-0.26 * k, tilt=-0.12 * k, ff_x=42, ff_lift=hop, bf_x=-42,
                    bf_lift=hop, fh_x=62 * k, fh_y=182 - 360 * k, bh_x=-58 * k, bh_y=182 - 350 * k)
    drop = 248 - 116 * (1 - (1 - min(1.0, u / 0.5)) ** 3)  # sit, eased out
    return _vec(hip=drop, lean=0.03, ff_x=175, bf_x=138, fh_x=125, fh_y=130, bh_x=96, bh_y=140)


def _blend(t: float) -> float:
    """The smoothstep weight of the pose, 0 at the cut to 1 after ACT_BLEND_S."""
    b = min(1.0, max(0.0, t / c.ACT_BLEND_S))
    return b * b * (3 - 2 * b)


def _scroll(pose: str, t: float) -> float:
    """Pixels the stage has moved `t` seconds after the cut: the pose's speed, eased in by the blend."""
    v = c.ACT_SPEED.get(pose, 0.0)
    if t >= c.ACT_BLEND_S:
        return v * (t - c.ACT_BLEND_S / 2)
    u = max(0.0, t) / c.ACT_BLEND_S
    return v * c.ACT_BLEND_S * (u**3 - u**4 / 2)


def _mouth(t: float, words: Sequence[WordTiming]) -> tuple[int, float] | None:
    """The mouth shape switches at each word onset and opens and closes inside the word."""
    for i, w in enumerate(words):
        if w.start <= t < w.end:
            return i % 3, 0.55 + 0.45 * math.sin(math.pi * (t - w.start) / (w.end - w.start))
    return None


def _stamps(layer: Layer, pose: str, u: float, head: Pt, hand: Pt) -> None:
    """The flat extras of a pose: run puffs, the react burst and sweat drops, the point sparkle."""
    if pose == "run":
        for i in range(3):
            age = (u + i * 0.15) % 0.45
            puff = (c.ACT_CENTRE_X - 40 - c.ACT_SPEED["run"] * age, GROUND - 8 - 30 * age)
            r = 8 + 40 * math.sin(math.pi * age / 0.45)
            draw.disc(layer, puff, r + 4, col("line"))
            draw.disc(layer, puff, r, col("text"))
    elif pose == "react" and u < 0.9:
        if u < 0.5:
            for k in range(8):
                a = k * math.pi / 4 + 0.2
                r0, r1 = 120 + 30 * u, 175 + 90 * u
                draw.stroke(layer, [(head[0] + r0 * math.cos(a), head[1] + r0 * math.sin(a)),
                                    (head[0] + r1 * math.cos(a), head[1] + r1 * math.sin(a))], 8, col("hot"))
        for side in (-1, 1):
            if u > 0.25:
                draw.disc(layer, (head[0] + side * 105, head[1] - 20 + 160 * (u - 0.25)), 9, col("scan"))
    elif pose == "point" and u > 0.3:
        s = 22 + 8 * math.sin(u * 14)
        for a in (0, math.pi / 2):
            d = (math.cos(a) * s, math.sin(a) * s)
            draw.stroke(layer, [(hand[0] + 40 - d[0], hand[1] - 40 - d[1]),
                                (hand[0] + 40 + d[0], hand[1] - 40 + d[1])], 8, col("hot"))


def _figure(layer: Layer, shot: ActShot, t: float, words: Sequence[WordTiming]) -> None:
    b = _blend(t)
    ph = 2 * math.pi * _scroll(shot.pose, t) / c.ACT_STRIDE
    vec = IDLE + (_pose(shot.pose, t, ph) - IDLE) * b
    o = OUTFITS[shot.outfit]
    hip, lean, tilt, ff_x, ff_lift, bf_x, bf_lift, fh_x, fh_y, bh_x, bh_y = (float(v) for v in vec)
    centre = (c.ACT_CENTRE_X, GROUND - hip)

    def g(x: float, y: float) -> Pt:
        rx, ry = rot((x, y), lean)
        return centre[0] + rx, centre[1] + ry

    if shot.pose == "sit":
        draw_bench(layer, c.ACT_CENTRE_X, GROUND, b)
    shoes = []
    for side, fx, lift in ((-1, bf_x, bf_lift), (1, ff_x, ff_lift)):
        root = (c.ACT_CENTRE_X + side * 9, GROUND - hip)
        knee, foot = ik(root, (root[0] + fx, GROUND - SHOE_H - lift), LEG, LEG, bend=-1)
        limb(layer, [root, knee, foot], [22, 17], col(o.pants))
        shoes.append(foot)
    for foot in shoes:
        draw_shoe(layer, foot)
    arms = []
    for sx, hx, hy in ((-26, bh_x, bh_y), (26, fh_x, fh_y)):
        sh = g(sx, SHOULDER_Y)
        arms.append((sh, *ik(sh, (sh[0] + hx, sh[1] + hy), ARM1, ARM2, bend=1)))

    def arm(i: int) -> None:
        sh, elbow, hand = arms[i]
        limb(layer, [sh, elbow, hand], [18, 16], col(o.sleeve))
        if i == 1 and o.held and shot.pose != "carry":
            o.held(layer, hand, math.atan2(hand[1] - elbow[1], hand[0] - elbow[0]))
        draw.disc(layer, hand, 11 + OL, col("line"))
        draw.disc(layer, hand, 11, col("text"))

    arm(0)
    draw_torso(layer, o, g)
    if shot.pose == "carry":
        mid = ((arms[0][2][0] + arms[1][2][0]) / 2 + 48, (arms[0][2][1] + arms[1][2][1]) / 2 - 4)
        s = 62 * b
        rect(layer, mid[0] - s, mid[1] - s, mid[0] + s, mid[1] + s, col("gold_hi"))
        rect(layer, mid[0] - s * 0.18, mid[1] - s, mid[0] + s * 0.18, mid[1] + s, col("gold_lo"), 0)
    arm(1)
    pivot = g(0, NECK_Y)

    def head(x: float, y: float) -> Pt:
        rx, ry = rot((x, y), lean + tilt)
        return pivot[0] + rx, pivot[1] + ry

    blink = (t + 0.8) % 3.1 < 0.12
    draw_face(layer, head, FACES[shot.expression], blink, _mouth(t, words))
    if o.hat:
        o.hat(layer, head)
    _stamps(layer, shot.pose, t, head(0, -HEAD_R), arms[1][2])


def act(shot: ActShot, t: float, ctx: Ctx) -> Picture:
    """`back` is the stage (the lab is opaque over the whole frame, the street from its skyline down),
    scrolling at ACT_SPEED[pose] for walk, carry and run (still for the others); `front` is the figure
    standing on ACT_GROUND about ACT_CENTRE_X, easing into `pose` over ACT_BLEND_S, with `expression`
    and `outfit`. Different outfits, poses or expressions give different pictures at the same time."""
    front = new_layer()
    _figure(front, shot, t, ctx.words)
    return Picture(front, stage(shot.stage, round(_scroll(shot.pose, t), 2)))

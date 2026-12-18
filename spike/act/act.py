"""Act shot: a code-drawn stickman on a flat stage, driven by a cue list `[(word_index, action)]`.

`frame(outfit, stage, cues, timings, t)` is a pure function: grain and dust are seeded from `t`.
"""

import math
from functools import lru_cache

import numpy as np

from pipeline import constants as c
from pipeline.schema import WordTiming
from spike.act import stages
from spike.act.figure import (
    ARM1,
    ARM2,
    CX,
    FACES,
    GROUND,
    HEAD_R,
    LEG,
    NECK_Y,
    OL,
    SHOE_H,
    SHOULDER_Y,
    draw_face,
    draw_shoe,
    draw_torso,
    limb,
    rot,
)
from spike.act.figure import (
    OUTFITS as _OUTFITS,
)
from spike.act.look import LOOK, rgb
from spike.act.motion import POSES, SPEED, ik, kf, pose_at, schedule, scroll
from spike.act.raster import Canvas, box_blur

OUTFITS = tuple(_OUTFITS)
_STAGE_DRAW = {"street": stages.street, "lab": stages.lab}
STAGES = tuple(_STAGE_DRAW)
__all__ = ["OUTFITS", "STAGES", "POSES", "frame", "kf", "ik"]


@lru_cache(maxsize=4)
def _grid(height: int, width: int) -> tuple[np.ndarray, np.ndarray]:
    """Vertical ramp 0..1 and the squared distance from the centre, shared by every frame."""
    ramp = np.linspace(0, 1, height, dtype=np.float32)[:, None]
    y, x = np.mgrid[0:height, 0:width].astype(np.float32)
    return ramp, ((x - width / 2) / (width / 2)) ** 2 + ((y - height / 2) / (height / 2)) ** 2


def _background() -> np.ndarray:
    ramp, r2 = _grid(c.HEIGHT, c.WIDTH)
    top, bottom = np.asarray(rgb("bg_top"), np.float32), np.asarray(rgb("bg_bottom"), np.float32)
    img = (top + (bottom - top) * ramp)[:, None, :] * np.ones((1, c.WIDTH, 1), np.float32)
    return img * (1 - LOOK["vignette"] * r2 / 2)[..., None]


def _mouth(t: float, timings: list[WordTiming]) -> tuple[int, float] | None:
    """The mouth shape switches at each word onset and opens and closes inside the word."""
    for i, w in enumerate(timings):
        if w.start <= t < w.end:
            return i % 3, 0.55 + 0.45 * math.sin(math.pi * (t - w.start) / (w.end - w.start))
    return None


def _stamps(
    layer: Canvas,
    action: str,
    u: float,
    head: tuple[float, float],
    hand: tuple[float, float],
    heel: tuple[float, float],
) -> None:
    if action == "run":
        for i in range(3):
            age = (u + i * 0.15) % 0.45
            layer.disc(
                (heel[0] - SPEED["run"] * age, heel[1] - 8 - 30 * age),
                10 + 60 * age,
                rgb("text"),
                0.6 * (1 - age / 0.45),
            )
    elif action == "react" and u < 0.9:
        if u < 0.5:
            for k in range(8):
                a = k * math.pi / 4 + 0.2
                r0, r1 = 120 + 30 * u, 175 + 90 * u
                layer.capsule(
                    (head[0] + r0 * math.cos(a), head[1] + r0 * math.sin(a)),
                    (head[0] + r1 * math.cos(a), head[1] + r1 * math.sin(a)),
                    4,
                    rgb("hot"),
                )
        for side in (-1, 1):
            if u > 0.25:
                layer.disc((head[0] + side * 105, head[1] - 20 + 160 * (u - 0.25)), 9, rgb("scan"), 0.9)
    elif action == "point" and u > 0.3:
        s = 22 + 8 * math.sin(u * 14)
        for a in (0, math.pi / 2):
            d = (math.cos(a) * s, math.sin(a) * s)
            layer.capsule(
                (hand[0] + 40 - d[0], hand[1] - 40 - d[1]),
                (hand[0] + 40 + d[0], hand[1] - 40 + d[1]),
                4,
                rgb("hot"),
            )


def _actor(
    layer: Canvas,
    outfit: str,
    vec: np.ndarray,
    face: str,
    weights: dict[str, float],
    t: float,
    sched: list[tuple[float, str]],
    timings: list[WordTiming],
) -> None:
    o = _OUTFITS[outfit]
    hip, lean, tilt, ff_x, ff_lift, bf_x, bf_lift, fh_x, fh_y, bh_x, bh_y = (float(v) for v in vec)
    centre = (CX, GROUND - hip)
    g = lambda x, y: (centre[0] + rot((x, y), lean)[0], centre[1] + rot((x, y), lean)[1])  # noqa: E731
    sit = weights.get("sit", 0.0)
    if sit > 0.02:  # the bench rises with the sit pose
        top = GROUND - 116 * sit
        stages.rect(layer, CX - 200, top, CX + 120, top + 26, rgb("gold_lo"))
        for lx in (CX - 180, CX + 80):
            stages.rect(layer, lx, top + 26, lx + 24, GROUND, rgb("rock_lo"), 5)
    shoes = []
    for side, fx, lift in ((-1, bf_x, bf_lift), (1, ff_x, ff_lift)):
        root = (CX + side * 9, GROUND - hip)
        ankle = (root[0] + fx, GROUND - SHOE_H - lift)
        knee, foot = ik(root, ankle, LEG, LEG, bend=-1)
        limb(layer, [root, knee, foot], [22, 17], rgb(o.pants))
        shoes.append(foot)
    for foot in shoes:
        draw_shoe(layer, foot)
    arms = []
    for sx, hx, hy, held in ((-26, bh_x, bh_y, False), (26, fh_x, fh_y, True)):
        sh = g(sx, SHOULDER_Y)
        elbow, hand = ik(sh, (sh[0] + hx, sh[1] + hy), ARM1, ARM2, bend=1)
        arms.append((sh, elbow, hand, held))

    def arm(a: tuple[tuple[float, float], tuple[float, float], tuple[float, float], bool]) -> None:
        sh, elbow, hand, held = a
        limb(layer, [sh, elbow, hand], [18, 16], rgb(o.sleeve))
        if held and o.held and weights.get("carry", 0) < 0.5:
            o.held(layer, hand, math.atan2(hand[1] - elbow[1], hand[0] - elbow[0]))
        layer.disc(hand, 11 + OL, rgb("line"))
        layer.disc(hand, 11, rgb("text"))

    arm(arms[0])
    draw_torso(layer, o, centre, lean, g)
    carry = weights.get("carry", 0.0)
    if carry > 0.02:
        mid = ((arms[0][2][0] + arms[1][2][0]) / 2 + 48, (arms[0][2][1] + arms[1][2][1]) / 2 - 4)
        s = 62 * carry
        stages.rect(layer, mid[0] - s, mid[1] - s, mid[0] + s, mid[1] + s, rgb("gold_hi"))
        stages.rect(layer, mid[0] - s * 0.18, mid[1] - s, mid[0] + s * 0.18, mid[1] + s, rgb("gold_lo"), 0)
    arm(arms[1])
    pivot = g(0, NECK_Y)
    head = lambda x, y: (pivot[0] + rot((x, y), lean + tilt)[0], pivot[1] + rot((x, y), lean + tilt)[1])  # noqa: E731
    blink = (t + 0.8) % 3.1 < 0.12
    draw_face(layer, head, FACES[face], blink, _mouth(t, timings))
    if o.hat:
        o.hat(layer, head)
    action = max(weights, key=weights.__getitem__)
    _stamps(
        layer,
        action,
        t - [on for on, a in sched if a == action and on <= t][-1],
        head(0, -HEAD_R),
        arms[1][2],
        (CX - 40, GROUND),
    )


def _composite(stage: np.ndarray, layer: Canvas, t: float) -> np.ndarray:
    img, alpha = stage, layer.alpha
    s = int(LOOK["shadow"])
    shade = np.zeros_like(alpha)
    shade[s + 10 :, s:] = alpha[: -s - 10, :-s]
    img *= 1 - 0.4 * shade[..., None]
    img = img * (1 - alpha[..., None]) + layer.rgb
    small = layer.rgb.reshape(c.HEIGHT // 4, 4, c.WIDTH // 4, 4, 3).mean(axis=(1, 3))
    glow = np.repeat(np.repeat(box_blur(small, 6), 4, axis=0), 4, axis=1) * LOOK["glow"]
    img = 255 - (255 - img) * (255 - glow) / 255
    out = Canvas(img)
    rng = np.random.default_rng(4)
    for _ in range(int(LOOK["dust"])):
        x, y0, r, v = (
            rng.uniform(0, c.WIDTH),
            rng.uniform(0, c.HEIGHT),
            rng.uniform(2, 6),
            rng.uniform(20, 70),
        )
        out.disc((x + 14 * math.sin(t * 0.7 + x), (y0 - v * t) % c.HEIGHT), r, rgb("hot"), 0.55)
    noise = (
        np.random.default_rng([int(round(t * 1000))])
        .normal(0, LOOK["grain"], (c.HEIGHT, c.WIDTH))
        .astype(np.float32)
    )
    return np.clip(img + noise[..., None], 0, 255).astype(np.uint8)


def frame(
    outfit: str, stage: str, cues: list[tuple[int, str]], timings: list[WordTiming], t: float
) -> np.ndarray:
    """One (HEIGHT, WIDTH, 3) uint8 frame at `t` seconds."""
    sched = schedule(cues, timings)
    vec, face, weights, _ = pose_at(sched, t)
    back = Canvas(_background())
    _STAGE_DRAW[stage](back, scroll(sched, t))
    layer = Canvas(np.zeros((c.HEIGHT, c.WIDTH, 3), np.float32), np.zeros((c.HEIGHT, c.WIDTH), np.float32))
    _actor(layer, outfit, vec, face, weights, t, sched, timings)
    return _composite(back.rgb, layer, t)

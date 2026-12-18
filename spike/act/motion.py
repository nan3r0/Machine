"""Motion: keyframes with easing, two-bone IK, the six poses and the cue schedule.

Screen space, y down. A pose is a vector of numbers (see `FIELDS`) plus a face name, a pure
function of the seconds since its action began (`u`) and the walk phase.
"""

import math

import numpy as np

from pipeline.schema import WordTiming

POSES = ("walk", "point", "carry", "react", "sit", "run")
SPEED = {"walk": 150.0, "carry": 110.0, "run": 430.0}  # px/s the stage scrolls past the actor
STRIDE = 260.0  # px of scroll per leg cycle
BLEND = 0.25  # s to move from the last pose into a new one
FIELDS = ("hip", "lean", "tilt", "ff_x", "ff_lift", "bf_x", "bf_lift", "fh_x", "fh_y", "bh_x", "bh_y")


def _ease(kind: str, u: float) -> float:
    if kind == "out":
        return 1 - (1 - u) ** 3
    if kind == "back":
        return 1 + 2.70158 * (u - 1) ** 3 + 1.70158 * (u - 1) ** 2
    if kind == "elastic":
        return (
            0.0
            if u <= 0
            else 1.0
            if u >= 1
            else 2 ** (-10 * u) * math.sin((u * 10 - 0.75) * 2 * math.pi / 3) + 1
        )
    return u


def kf(t: float, keys: list[tuple[float, float, str]]) -> float:
    """Value at `t` between keys `(time, value, ease)`; each ease shapes the segment ending at its key."""
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0, _), (t1, v1, kind) in zip(keys, keys[1:], strict=False):
        if t <= t1:
            return v0 + (v1 - v0) * _ease(kind, (t - t0) / (t1 - t0))
    return keys[-1][1]


def ik(root: tuple[float, float], target: tuple[float, float], l1: float, l2: float, bend: int = 1):
    """Two-bone chain from `root`: (joint, end). Out of reach the chain stretches straight at `target`.
    `bend` picks the side of the joint: +1 puts it on the left of the root-to-target ray in screen
    space (an elbow below a forward arm, a knee behind a downward leg), -1 the other."""
    dx, dy = target[0] - root[0], target[1] - root[1]
    d = math.hypot(dx, dy)
    if d < 1e-9:
        dx, dy, d = 1.0, 0.0, 1.0
    ux, uy = dx / d, dy / d
    if d >= l1 + l2:
        return (root[0] + ux * l1, root[1] + uy * l1), (root[0] + ux * (l1 + l2), root[1] + uy * (l1 + l2))
    along = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
    off = math.sqrt(max(l1 * l1 - along * along, 0.0)) * bend
    joint = (root[0] + ux * along - uy * off, root[1] + uy * along + ux * off)
    return joint, (root[0] + dx, root[1] + dy)


def _vec(**kw: float) -> np.ndarray:
    return np.array([kw.get(f, 0.0) for f in FIELDS], np.float64)


def _pose(name: str, u: float, ph: float) -> tuple[np.ndarray, str]:
    s_f, s_b = math.sin(ph), math.sin(ph + math.pi)
    lift_f, lift_b = max(0.0, math.cos(ph)), max(0.0, math.cos(ph + math.pi))
    if name == "walk":
        return _vec(
            hip=244 + 5 * math.cos(2 * ph),
            lean=0.05,
            ff_x=65 * s_f,
            ff_lift=36 * lift_f,
            bf_x=65 * s_b,
            bf_lift=36 * lift_b,
            fh_x=55 * s_b,
            fh_y=182,
            bh_x=55 * s_f,
            bh_y=182,
        ), "calm"
    if name == "run":
        return _vec(
            hip=226 + 12 * math.cos(2 * ph),
            lean=0.24,
            tilt=0.05,
            ff_x=115 * s_f,
            ff_lift=95 * lift_f,
            bf_x=115 * s_b,
            bf_lift=95 * lift_b,
            fh_x=40 + 85 * s_b,
            fh_y=85,
            bh_x=40 + 85 * s_f,
            bh_y=85,
        ), "grit"
    if name == "point":
        k = kf(u, [(0, 0, "linear"), (0.35, 1, "back")])
        return _vec(
            hip=248,
            lean=0.05 * k,
            tilt=0.08 * k,
            ff_x=32,
            bf_x=-32,
            fh_x=195 * k,
            fh_y=182 - 222 * k,
            bh_x=-24,
            bh_y=185,
        ), "smirk"
    if name == "carry":
        return _vec(
            hip=240 + 4 * math.cos(2 * ph),
            lean=-0.1,
            ff_x=50 * s_f,
            ff_lift=28 * lift_f,
            bf_x=50 * s_b,
            bf_lift=28 * lift_b,
            fh_x=128,
            fh_y=62,
            bh_x=98,
            bh_y=78,
        ), "strain"
    if name == "react":
        k = kf(u, [(0, 0, "linear"), (0.35, 1, "elastic")])
        hop = 34 * math.sin(math.pi * min(1.0, u / 0.4))
        return _vec(
            hip=248 - 8 * k,
            lean=-0.26 * k,
            tilt=-0.12 * k,
            ff_x=42,
            ff_lift=hop,
            bf_x=-42,
            bf_lift=hop,
            fh_x=62 * k,
            fh_y=182 - 360 * k,
            bh_x=-58 * k,
            bh_y=182 - 350 * k,
        ), "shock"
    drop = kf(u, [(0, 248, "linear"), (0.5, 132, "out")])  # sit
    return _vec(hip=drop, lean=0.03, ff_x=175, bf_x=138, fh_x=125, fh_y=130, bh_x=96, bh_y=140), "calm"


def schedule(cues: list[tuple[int, str]], timings: list[WordTiming]) -> list[tuple[float, str]]:
    """The cue list as (onset s, action), in time order. Actions start at their word's onset."""
    for index, action in cues:
        if action not in POSES:
            raise ValueError(f"unknown action {action!r}, expected one of {POSES}")
        if not 0 <= index < len(timings):
            raise ValueError(f"cue word {index} is outside the {len(timings)} timed words")
    sched = sorted(((timings[i].start, a) for i, a in cues), key=lambda c: c[0])
    if not sched:
        raise ValueError("no cues")
    return [(0.0, sched[0][1]), *sched[1:]]


def _segment_scroll(prev_v: float, v: float, tau: float) -> float:
    ramp = min(tau, BLEND)
    return prev_v * tau + (v - prev_v) * (ramp * ramp / (2 * BLEND) + (tau - ramp))


def scroll(sched: list[tuple[float, str]], t: float) -> float:
    """Pixels the stage has moved by `t`: each action's speed, eased in over BLEND."""
    total, prev_v = 0.0, SPEED.get(sched[0][1], 0.0)
    for i, (onset, action) in enumerate(sched):
        if t <= onset:
            break
        end = min(t, sched[i + 1][0]) if i + 1 < len(sched) else t
        v = SPEED.get(action, 0.0)
        total += _segment_scroll(prev_v, v, end - onset)
        prev_v = v
    return total


def pose_at(sched: list[tuple[float, str]], t: float) -> tuple[np.ndarray, str, dict[str, float], float]:
    """Blended pose vector, face name, weight of each action in play, and the walk phase at `t`."""
    ph = 2 * math.pi * scroll(sched, t) / STRIDE
    cur = max(i for i, (onset, _) in enumerate(sched) if onset <= t or i == 0)
    onset, action = sched[cur]
    vec, face = _pose(action, t - onset, ph)
    weights = {action: 1.0}
    if cur > 0:
        b = min(1.0, max(0.0, (t - onset) / BLEND))
        b = b * b * (3 - 2 * b)
        p_onset, p_action = sched[cur - 1]
        p_vec, p_face = _pose(p_action, t - p_onset, ph)
        vec = p_vec + (vec - p_vec) * b
        face = face if b >= 0.5 else p_face
        weights = {p_action: 1 - b, action: b} if p_action != action else {action: 1.0}
    return vec, face, weights, ph

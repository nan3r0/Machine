"""The shot look (spike p3h-spike-shots): cartoon base with glow (dust only when a shot asks), style 4a of the
owner's 2026-12-18 pick. Numpy only. Every colour is in PALETTE and read when a frame renders, so a
palette change is one edit; every number is in TUNE. p3h-contracts moves both into pipeline/constants.py.

A layer is premultiplied RGBA float32, 0 to 255, shape (HEIGHT, WIDTH, 4). `compose` turns the layer
of one shot into the finished frame: gradient background, hard shadow, soft glow, dust (optional), the layer,
vignette and grain. Noise is seeded from the frame number, so a frame is a pure function of `t`.
"""

import math
import random
from functools import cache
from weakref import WeakKeyDictionary

import numpy as np

from pipeline import constants as c
from pipeline.visuals.toon import sprites as toon_sprites

PALETTE: dict[str, tuple[int, int, int]] = {
    "bg_top": (24, 92, 124),
    "bg_bottom": (6, 24, 52),
    "line": (14, 16, 30),
    "gold_a": (255, 214, 84),
    "gold_b": (214, 112, 20),
    "rock_a": (168, 158, 176),
    "rock_b": (70, 62, 92),
    "ice_a": (150, 208, 244),
    "ice_b": (244, 251, 255),
    "land_a": (206, 228, 168),
    "land_b": (96, 158, 124),
    "xray": (8, 22, 48),
    "scan": (90, 250, 220),
    "text": (255, 255, 255),
    "hot": (255, 200, 70),
    "stroke": (10, 12, 24),
    "dust": (255, 210, 140),
    "shadow": (0, 0, 0),
    "alert": (236, 84, 72),  # not in the owner's list: the cross mark needs a red
}

TINTS = {"gold": ("gold_a", "gold_b"), "rock": ("rock_a", "rock_b"), "ice": ("ice_a", "ice_b")}

TUNE = {
    "grain": 8.0,  # noise sigma, 0 to 255
    "glow": 1.0,  # strength of the screen blend
    "glow_blur": 20,  # box width at quarter resolution, three passes (about a 10 px Gaussian)
    "shadow_px": 22,  # hard shadow offset, down by a further 10 px
    "shadow_alpha": 90 / 255,
    "vignette": 0.25,
    "halo": 2.0,  # strength of the glow added around a highlighted region
    "dust_count": 70,
    "dust_speed": (20.0, 70.0),  # px per second, upward
    "dust_radius": (2.0, 6.0),
    "push": 0.03,  # camera push per second, share of the size
    "enter_s": 0.45,  # entrance time of every shot
}

SHADOW_DROP_PX = 10
GLOW_SCALE = 4
NOISE_MARGIN = 64
FOCUS = (c.WIDTH / 2, 810.0)
RAMP_DEG = 30  # the fill gradient runs at this angle, as in the look preview

Layer = np.ndarray
_chains: WeakKeyDictionary[toon_sprites.Sprite, dict[tuple, list[np.ndarray]]] = WeakKeyDictionary()


def rgb(name: str) -> np.ndarray:
    return np.array(PALETTE[name], np.float32)


def new_layer() -> Layer:
    return np.zeros((c.HEIGHT, c.WIDTH, 4), np.float32)


def pop(u: float) -> float:
    """0 to 1 with a small overshoot: the entrance of every shot."""
    u = min(1.0, max(0.0, u))
    return 1 + 2.70158 * (u - 1) ** 3 + 1.70158 * (u - 1) ** 2


def push(t: float) -> float:
    """Camera zoom of the slow push, `t` seconds after the cut."""
    return 1 + TUNE["push"] * t


def over(layer: Layer, colour: np.ndarray, alpha: np.ndarray, x0: int, y0: int) -> None:
    """Composite a flat `colour` (3,) or per-row (h, 1, 3) through `alpha` (h, w), 0 to 1, with its
    top left corner at (x0, y0). Parts outside the layer are ignored."""
    h, w = alpha.shape
    ya, xa = max(0, -y0), max(0, -x0)
    yb, xb = min(h, c.HEIGHT - y0), min(w, c.WIDTH - x0)
    if ya >= yb or xa >= xb:
        return
    a = alpha[ya:yb, xa:xb, None]
    col = colour if colour.ndim == 1 else colour[ya:yb]
    dst = layer[y0 + ya : y0 + yb, x0 + xa : x0 + xb]
    dst *= 1 - a
    dst[..., :3] += col * a
    dst[..., 3:] += 255 * a


def _ramp(h: int, w: int) -> np.ndarray:
    """0 at the top left of the fill gradient, 1 at the bottom right, turned RAMP_DEG degrees."""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    s, k = math.sin(math.radians(RAMP_DEG)), math.cos(math.radians(RAMP_DEG))
    span = h * k + w * s
    return np.clip(0.5 + ((y - h / 2) * k + (x - w / 2) * s) / span, 0, 1)


def chain(sprite: toon_sprites.Sprite, tint: str, part: str = "whole") -> list[np.ndarray]:
    """The mip chain of the sprite refilled with a two-stop tint, ink in the line colour. Only the
    keyed silhouette and the line mask are used, so every sprite shares the look. `tint` is a TINTS
    key; "xray" fills flat with the xray colour. `part` is whole, main or piece (the crack halves)."""
    a_name, b_name = TINTS.get(tint, (tint, tint))
    key = (PALETTE[a_name], PALETTE[b_name], PALETTE["line"], part)
    cached = _chains.setdefault(sprite, {})
    if key not in cached:
        t = _ramp(sprite.h, sprite.w)[..., None]
        fill = rgb(a_name) + (rgb(b_name) - rgb(a_name)) * t
        colour = np.where(sprite.line[..., None], rgb("line"), fill)
        alpha = sprite.alpha
        if part != "whole":
            alpha = alpha * (sprite.piece if part == "piece" else ~sprite.piece)
        cached[key] = toon_sprites.mip_chain(colour, alpha)
    return cached[key]


def put(
    layer: Layer,
    sprite: toon_sprites.Sprite,
    tint: str,
    centre: tuple[float, float],
    width: float,
    angle: float = 0.0,
    part: str = "whole",
) -> None:
    """Draw the sprite `width` px wide with its middle at `centre`, turned `angle` degrees."""
    if width < 1:
        return
    scale = width / sprite.w
    r = math.radians(angle)
    lin = scale * np.array([[math.cos(r), -math.sin(r)], [math.sin(r), math.cos(r)]])
    m = np.zeros((2, 3))
    m[:, :2] = lin
    m[:, 2] = np.array(centre) - lin @ np.array([sprite.w / 2, sprite.h / 2])
    toon_sprites.draw(layer, chain(sprite, tint, part), m)


def fit(sprite: toon_sprites.Sprite, box_w: float, box_h: float) -> float:
    """The width that makes the sprite as large as fits a box_w x box_h box."""
    return min(box_w, box_h * sprite.w / sprite.h)


def _box_blur(a: np.ndarray, width: int, axis: int) -> np.ndarray:
    pad = [(0, 0)] * a.ndim
    pad[axis] = (width // 2 + 1, width - width // 2 - 1)
    total = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis, dtype=np.float32)
    head = np.take(total, range(width, total.shape[axis]), axis=axis)
    tail = np.take(total, range(0, total.shape[axis] - width), axis=axis)
    out: np.ndarray = (head - tail) / width
    return out


def _glow(layer: Layer) -> np.ndarray:
    k = GLOW_SCALE
    small = layer[..., :3].reshape(c.HEIGHT // k, k, c.WIDTH // k, k, 3).mean(axis=(1, 3))
    for _ in range(3):
        for axis in (0, 1):
            small = _box_blur(small, int(TUNE["glow_blur"]), axis)
    return np.repeat(np.repeat(small, k, axis=0), k, axis=1)


@cache
def _background(top: tuple, bottom: tuple) -> np.ndarray:
    y, x = np.mgrid[0 : c.HEIGHT, 0 : c.WIDTH].astype(np.float32)
    k = np.clip(np.hypot((x - FOCUS[0]) / c.WIDTH, (y - FOCUS[1]) / c.HEIGHT) / 0.75, 0, 1)[..., None]
    return np.array(top, np.float32) * (1 - k) + np.array(bottom, np.float32) * k


@cache
def _vignette() -> np.ndarray:
    y, x = np.mgrid[0 : c.HEIGHT, 0 : c.WIDTH].astype(np.float32)
    k = np.hypot(x / c.WIDTH - 0.5, y / c.HEIGHT - 0.5) / 0.75
    return (1 - TUNE["vignette"] * np.clip(k, 0, 1) ** 2)[..., None]


@cache
def _noise() -> np.ndarray:
    rng = np.random.default_rng(7)
    return rng.standard_normal((c.HEIGHT + NOISE_MARGIN, c.WIDTH + NOISE_MARGIN)).astype(np.float32)


@cache
def _motes() -> list[tuple[float, float, float, float]]:
    rng = random.Random(4)
    r_lo, r_hi = TUNE["dust_radius"]
    s_lo, s_hi = TUNE["dust_speed"]
    return [
        (rng.uniform(0, c.WIDTH), rng.uniform(0, c.HEIGHT), rng.uniform(r_lo, r_hi), rng.uniform(s_lo, s_hi))
        for _ in range(int(TUNE["dust_count"]))
    ]


def add_glowing(layer: Layer, lit: Layer) -> None:
    """Draw `lit` over `layer` with its own soft glow around it, on top of compose's glow."""
    layer[..., :3] += _glow(lit) * TUNE["halo"]
    layer *= 1 - lit[..., 3:] / 255
    layer += lit


def _dust(frame: np.ndarray, t: float) -> None:
    for x, y0, r, speed in _motes():
        y = (y0 - speed * t) % c.HEIGHT
        ya, yb = max(0, int(y - r)), min(c.HEIGHT, int(y + r) + 1)
        xa, xb = max(0, int(x - r)), min(c.WIDTH, int(x + r) + 1)
        yy, xx = np.mgrid[ya:yb, xa:xb]
        inside = (yy - y) ** 2 + (xx - x) ** 2 <= r * r
        frame[ya:yb, xa:xb][inside] = PALETTE["dust"]


def compose(layer: Layer, t: float, dust: bool = False) -> np.ndarray:
    """The finished (HEIGHT, WIDTH, 3) uint8 frame of `layer`, `t` seconds after the cut. Dust is
    drawn behind the layer, only when asked for."""
    frame = _background(PALETTE["bg_top"], PALETTE["bg_bottom"]).copy()
    alpha = layer[..., 3] / 255
    dx, dy = int(TUNE["shadow_px"]), int(TUNE["shadow_px"]) + SHADOW_DROP_PX
    cast = np.zeros_like(alpha)
    cast[dy:, dx:] = alpha[:-dy, :-dx]
    k = (cast * TUNE["shadow_alpha"])[..., None]
    frame = frame * (1 - k) + rgb("shadow") * k
    lit = _glow(layer) * TUNE["glow"]
    frame = 255 - (255 - frame) * (255 - np.clip(lit, 0, 255)) / 255
    if dust:
        _dust(frame, t)
    frame = frame * (1 - alpha[..., None]) + layer[..., :3]
    frame *= _vignette()
    seed = int(round(t * c.FPS))
    oy, ox = np.random.default_rng(seed).integers(0, NOISE_MARGIN, 2)
    frame += _noise()[oy : oy + c.HEIGHT, ox : ox + c.WIDTH, None] * TUNE["grain"]
    out: np.ndarray = np.clip(frame + 0.5, 0, 255).astype(np.uint8)
    return out

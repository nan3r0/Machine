"""The channel look in numpy (Phase 3h, task p3h-look; port of spike/shots/look.py and the act spike's
look pass). Flat cartoon fills with outlines, a hard drop shadow, a vignette and grain; no glow. Every
number and colour is a LOOK_* constant. Contract: signatures and docstrings are the Architect's.
"""

import math
import random
from functools import cache
from weakref import WeakKeyDictionary

import numpy as np

from pipeline import constants as c
from pipeline.visuals.shots.types import Layer, Picture
from pipeline.visuals.toon import sprites
from pipeline.visuals.toon.sprites import Sprite
from pipeline.visuals.toon.types import ToonError

_chains: WeakKeyDictionary[Sprite, dict[tuple[str, str, bool], list[np.ndarray]]] = WeakKeyDictionary()


def new_layer() -> Layer:
    """A clear (all zero) layer of HEIGHT x WIDTH x 4 float32."""
    return np.zeros((c.HEIGHT, c.WIDTH, 4), np.float32)


def pop(u: float) -> float:
    """The entrance curve: `u` clamped to 0 to 1, 0 at 0, 1 at 1, rising above 1 (back-ease overshoot)
    somewhere in between."""
    u = min(1.0, max(0.0, u))
    return 1 + 2.70158 * (u - 1) ** 3 + 1.70158 * (u - 1) ** 2


def shot_time(t: float, length: float) -> float:
    """The shot clock: t x max(1, SHOT_REVEAL_S / (CRITIC_FRAME_AT x length)). In a beat long enough it
    is t; in a shorter one it runs faster, so every reveal (all SHOT_* spans end by SHOT_REVEAL_S) is
    done by the beat's critic frame."""
    if length <= 0:
        raise ToonError(f"a shot needs a positive length, got {length}")
    return float(t * max(1.0, c.SHOT_REVEAL_S / (c.CRITIC_FRAME_AT * length)))


def push(t: float, length: float = 0.0) -> float:
    """The slow camera push `t` seconds after the cut: grows by SHOT_PUSH a second. Given the beat's
    `length` it is 1 at the end of the beat, so a subject fitted to a box ends inside it."""
    return (1 + c.SHOT_PUSH * t) / (1 + c.SHOT_PUSH * length)


def _ramp(h: int, w: int) -> np.ndarray:
    """0 at the top left of the fill gradient, 1 at the bottom right, turned LOOK_RAMP_DEG degrees."""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    s, k = math.sin(math.radians(c.LOOK_RAMP_DEG)), math.cos(math.radians(c.LOOK_RAMP_DEG))
    ramp: np.ndarray = np.clip(0.5 + ((y - h / 2) * k + (x - w / 2) * s) / (h * k + w * s), 0, 1)
    return ramp


def _smoothed(colour: np.ndarray, alpha: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """One 1-2-1 pass along rows and columns over the premultiplied picture, clear outside it; back as
    (colour, alpha) for mip_chain."""
    p = np.pad(np.dstack([colour * alpha[..., None], alpha]).astype(np.float32), ((1, 1), (1, 1), (0, 0)))
    p = 0.25 * (p[:-2] + 2 * p[1:-1] + p[2:])
    p = 0.25 * (p[:, :-2] + 2 * p[:, 1:-1] + p[:, 2:])
    a = p[..., 3]
    return p[..., :3] / np.where(a > 0, a, 1)[..., None], a


def tinted(sprite: Sprite, tint: str, part: str = "whole", smooth: bool = False) -> list[np.ndarray]:
    """The sprite's mip chain (toon.sprites.mip_chain) refilled for the look: ink LOOK_RGB["line"] on its
    line mask, elsewhere a two-stop LOOK_TINTS[tint] ramp at LOOK_RAMP_DEG (light at the top left), or
    flat LOOK_RGB["xray"] for tint "xray". Alpha is the sprite's (times the piece mask for part
    "piece", its complement for "main"). A part also has an ink line along the cut. With `smooth`,
    level 0 gets one 1-2-1 pass, so an enlarged sprite shows no stairs. Cached: the same arguments return
    the same list object. Raises ToonError for a tint not in LOOK_TINTS and not "xray",
    or a part not in sprites.PARTS."""
    if tint != "xray" and tint not in c.LOOK_TINTS:
        raise ToonError(f"unknown tint {tint!r}")
    if part not in sprites.PARTS:
        raise ToonError(f"unknown sprite part {part!r}")
    cached = _chains.setdefault(sprite, {})
    key = (tint, part, smooth)
    if key not in cached:
        if tint == "xray":
            fill = np.array(c.LOOK_RGB["xray"], np.float32)
        else:
            light, dark = (np.array(v, np.float32) for v in c.LOOK_TINTS[tint])
            fill = light + (dark - light) * _ramp(sprite.h, sprite.w)[..., None]
        alpha, line = sprite.alpha, sprite.line
        if part != "whole":
            mask = sprite.piece if part == "piece" else ~sprite.piece
            box_w, box_h = c.SHOT_SUBJECT_BOX
            ink_px = round(c.SHOT_LINE_PX * max(sprite.w / box_w, sprite.h / box_h))  # in sprite px
            line = line | (mask & ~sprites.erode(mask, max(1, ink_px)))
            alpha = alpha * mask
        colour = np.where(line[..., None], np.array(c.LOOK_RGB["line"], np.float32), fill)
        if smooth:
            colour, alpha = _smoothed(colour, alpha)
        cached[key] = sprites.mip_chain(colour, alpha)
    return cached[key]


def put(layer: Layer, sprite: Sprite, tint: str, centre: tuple[float, float], width: float,
        angle: float = 0.0, part: str = "whole", smooth: bool = False) -> None:
    """Draw `tinted(sprite, tint, part, smooth)` onto `layer` in place, `width` px wide (height to scale), its
    middle at `centre`, turned `angle` degrees. A width under 1 px draws nothing."""
    chain = tinted(sprite, tint, part, smooth)
    if width < 1:
        return
    r = math.radians(angle)
    lin = width / sprite.w * np.array([[math.cos(r), -math.sin(r)], [math.sin(r), math.cos(r)]])
    m = np.zeros((2, 3))
    m[:, :2] = lin
    m[:, 2] = np.array(centre) - lin @ np.array([sprite.w / 2, sprite.h / 2])
    sprites.draw(layer, chain, m)


def fit(sprite: Sprite, box_w: float, box_h: float) -> float:
    """The largest width at which the sprite fits a box_w x box_h box."""
    return float(min(box_w, box_h * sprite.w / sprite.h))


@cache
def _background(setting: str) -> np.ndarray:
    centre, edge = c.LOOK_SETTINGS[setting]
    y, x = np.mgrid[0 : c.HEIGHT, 0 : c.WIDTH].astype(np.float32)
    fx, fy = c.TOON_FOCUS
    k = np.clip(np.hypot((x - fx) / c.WIDTH, (y - fy) / c.HEIGHT) / c.LOOK_FALLOFF, 0, 1)[..., None]
    gradient: np.ndarray = np.array(centre, np.float32) * (1 - k) + np.array(edge, np.float32) * k
    return gradient


@cache
def _vignette() -> np.ndarray:
    y, x = np.mgrid[0 : c.HEIGHT, 0 : c.WIDTH].astype(np.float32)
    k = np.hypot(x / c.WIDTH - 0.5, y / c.HEIGHT - 0.5) / c.LOOK_FALLOFF
    shade: np.ndarray = (1 - c.LOOK_VIGNETTE * np.clip(k, 0, 1) ** 2)[..., None]
    return shade


@cache
def _noise() -> np.ndarray:
    rng = np.random.default_rng(c.LOOK_NOISE_SEED)
    table = rng.standard_normal((c.HEIGHT + c.LOOK_NOISE_MARGIN, c.WIDTH + c.LOOK_NOISE_MARGIN))
    noise: np.ndarray = (table * c.LOOK_GRAIN).astype(np.float32)
    return noise


@cache
def _motes() -> list[tuple[float, float, float, float]]:
    rng = random.Random(c.LOOK_DUST_SEED)
    r_lo, r_hi = c.LOOK_DUST_RADIUS
    s_lo, s_hi = c.LOOK_DUST_SPEED
    return [
        (rng.uniform(0, c.WIDTH), rng.uniform(0, c.HEIGHT), rng.uniform(r_lo, r_hi), rng.uniform(s_lo, s_hi))
        for _ in range(c.LOOK_DUST_COUNT)
    ]


def _dust(frame: np.ndarray, t: float) -> None:
    for x, y0, r, speed in _motes():
        y = (y0 - speed * t) % c.HEIGHT
        ya, yb = max(0, int(y - r)), min(c.HEIGHT, int(y + r) + 1)
        xa, xb = max(0, int(x - r)), min(c.WIDTH, int(x + r) + 1)
        yy, xx = np.mgrid[ya:yb, xa:xb]
        frame[ya:yb, xa:xb][(yy - y) ** 2 + (xx - x) ** 2 <= r * r] = c.LOOK_RGB["dust"]


def _drawn_box(layer: Layer) -> tuple[int, int, int, int] | None:
    """(y0, y1, x0, x1) of the rows and columns with any alpha, or None for a clear layer."""
    drawn = layer[..., 3] > 0
    rows, cols = np.nonzero(drawn.any(axis=1))[0], np.nonzero(drawn.any(axis=0))[0]
    if not len(rows):
        return None
    return int(rows[0]), int(rows[-1]) + 1, int(cols[0]), int(cols[-1]) + 1


def _over(frame: np.ndarray, layer: Layer) -> None:
    """Composite a premultiplied layer onto the frame in place, inside the layer's drawn rows and columns."""
    box = _drawn_box(layer)
    if box is None:
        return
    y0, y1, x0, x1 = box
    part = layer[y0:y1, x0:x1]
    frame[y0:y1, x0:x1] = frame[y0:y1, x0:x1] * (1 - part[..., 3:] / 255) + part[..., :3]


def _shadow(frame: np.ndarray, front: Layer) -> None:
    """The hard shadow of `front`: its alpha moved by LOOK_SHADOW_PX, darkening toward LOOK_RGB["shadow"]."""
    dx, dy = c.LOOK_SHADOW_PX
    box = _drawn_box(front)
    if box is None:
        return
    y0, y1, x0, x1 = box
    y1, x1 = min(y1, c.HEIGHT - dy), min(x1, c.WIDTH - dx)
    if y0 >= y1 or x0 >= x1:
        return
    k = (front[y0:y1, x0:x1, 3:] / 255) * c.LOOK_SHADOW_ALPHA
    dst = frame[y0 + dy : y1 + dy, x0 + dx : x1 + dx]
    dst[...] = dst * (1 - k) + np.array(c.LOOK_RGB["shadow"], np.float32) * k


def compose(picture: Picture, t: float, setting: str, dust: bool = False) -> np.ndarray:
    """The finished (HEIGHT, WIDTH, 3) uint8 frame at video time `t`. In order: the LOOK_SETTINGS
    [setting] radial gradient (centre colour at TOON_FOCUS, edge colour from LOOK_FALLOFF of the frame
    out); `picture.back` over it, no shadow; the hard shadow of `picture.front` (its alpha moved by
    LOOK_SHADOW_PX, darkening toward LOOK_RGB["shadow"] by LOOK_SHADOW_ALPHA); dust when asked
    (LOOK_DUST_*, positions a function of `t`), behind the front; `picture.front`; the vignette
    (LOOK_VIGNETTE); grain (LOOK_GRAIN, one plane added equally to R, G and B, its offset seeded from
    round(t x FPS)). A pure function: the same arguments give the same bytes. Raises ToonError for a
    setting not in LOOK_SETTINGS."""
    if setting not in c.LOOK_SETTINGS:
        raise ToonError(f"unknown setting {setting!r}")
    frame = _background(setting).copy()
    if picture.back is not None:
        _over(frame, picture.back)
    _shadow(frame, picture.front)
    if dust:
        _dust(frame, t)
    _over(frame, picture.front)
    frame *= _vignette()
    seed = max(0, round(t * c.FPS))
    oy, ox = np.random.default_rng(seed).integers(0, c.LOOK_NOISE_MARGIN, 2)
    frame += _noise()[oy : oy + c.HEIGHT, ox : ox + c.WIDTH, None]
    out: np.ndarray = np.clip(frame + 0.5, 0, 255).astype(np.uint8)
    return out

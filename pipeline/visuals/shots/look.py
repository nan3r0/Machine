"""The channel look in numpy (Phase 3h, task p3h-look; port of spike/shots/look.py and the act spike's
look pass). Flat cartoon fills with outlines, a hard drop shadow, a vignette and grain; no glow. Every
number and colour is a LOOK_* constant. Contract: signatures and docstrings are the Architect's.
"""

import numpy as np

from pipeline.visuals.shots.types import Layer, Picture
from pipeline.visuals.toon.sprites import Sprite


def new_layer() -> Layer:
    """A clear (all zero) layer of HEIGHT x WIDTH x 4 float32."""
    raise NotImplementedError


def pop(u: float) -> float:
    """The entrance curve: `u` clamped to 0 to 1, 0 at 0, 1 at 1, rising above 1 (back-ease overshoot)
    somewhere in between."""
    raise NotImplementedError


def shot_time(t: float, length: float) -> float:
    """The shot clock: t x max(1, SHOT_REVEAL_S / (CRITIC_FRAME_AT x length)). In a beat long enough it
    is t; in a shorter one it runs faster, so every reveal (all SHOT_* spans end by SHOT_REVEAL_S) is
    done by the beat's critic frame."""
    raise NotImplementedError


def push(t: float) -> float:
    """The slow camera push `t` seconds after the cut: 1 + SHOT_PUSH x t."""
    raise NotImplementedError


def tinted(sprite: Sprite, tint: str, part: str = "whole") -> list[np.ndarray]:
    """The sprite's mip chain (toon.sprites.mip_chain) refilled for the look: ink LOOK_RGB["line"] on its
    line mask, elsewhere a two-stop LOOK_TINTS[tint] ramp at LOOK_RAMP_DEG (light at the top left), or
    flat LOOK_RGB["xray"] for tint "xray". Alpha is the sprite's (times the piece mask for part
    "piece", its complement for "main"). Cached: the same arguments return the same list object.
    Raises ToonError for a tint not in LOOK_TINTS and not "xray", or a part not in sprites.PARTS."""
    raise NotImplementedError


def put(layer: Layer, sprite: Sprite, tint: str, centre: tuple[float, float], width: float,
        angle: float = 0.0, part: str = "whole") -> None:
    """Draw `tinted(sprite, tint, part)` onto `layer` in place, `width` px wide (height to scale), its
    middle at `centre`, turned `angle` degrees. A width under 1 px draws nothing."""
    raise NotImplementedError


def fit(sprite: Sprite, box_w: float, box_h: float) -> float:
    """The largest width at which the sprite fits a box_w x box_h box."""
    raise NotImplementedError


def compose(picture: Picture, t: float, setting: str, dust: bool = False) -> np.ndarray:
    """The finished (HEIGHT, WIDTH, 3) uint8 frame at video time `t`. In order: the LOOK_SETTINGS
    [setting] radial gradient (centre colour at TOON_FOCUS, edge colour from LOOK_FALLOFF of the frame
    out); `picture.back` over it, no shadow; the hard shadow of `picture.front` (its alpha moved by
    LOOK_SHADOW_PX, darkening toward LOOK_RGB["shadow"] by LOOK_SHADOW_ALPHA); dust when asked
    (LOOK_DUST_*, positions a function of `t`), behind the front; `picture.front`; the vignette
    (LOOK_VIGNETTE); grain (LOOK_GRAIN, one plane added equally to R, G and B, its offset seeded from
    round(t x FPS)). A pure function: the same arguments give the same bytes. Raises ToonError for a
    setting not in LOOK_SETTINGS."""
    raise NotImplementedError

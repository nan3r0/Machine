"""Toon sprite layer: the keyed sprites of every frame as RGBA for compose's stdin (contract;
p3g-compose-toon implements it).

The spike's render.py at e2c22e7 (layer_frames, Scene.draw_layer, _draw_shadow, _draw_inst, rot2,
affine, straight_bytes), at full size: the spike's LAYER_DIV is gone (p3g-speed may ask for it back).
A layer is a float32 array (HEIGHT, WIDTH, 4) of premultiplied RGBA, 0 to 255, drawn with
`sprites.draw`. Shadows use one `sprites.shadow_chain()`, built once per process.

The water line drawn here (below) is not an ASS line, so checks.check_lines never sees it; it stays
out of the headline band because `Scene.water_clear` refuses a camera that lifts the water line into
the text (the scene owns that rule).
"""

from collections.abc import Iterator

import numpy as np

from pipeline.visuals.toon.scene import Scene
from pipeline.visuals.toon.types import Cam, Pt


def affine(origin: Pt, size: float, rot: float, anchor: Pt, cam: Cam) -> np.ndarray:
    """The 2 x 3 map from sprite px to layer px: sprite point `anchor` lands on world point `origin`,
    scaled by `size` (world px per sprite px) x cam.z, turned `rot` rad (clockwise on screen) about
    `anchor`, then placed by the camera."""
    raise NotImplementedError("p3g-compose-toon")


def draw_frame(scenes: list[Scene], k: int) -> np.ndarray:
    """Frame `k`'s layer. Clear when no scene has a camera for `k` or the scene's globe shows at k / FPS.
    Otherwise, with the scene's camera for `k` and t = k / FPS, place by place in TOON_PLACES order:
    - before "on_water" in a water scene, the water line: full-width rows in TOON_RGB["line"], opaque,
      w = effects.line_w(TOON_LINE_PX, z) wide, rows int(y - w / 2) to that + max(1, round(w)) (those
      inside the frame), y being TOON_WATER_Y through the camera. The width cap is the one delta from
      the spike, which grew the row with the zoom (owner T3);
    - the instances of that place's members with a state at t and scale over 0.01, in member then
      instance order: first all their shadows, then all their bodies.
    A shadow is drawn for a place in TOON_SHADOW_PLACES, outside a grid scene, and not for the ghost
    tone: the shadow chain centred on (state x, instance y), TOON_SHADOW_W x the member's foot width x
    the state's scale wide, unturned. A body is `Sprite.mips(tone, "whole", crack)` anchored at its
    bottom centre on (state x, state y), turned by the state's rot. With a crack piece the body is
    drawn as part "main" and part "piece" at SPRITE_CRACK_STEPS stages; the piece turns a further
    tilt about the sprite's (pivot_x, h) and drops `drop` world px."""
    raise NotImplementedError("p3g-compose-toon")


def frames(scenes: list[Scene], n_frames: int) -> Iterator[bytes]:
    """`straight_bytes(draw_frame(scenes, k))` for k in 0 to n_frames - 1: exactly n_frames frames of
    WIDTH x HEIGHT x 4 bytes, whatever the scenes' windows cover."""
    raise NotImplementedError("p3g-compose-toon")


def straight_bytes(layer: np.ndarray) -> bytes:
    """The premultiplied `layer` as straight-alpha RGBA uint8 bytes, row by row: values clipped to 0 to
    255; a pixel with alpha 0 stays all 0 and one at alpha 255 keeps its colour; only the soft edge
    (alpha over 0 and under 254.5) is divided by alpha / 255, capped at 255. FFmpeg's overlay blends
    straight alpha, so a clear pixel stays clear over the yuv background."""
    raise NotImplementedError("p3g-compose-toon")


def knock_times(scenes: list[Scene]) -> list[float]:
    """Every member's `taps` across `scenes`, sorted: one knock sound each (compose mixes them)."""
    raise NotImplementedError("p3g-compose-toon")

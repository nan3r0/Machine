"""Toon sprite layer: the keyed sprites of every frame as RGBA for compose's stdin.

The spike's render.py at e2c22e7 (layer_frames, Scene.draw_layer, _draw_shadow, _draw_inst, rot2,
affine, straight_bytes), at full size: the spike's LAYER_DIV is gone (p3g-speed may ask for it back).
A layer is a float32 array (HEIGHT, WIDTH, 4) of premultiplied RGBA, 0 to 255, drawn with
`sprites.draw`. Shadows use one `sprites.shadow_chain()`, built once per process.

The water line drawn here (below) is not an ASS line, so checks.check_lines never sees it; it stays
out of the headline band because `Scene.water_clear` refuses a camera that lifts the water line into
the text (the scene owns that rule).
"""

import math
from collections.abc import Iterator
from functools import cache

import numpy as np

from pipeline import constants as c
from pipeline.visuals.toon import sprites
from pipeline.visuals.toon.effects import line_w
from pipeline.visuals.toon.layout import Inst, Member, State, state
from pipeline.visuals.toon.scene import Scene
from pipeline.visuals.toon.types import Cam, Pt


def _rot2(r: float) -> np.ndarray:
    return np.array([[math.cos(r), -math.sin(r)], [math.sin(r), math.cos(r)]])


def affine(origin: Pt, size: float, rot: float, anchor: Pt, cam: Cam) -> np.ndarray:
    """The 2 x 3 map from sprite px to layer px: sprite point `anchor` lands on world point `origin`,
    scaled by `size` (world px per sprite px) x cam.z, turned `rot` rad (clockwise on screen) about
    `anchor`, then placed by the camera."""
    lin = _rot2(rot) * size * cam.z
    off = np.asarray(cam(*origin)) - lin @ np.asarray(anchor)
    return np.hstack([lin, off[:, None]])


@cache
def _shadow() -> list[np.ndarray]:
    return sprites.shadow_chain()


def _draw_water(layer: np.ndarray, cam: Cam) -> None:
    w = line_w(c.TOON_LINE_PX, cam.z)
    top = int(cam(0.0, c.TOON_WATER_Y)[1] - w / 2)
    layer[max(0, top) : max(0, top + max(1, round(w)))] = (*sprites.rgb(c.TOON_RGB["line"]), 255)


def _draw_shadow(layer: np.ndarray, m: Member, inst: Inst, s: State, cam: Cam) -> None:
    w, h = c.SPRITE_SHADOW_SIZE
    size = c.TOON_SHADOW_W * m.foot(inst) * s.scale / w
    sprites.draw(layer, _shadow(), affine((s.x, inst.y), size, 0.0, (w / 2, h / 2), cam))


def _draw_body(layer: np.ndarray, m: Member, inst: Inst, s: State, cam: Cam) -> None:
    sp = m.sprite
    size = inst.height * s.scale / sp.h  # world px per sprite px
    anchor = (sp.w / 2, float(sp.h))
    if s.piece is None:
        sprites.draw(layer, sp.mips(s.tone, "whole", s.crack), affine((s.x, s.y), size, s.rot, anchor, cam))
        return
    steps = c.SPRITE_CRACK_STEPS
    sprites.draw(layer, sp.mips(s.tone, "main", steps), affine((s.x, s.y), size, s.rot, anchor, cam))
    tilt, drop = s.piece
    pivot = (sp.pivot_x, float(sp.h))
    dx, dy = _rot2(s.rot) * size @ (np.asarray(pivot) - np.asarray(anchor))
    origin = (s.x + dx, s.y + dy + drop)
    sprites.draw(layer, sp.mips(s.tone, "piece", steps), affine(origin, size, s.rot + tilt, pivot, cam))


def _draw_place(layer: np.ndarray, scene: Scene, place: str, t: float, cam: Cam) -> None:
    shown = [
        (m, inst, s)
        for m in scene.members
        if m.place == place
        for i, inst in enumerate(m.insts)
        if (s := state(m, i, t)) is not None and s.scale > 0.01
    ]
    if place in c.TOON_SHADOW_PLACES and not scene.grid:
        for m, inst, s in shown:
            if s.tone != "ghost":
                _draw_shadow(layer, m, inst, s, cam)
    for m, inst, s in shown:
        _draw_body(layer, m, inst, s, cam)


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
    layer = np.zeros((c.HEIGHT, c.WIDTH, 4), np.float32)
    scene = next((sc for sc in scenes if k in sc.cams), None)
    t = k / c.FPS
    if scene is None or scene.globe_on(t):
        return layer
    cam = scene.cams[k]
    for place in c.TOON_PLACES:
        if place == "on_water" and scene.water:
            _draw_water(layer, cam)
        _draw_place(layer, scene, place, t, cam)
    return layer


def frames(scenes: list[Scene], n_frames: int) -> Iterator[bytes]:
    """`straight_bytes(draw_frame(scenes, k))` for k in 0 to n_frames - 1: exactly n_frames frames of
    WIDTH x HEIGHT x 4 bytes, whatever the scenes' windows cover."""
    for k in range(n_frames):
        yield straight_bytes(draw_frame(scenes, k))


def straight_bytes(layer: np.ndarray) -> bytes:
    """The premultiplied `layer` as straight-alpha RGBA uint8 bytes, row by row: values clipped to 0 to
    255; a pixel with alpha 0 stays all 0 and one at alpha 255 keeps its colour; only the soft edge
    (alpha over 0 and under 254.5) is divided by alpha / 255, capped at 255. FFmpeg's overlay blends
    straight alpha, so a clear pixel stays clear over the yuv background."""
    out = np.clip(layer, 0, 255)
    edge = (out[..., 3] > 0) & (out[..., 3] < 254.5)
    px = out[edge]
    px[:, :3] *= 255 / px[:, 3:]
    out[edge] = np.minimum(px, 255)
    data: bytes = out.astype(np.uint8).tobytes()
    return data


def knock_times(scenes: list[Scene]) -> list[float]:
    """Every member's `taps` across `scenes`, sorted: one knock sound each (compose mixes them)."""
    return sorted(t for sc in scenes for m in sc.members for t in m.taps)

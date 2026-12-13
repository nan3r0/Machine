"""Toon sprites: keying Flux line art, the key checks, and sampling a sprite into the sprite layer
(task p3g-sprites; port of spike/toon/sprites.py at e2c22e7 without the glyphs and palettes B and C).

Keying is numpy on the decoded RGB, so every step but `decode` runs on a synthetic image. A sprite is
stored as an alpha and a line mask; its colour variants (plain, accent, theory ghost, crack stages)
are made from those with TOON_RGB and cached with their mip levels. There is no fallback: a sprite
that fails a key check raises ToonError (owner T2 2026-12-08).

Rules the locked tests read (tests/visuals/toon/test_sprites.py):
- Images are float32 RGB arrays of shape (h, w, 3), values 0 to 255. Alphas are float32 0 to 1, line
  masks bool, both (h, w).
- Layers and mip levels are premultiplied RGBA float32, 0 to 255, shape (h, w, 4).
- Every number comes from pipeline.constants (SPRITE_*, TOON_RGB).
"""

from dataclasses import dataclass
from pathlib import Path

import numpy as np

TONES = ("plain", "accent", "ghost")
PARTS = ("whole", "main", "piece")
CHECKS = ("border", "opaque_share", "residue", "rim_ink")


@dataclass(frozen=True)
class KeyReport:
    """What `key` measured. `key` is the sampled key colour as 6 upper-case hex digits. `failures`
    names the failed checks, in CHECKS order; the sprite passes when it is empty."""

    key: str
    border_opaque_px: int
    opaque_share: float
    residue_share: float
    rim_ink: float
    failures: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return not self.failures


def rgb(hex6: str) -> np.ndarray:
    """float32 array of the three channels of a 6-digit hex colour."""
    raise NotImplementedError("p3g-sprites")


def erode(mask: np.ndarray, px: int) -> np.ndarray:
    """`mask` shrunk by `px` 4-neighbour (cross) steps. Pixels outside the image do not erode, so a
    mask touching the image edge keeps it (the spike's rule, which keying relies on)."""
    raise NotImplementedError("p3g-sprites")


def decode(jpeg: Path) -> np.ndarray:
    """The RGB image of a JPEG, decoded by FFmpeg (argument list, no shell, `-nostdin`, rgb24 raw out,
    SPRITE_DECODE_TIMEOUT_S). Raises ToonError when FFmpeg fails or the byte count is not w x h x 3."""
    raise NotImplementedError("p3g-sprites")


def background(img: np.ndarray) -> np.ndarray:
    """bool mask of the key plus any frame, card or vignette round it, grown from the image edge:
    first through white or grey (a frame), then through coloured pixels only (the key or a card), so
    it never walks from a coloured key into the subject's white fill. Ink (luma under
    SPRITE_LINE_LUMA) is never background. Growth seeds only at edge pixels near the edge's median
    colour, so a subject cut by the edge is not grown into."""
    raise NotImplementedError("p3g-sprites")


def key(img: np.ndarray) -> tuple[np.ndarray, np.ndarray, KeyReport]:
    """(alpha, line mask, report) of line art on any flat background.

    The key colour K is sampled where the background meets the subject; when K is white or grey and
    a coloured card lies just inside it, the card is the key. A coloured K is also keyed everywhere by
    its chroma share (SPRITE_KEY_CLEAR, SPRITE_KEY_SOLID), which clears enclosed pockets and soft
    edges and drives the despill; a white or grey K is keyed only where grown, so white fill
    survives. Alpha is eroded 1 px against JPEG fringes. The four checks are SPRITE_RING (border),
    SPRITE_OPAQUE_SHARE, SPRITE_RESIDUE_T with SPRITE_RESIDUE_MAX (residue, inside the 2 px rim only:
    a JPEG chroma fringe on the rim passes, a key-tinted pocket inside fails) and SPRITE_RIM_INK_MIN
    (an unkeyed card has no ink on its rim). Deterministic."""
    raise NotImplementedError("p3g-sprites")


def crop(alpha: np.ndarray, line: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Both arrays cropped to the pixels with alpha over 0.05, plus SPRITE_CROP_PAD px each side where
    the image has them."""
    raise NotImplementedError("p3g-sprites")


def mip_chain(colour: np.ndarray, a: np.ndarray) -> list[np.ndarray]:
    """Premultiplied RGBA of `colour` (h, w, 3) at alpha `a` (h, w): level 0, then each level the 2 x 2
    box mean of the one before (odd last rows and columns dropped) while the shorter side is over
    SPRITE_MIP_MIN_PX. Every level is padded with a 1 px clear border for sampling."""
    raise NotImplementedError("p3g-sprites")


def shadow_chain() -> list[np.ndarray]:
    """mip_chain of a soft ellipse SPRITE_SHADOW_SIZE px in TOON_RGB["shadow"], its alpha
    SPRITE_SHADOW_ALPHA x clip(1 - r^2, 0, 1)^2 with r the normalised distance from the centre."""
    raise NotImplementedError("p3g-sprites")


def crack_split(alpha: np.ndarray, seed: str) -> tuple[list[np.ndarray], np.ndarray]:
    """(stages, piece) of the crack, seeded from `seed` (the cast id) so it is the same every run.
    The crack x starts at SPRITE_CRACK_X of the width and moves SPRITE_CRACK_SEGMENTS times by up to
    SPRITE_CRACK_JITTER of the width, kept in SPRITE_CRACK_X_RANGE, interpolated over the rows.
    `stages` holds SPRITE_CRACK_STEPS bool masks, stage k the band within max(2, w x
    SPRITE_CRACK_BAND) px of the crack down to row h x (k + 1) / SPRITE_CRACK_STEPS, where alpha is
    over 0.3; each stage contains the one before. `piece` is the bool mask right of the crack."""
    raise NotImplementedError("p3g-sprites")


class Sprite:
    """A keyed, cropped sprite whose origin is its bottom centre.

    Attributes: alpha, line, h, w; `stages` and `piece` from crack_split(alpha, seed); `pivot_x`, the
    column of the piece's first pixel in the bottom row (the piece tilts about it); `piece_x0`, the
    piece's leftmost column; `foot_w`, the opaque width of the bottom SPRITE_FOOT_ROWS share of rows
    (w when none is opaque), where it touches the ground."""

    def __init__(self, alpha: np.ndarray, line: np.ndarray, seed: str) -> None:
        raise NotImplementedError("p3g-sprites")

    def mips(self, tone: str, part: str = "whole", crack: int = 0) -> list[np.ndarray]:
        """The cached mip_chain of one variant. Ink is TOON_RGB["line"] (["ghost"] for the ghost tone)
        over the line mask plus the first `crack` crack stages (capped at SPRITE_CRACK_STEPS); fill
        is TOON_RGB["accent"] for the accent tone, else TOON_RGB["fill"]. Alpha is the sprite's,
        times SPRITE_GHOST_ALPHA for the ghost tone, times the piece mask for part "piece" and its
        complement for "main". The same arguments return the same list object. Raises ValueError for a
        tone not in TONES or a part not in PARTS."""
        raise NotImplementedError("p3g-sprites")


def load(jpeg: Path, cast_id: str) -> tuple[Sprite, KeyReport]:
    """The cast member's sprite from its paint-job JPEG: decode, key, then crop. Raises ToonError
    naming the cast id when the file is missing and, with the failed checks and their values, when the
    key report fails. Calls `decode` through this module."""
    raise NotImplementedError("p3g-sprites")


def draw(layer: np.ndarray, chain: list[np.ndarray], m: np.ndarray) -> None:
    """Composite a sprite over `layer` in place ("over", premultiplied) with the 2 x 3 affine `m` from
    level-0 sprite px to layer px. Samples bilinearly, pixel centres at +0.5, from the mip level
    floor(log2(1 / scale)) (level 0 when scale is 1 or more, the last level at most), scale being the
    square root of |det| of m's 2 x 2 part. Samples outside the sprite read its clear 1 px pad, so
    an edge-opaque sprite never smears past its box (the spike clamped onto the last column; a
    cropped sprite hid it). Within 2 px outside the transformed box only a fringe under alpha 1
    of 255 may appear, and nothing further; a box wholly off the layer changes nothing. Rotation and
    shear are allowed."""
    raise NotImplementedError("p3g-sprites")

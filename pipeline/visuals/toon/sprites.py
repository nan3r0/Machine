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

import math
import random
import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from pipeline import constants as c
from pipeline.visuals import flux_cf
from pipeline.visuals.toon.types import ToonError

TONES = ("plain", "accent", "ghost")
PARTS = ("whole", "main", "piece")
CHECKS = ("border", "opaque_share", "residue", "rim_ink", "hollow")
# FFmpeg counts -max_pixels on the width rounded up to its buffer alignment, at most 64 (AVX-512 builds),
# so a plain w x h would refuse a valid 660 px wide JPEG.
_FFMPEG_ALIGN = 64


@dataclass(frozen=True)
class KeyReport:
    """What `key` measured. `key` is the sampled key colour as 6 upper-case hex digits. `failures`
    names the failed checks, in CHECKS order; the sprite passes when it is empty. `hollow_share` is the
    share of opaque pixels that are ink strokes with nothing beside them."""

    key: str
    border_opaque_px: int
    opaque_share: float
    residue_share: float
    rim_ink: float
    failures: tuple[str, ...]
    hollow_share: float = 0.0

    @property
    def ok(self) -> bool:
        return not self.failures


def rgb(hex6: str) -> np.ndarray:
    """float32 array of the three channels of a 6-digit hex colour."""
    return np.array([int(hex6[k : k + 2], 16) for k in (0, 2, 4)], np.float32)


def erode(mask: np.ndarray, px: int) -> np.ndarray:
    """`mask` shrunk by `px` 4-neighbour (cross) steps. Pixels outside the image do not erode, so a
    mask touching the image edge keeps it (the spike's rule, which keying relies on)."""
    out = mask.copy()
    for _ in range(px):
        m = out.copy()
        m[1:] &= out[:-1]
        m[:-1] &= out[1:]
        m[:, 1:] &= out[:, :-1]
        m[:, :-1] &= out[:, 1:]
        out = m
    return out


def decode(jpeg: Path) -> np.ndarray:
    """The RGB image of a JPEG, decoded by FFmpeg (argument list, no shell, `-nostdin`, rgb24 raw out,
    SPRITE_DECODE_TIMEOUT_S; one frame of about the header's size at most, since the output is held in
    memory). Raises ToonError when FFmpeg fails or the byte count is not w x h x 3."""
    try:
        w, h = flux_cf.image_size(jpeg.read_bytes())
        max_pixels = math.ceil(w / _FFMPEG_ALIGN) * _FFMPEG_ALIGN * h
        args = ["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error"]
        args += ["-max_pixels", str(max_pixels), "-i", str(jpeg), "-frames:v", "1"]
        args += ["-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        run = subprocess.run(args, capture_output=True, timeout=c.SPRITE_DECODE_TIMEOUT_S, check=True)
    except (OSError, flux_cf.FluxError, subprocess.SubprocessError) as error:
        raise ToonError(f"cannot decode {jpeg.name}: {error}") from error
    if len(run.stdout) != w * h * 3:
        raise ToonError(f"cannot decode {jpeg.name}: {len(run.stdout)} bytes for {w}x{h}")
    return np.frombuffer(run.stdout, np.uint8).reshape(h, w, 3).astype(np.float32)


def _luma(img: np.ndarray) -> np.ndarray:
    return img @ np.array(c.SPRITE_LUMA_WEIGHTS, np.float32)


def _spread(ids: np.ndarray, reached: np.ndarray) -> np.ndarray:
    hit = np.zeros(int(ids.max()) + 1, bool)
    hit[ids[reached]] = True
    spread: np.ndarray = hit[ids]
    return spread


def _grow(img: np.ndarray | None, seeds: np.ndarray, allowed: np.ndarray) -> np.ndarray:
    """`allowed` pixels joined to `seeds` by neighbour steps (with `img`, only steps of at most
    SPRITE_KEY_STEP_MAX), grown along whole runs of rows and columns, so it converges in a few passes."""
    h, w = allowed.shape
    step = c.SPRITE_KEY_STEP_MAX
    row_start = ~allowed
    row_start[:, 0] = True
    row_start[:, 1:] |= ~allowed[:, :-1]
    col_start = ~allowed.T
    col_start[:, 0] = True
    col_start[:, 1:] |= ~allowed.T[:, :-1]
    if img is not None:
        row_start[:, 1:] |= np.abs(np.diff(img, axis=1)).max(-1) > step
        col_start[:, 1:] |= (np.abs(np.diff(img, axis=0)).max(-1) > step).T
    row_ids = np.cumsum(row_start.ravel()).reshape(h, w)
    col_ids = np.cumsum(col_start.ravel()).reshape(w, h).T
    reached: np.ndarray = seeds & allowed
    while True:
        grown: np.ndarray = _spread(col_ids, _spread(row_ids, reached)) & allowed
        if (grown == reached).all():
            return grown
        reached = grown


def background(img: np.ndarray) -> np.ndarray:
    """bool mask of the key plus any frame, card or vignette round it, grown from the image edge:
    first through white or grey (a frame), then through coloured pixels only (the key or a card), so
    it never walks from a coloured key into the subject's white fill. Ink (luma under
    SPRITE_LINE_LUMA) is never background. Growth seeds only at edge pixels near the edge's median
    colour, so a subject cut by the edge is not grown into."""
    h, w = img.shape[:2]
    ink = _luma(img) < c.SPRITE_LINE_LUMA
    coloured = np.ptp(img, axis=-1) > c.SPRITE_KEY_CHROMA / 2
    ring = np.zeros((h, w), bool)
    ring[[0, -1]] = True
    ring[:, [0, -1]] = True
    off_median = np.abs(img - np.median(img[ring], axis=0)).max(-1)
    seeds = ring & (off_median <= 2 * c.SPRITE_KEY_STEP_MAX)
    frame = _grow(img, seeds, ~ink & ~coloured)
    grown: np.ndarray = frame | _grow(img, seeds | frame, ~ink & (coloured | frame))
    return grown


def _dilate(mask: np.ndarray, px: int) -> np.ndarray:
    return ~erode(~mask, px)


def _behind(open_px: np.ndarray, seeds: np.ndarray, px: int) -> np.ndarray:
    """The `open_px` areas that `seeds` reach only through gaps of at most 2 x `px`, or not at all."""
    core = erode(open_px, px)
    behind: np.ndarray = _dilate(core & ~_grow(None, seeds, core), px)
    return behind


def _flood(keyed: np.ndarray, ink: np.ndarray, seeds: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(flooded, enclosed). `flooded`: the light `keyed` pixels the background reaches from `seeds`,
    a gap of up to 2 x SPRITE_GAP_PX counting as closed. `enclosed`: the other `keyed` pixels, green
    the painter put inside the subject, with its soft rim against the ink. The outer edge's own soft
    rim and the dark keyed pixels beside `flooded` are in neither."""
    open_px = keyed & ~ink
    plug = _behind(open_px, seeds, c.SPRITE_GAP_PX)
    flooded = _grow(None, seeds, open_px & ~plug)
    rim = _dilate(flooded, c.SPRITE_EDGE_PX)
    pocket = keyed & ~flooded & ~(ink & rim)
    return flooded, pocket | (_dilate(pocket, c.SPRITE_EDGE_PX) & ~rim)


def _leak(img: np.ndarray, flooded: np.ndarray, tinted: np.ndarray, bg: np.ndarray,
          seeds: np.ndarray) -> np.ndarray:
    """The painted areas the background flooded: tinted `flooded` pixels off the background's colour
    by more than SPRITE_KEY_STEP_MAX that lie behind a gap of at most 2 x SPRITE_LEAK_PX or that
    `background` did not grow into. Background seen between two legs has the background's colour, so
    it is none."""
    behind = _behind(flooded, seeds, c.SPRITE_LEAK_PX)
    plain = flooded & tinted & ~behind  # the colour away from the gap: a leak bends the sampled key
    if not plain.any():
        return np.zeros_like(flooded)
    off = np.abs(img - np.median(img[plain], axis=0)).max(-1) > c.SPRITE_KEY_STEP_MAX
    return erode(flooded & tinted & off & (behind | ~bg), 2)


def key(img: np.ndarray) -> tuple[np.ndarray, np.ndarray, KeyReport]:
    """(alpha, line mask, report) of line art on any flat background.

    The key colour K is sampled where the background meets the subject; when K is white or grey and
    a coloured card lies just inside it, the card is the key. A coloured K is also keyed by its chroma
    share (SPRITE_KEY_CLEAR, SPRITE_KEY_SOLID), which clears soft edges and drives the despill, but only
    where the background reaches: K or a tint of it that the drawing encloses is fill (opaque, no
    line), dark green in there is line, and a gap of up to 2 x SPRITE_GAP_PX counts as closed. A true
    hole (a ring, a handle) is filled too, since the painter's green looks the same in both. A white
    or grey K is keyed only where grown, so white fill survives. Alpha is eroded 1 px against JPEG
    fringes. The five checks are SPRITE_RING (border), SPRITE_OPAQUE_SHARE,
    SPRITE_RESIDUE_T with SPRITE_RESIDUE_MAX (residue: tint left inside the 2 px rim, or a painted area
    the background flooded through a wider gap), SPRITE_RIM_INK_MIN (an unkeyed card has no ink on its
    rim) and SPRITE_HOLLOW_MAX (hollow: an outline whose inside was cleared). Raises ToonError when
    there is no background to key (an ink-dark image edge). Deterministic."""
    bg = background(img)
    if not bg.any():
        raise ToonError("no background to key: the image edge is ink-dark")
    k = _key_colour(img, bg)
    chroma_k = (k - k.mean()).astype(np.float32)
    t = np.zeros(bg.shape, np.float32)
    ink = _luma(img) < c.SPRITE_LINE_LUMA
    tinted = enclosed = leak = np.zeros(bg.shape, bool)
    if np.ptp(k) > c.SPRITE_KEY_CHROMA:
        t = (img - img.mean(-1, keepdims=True)) @ chroma_k / float(chroma_k @ chroma_k)
        tinted = t > c.SPRITE_RESIDUE_T
        seeds = bg.copy()
        seeds[1:-1, 1:-1] = False  # flood from the image edge only
        flooded, enclosed = _flood(tinted | bg, ink, seeds)
        leak = _leak(img, flooded, tinted, bg, seeds)
    ramp = (c.SPRITE_KEY_CLEAR - t) / (c.SPRITE_KEY_CLEAR - c.SPRITE_KEY_SOLID)
    alpha = np.where(enclosed, 1.0, np.where(bg, 0.0, np.clip(ramp, 0, 1)))
    solid = erode(alpha > 0.5, 1)
    alpha = np.where(solid, alpha, 0.0).astype(np.float32)
    despilled = _luma(img - np.clip(t, 0, 1)[..., None] * chroma_k)
    # inside the subject green stands for white, and a despilled dark key would read as ink
    line = np.where(enclosed, ink, despilled < c.SPRITE_LINE_LUMA)
    return alpha, line, _check(k, tinted & ~enclosed, leak, alpha > 0.5, line)


def _key_colour(img: np.ndarray, bg: np.ndarray) -> np.ndarray:
    edge = bg & ~erode(bg, 2)
    edge[[0, -1]] = False
    edge[:, [0, -1]] = False
    k: np.ndarray = np.median(img[edge if edge.any() else bg], axis=0)
    if np.ptp(k) > c.SPRITE_KEY_CHROMA:
        return k
    # a white frame: a coloured card just inside it is the key
    inner = erode(~bg, 3) & ~erode(~bg, 8) & (_luma(img) >= c.SPRITE_LINE_LUMA)
    k_in: np.ndarray = np.median(img[inner], axis=0) if inner.any() else k
    return k_in if np.ptp(k_in) > c.SPRITE_KEY_CHROMA else k


def _check(k: np.ndarray, tinted: np.ndarray, leak: np.ndarray, opaque: np.ndarray,
           line: np.ndarray) -> KeyReport:
    h, w = opaque.shape
    ring = max(2, int(c.SPRITE_RING * min(h, w)))
    border = np.ones((h, w), bool)
    border[ring:-ring, ring:-ring] = False
    inner = erode(opaque, 2)
    rim = opaque & ~inner
    border_px = int((opaque & border).sum())
    share = round(float(opaque.mean()), 4)
    # inside the rim only: JPEG chroma fringe on the rim is not an unkeyed pocket
    residue = round(float(((inner & tinted) | leak).sum() / max(1, int(inner.sum()))), 4)
    rim_ink = round(float((line & rim).sum() / max(1, int(rim.sum()))), 4)
    stroke = opaque & line & ~_dilate(erode(opaque, c.SPRITE_STROKE_PX), c.SPRITE_STROKE_PX)
    hollow = round(float(stroke.sum() / max(1, int(opaque.sum()))), 4)
    low, high = c.SPRITE_OPAQUE_SHARE
    failed = (
        border_px != 0,
        not low <= share <= high,
        residue >= c.SPRITE_RESIDUE_MAX,
        rim_ink < c.SPRITE_RIM_INK_MIN,
        hollow >= c.SPRITE_HOLLOW_MAX,
    )
    return KeyReport(
        key="".join(f"{round(float(v)):02X}" for v in k),
        border_opaque_px=border_px,
        opaque_share=share,
        residue_share=residue,
        rim_ink=rim_ink,
        failures=tuple(name for name, bad in zip(CHECKS, failed, strict=True) if bad),
        hollow_share=hollow,
    )


def crop(alpha: np.ndarray, line: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Both arrays cropped to the pixels with alpha over 0.05, plus SPRITE_CROP_PAD px each side where
    the image has them."""
    ys, xs = np.nonzero(alpha > 0.05)
    pad = c.SPRITE_CROP_PAD
    y0, y1 = max(0, ys.min() - pad), min(alpha.shape[0], ys.max() + 1 + pad)
    x0, x1 = max(0, xs.min() - pad), min(alpha.shape[1], xs.max() + 1 + pad)
    return alpha[y0:y1, x0:x1], line[y0:y1, x0:x1]


def mip_chain(colour: np.ndarray, a: np.ndarray) -> list[np.ndarray]:
    """Premultiplied RGBA of `colour` (h, w, 3) at alpha `a` (h, w): level 0, then each level the 2 x 2
    box mean of the one before (odd last rows and columns dropped) while the shorter side is over
    SPRITE_MIP_MIN_PX. Every level is padded with a 1 px clear border for sampling."""
    chain = [np.concatenate([colour * a[..., None], 255 * a[..., None]], axis=2).astype(np.float32)]
    while min(chain[-1].shape[:2]) > c.SPRITE_MIP_MIN_PX:
        p = chain[-1][: chain[-1].shape[0] // 2 * 2, : chain[-1].shape[1] // 2 * 2]
        chain.append(0.25 * (p[0::2, 0::2] + p[1::2, 0::2] + p[0::2, 1::2] + p[1::2, 1::2]))
    return [np.pad(level, ((1, 1), (1, 1), (0, 0))) for level in chain]


def shadow_chain() -> list[np.ndarray]:
    """mip_chain of a soft ellipse SPRITE_SHADOW_SIZE px in TOON_RGB["shadow"], its alpha
    SPRITE_SHADOW_ALPHA x clip(1 - r^2, 0, 1)^2 with r the normalised distance from the centre."""
    w, h = c.SPRITE_SHADOW_SIZE
    x = (np.arange(w, dtype=np.float32) + 0.5) / w * 2 - 1
    y = (np.arange(h, dtype=np.float32) + 0.5) / h * 2 - 1
    r2 = x[None, :] ** 2 + y[:, None] ** 2
    a = c.SPRITE_SHADOW_ALPHA * np.clip(1 - r2, 0, 1) ** 2
    return mip_chain(np.broadcast_to(rgb(c.TOON_RGB["shadow"]), (h, w, 3)), a)


def crack_split(alpha: np.ndarray, seed: str) -> tuple[list[np.ndarray], np.ndarray]:
    """(stages, piece) of the crack, seeded from `seed` (the cast id) so it is the same every run.
    The crack x starts at SPRITE_CRACK_X of the width and moves SPRITE_CRACK_SEGMENTS times by up to
    SPRITE_CRACK_JITTER of the width, kept in SPRITE_CRACK_X_RANGE, interpolated over the rows.
    `stages` holds SPRITE_CRACK_STEPS bool masks, stage k the band within max(2, w x
    SPRITE_CRACK_BAND) px of the crack down to row h x (k + 1) / SPRITE_CRACK_STEPS, where alpha is
    over 0.3; each stage contains the one before. `piece` is the bool mask right of the crack."""
    h, w = alpha.shape
    rng = random.Random(seed)
    low, high = c.SPRITE_CRACK_X_RANGE
    xs = [c.SPRITE_CRACK_X * w]
    for _ in range(c.SPRITE_CRACK_SEGMENTS):
        step = rng.uniform(-c.SPRITE_CRACK_JITTER, c.SPRITE_CRACK_JITTER) * w
        xs.append(min(high * w, max(low * w, xs[-1] + step)))
    ys = np.arange(h)
    crack_x = np.interp(ys, np.linspace(0, h - 1, len(xs)), xs)
    cols = np.arange(w)[None, :]
    piece = cols > crack_x[:, None]
    band = np.abs(cols - crack_x[:, None]) <= max(2.0, w * c.SPRITE_CRACK_BAND)
    count = c.SPRITE_CRACK_STEPS
    stages = [band & (ys[:, None] <= h * (k + 1) / count) & (alpha > 0.3) for k in range(count)]
    return stages, piece


class Sprite:
    """A keyed, cropped sprite whose origin is its bottom centre.

    Attributes: alpha, line, h, w; `stages` and `piece` from crack_split(alpha, seed); `pivot_x`, the
    column of the piece's first pixel in the bottom row (the piece tilts about it); `piece_x0`, the
    piece's leftmost column; `foot_w`, the opaque width of the bottom SPRITE_FOOT_ROWS share of rows
    (w when none is opaque), where it touches the ground."""

    def __init__(self, alpha: np.ndarray, line: np.ndarray, seed: str) -> None:
        self.alpha, self.line = alpha, line
        self.h, self.w = alpha.shape
        self.stages, self.piece = crack_split(alpha, seed)
        self.pivot_x = float(np.argmax(self.piece[-1]))
        self.piece_x0 = float(np.argmax(self.piece.any(axis=0)))
        foot = np.nonzero((alpha[int(self.h * (1 - c.SPRITE_FOOT_ROWS)) :] > 0.5).any(axis=0))[0]
        # a rounded base is narrower than the crop box
        self.foot_w = float(foot.max() - foot.min() + 1) if len(foot) else float(self.w)
        self._cache: dict[tuple[str, str, int], list[np.ndarray]] = {}

    def mips(self, tone: str, part: str = "whole", crack: int = 0) -> list[np.ndarray]:
        """The cached mip_chain of one variant. Ink is TOON_RGB["line"] (["ghost"] for the ghost tone)
        over the line mask plus the first `crack` crack stages (capped at SPRITE_CRACK_STEPS); fill
        is TOON_RGB["accent"] for the accent tone, else TOON_RGB["fill"]. Alpha is the sprite's,
        times SPRITE_GHOST_ALPHA for the ghost tone, times the piece mask for part "piece" and its
        complement for "main". The same arguments return the same list object. Raises ValueError for a
        tone not in TONES or a part not in PARTS."""
        if tone not in TONES or part not in PARTS:
            raise ValueError(f"unknown tone or part: {tone!r}, {part!r}")
        variant = (tone, part, crack)
        if variant not in self._cache:
            line = self.line.copy()
            if crack:
                line |= self.stages[min(crack, c.SPRITE_CRACK_STEPS) - 1]
            ink = c.TOON_RGB["ghost" if tone == "ghost" else "line"]
            fill = c.TOON_RGB["accent" if tone == "accent" else "fill"]
            colour = np.where(line[..., None], rgb(ink), rgb(fill))
            a = self.alpha * (c.SPRITE_GHOST_ALPHA if tone == "ghost" else 1.0)
            if part != "whole":
                a = a * (self.piece if part == "piece" else ~self.piece)
            self._cache[variant] = mip_chain(colour, a)
        return self._cache[variant]


def load(jpeg: Path, cast_id: str) -> tuple[Sprite, KeyReport]:
    """The cast member's sprite from its paint-job JPEG: decode, key, then crop. Raises ToonError
    naming the cast id when the file is missing and, with the failed checks and their values, when the
    key report fails. Calls `decode` through this module."""
    if not jpeg.is_file():
        raise ToonError(f"sprite {cast_id}: not painted ({jpeg.name} is missing)")
    img = decode(jpeg)
    try:
        alpha, line, report = key(img)
    except ToonError as error:
        raise ToonError(f"sprite {cast_id}: {error}") from error
    if not report.ok:
        raise ToonError(
            f"sprite {cast_id}: key check failed ({', '.join(report.failures)}): "
            f"border_opaque_px={report.border_opaque_px}, opaque_share={report.opaque_share}, "
            f"residue_share={report.residue_share}, rim_ink={report.rim_ink}, "
            f"hollow_share={report.hollow_share}"
        )
    alpha, line = crop(alpha, line)
    return Sprite(alpha, line, cast_id), report


def draw(layer: np.ndarray, chain: list[np.ndarray], m: np.ndarray) -> None:
    """Composite a sprite over `layer` in place ("over", premultiplied) with the 2 x 3 affine `m` from
    level-0 sprite px to layer px. Samples bilinearly, pixel centres at +0.5, from the mip level
    floor(log2(1 / scale)) (level 0 when scale is 1 or more, the last level at most), scale being the
    square root of |det| of m's 2 x 2 part. Samples outside the sprite read its clear 1 px pad, so
    an edge-opaque sprite never smears past its box (the spike clamped onto the last column; a
    cropped sprite hid it). Within 2 px outside the transformed box only a fringe under alpha 1
    of 255 may appear, and nothing further; a box wholly off the layer changes nothing. Rotation and
    shear are allowed."""
    lin = m[:, :2]
    scale = math.sqrt(abs(np.linalg.det(lin)))
    level = min(len(chain) - 1, max(0, int(math.floor(math.log2(1 / scale))) if scale < 1 else 0))
    padded = chain[level]
    h, w = padded.shape[0] - 2, padded.shape[1] - 2
    corners = np.array([[0, 0], [w, 0], [0, h], [w, h]], np.float64) * (2**level)
    pts = corners @ lin.T + m[:, 2]
    x0, y0 = max(0, int(pts[:, 0].min())), max(0, int(pts[:, 1].min()))
    x1, y1 = min(layer.shape[1], int(pts[:, 0].max()) + 2), min(layer.shape[0], int(pts[:, 1].max()) + 2)
    if x0 >= x1 or y0 >= y1:
        return
    inv = (np.linalg.inv(lin) / (2**level)).astype(np.float32)
    gx = np.arange(x0, x1, dtype=np.float32) + np.float32(0.5 - m[0, 2])
    gy = np.arange(y0, y1, dtype=np.float32) + np.float32(0.5 - m[1, 2])
    u = inv[0, 0] * gx[None, :] + (inv[0, 1] * gy + np.float32(0.5))[:, None]  # +1 pad, -0.5 centre
    v = inv[1, 0] * gx[None, :] + (inv[1, 1] * gy + np.float32(0.5))[:, None]
    # stop just short of the far pad, so the +1 neighbour stays inside the level
    np.clip(u, 0, np.nextafter(np.float32(w + 1), np.float32(0)), out=u)
    np.clip(v, 0, np.nextafter(np.float32(h + 1), np.float32(0)), out=v)
    if inv[0, 1] == 0 and inv[1, 0] == 0:
        src = _sample_grid(padded, u[0], v[:, 0])
    else:
        src = _sample_points(padded, u, v)
    dst = layer[y0:y1, x0:x1]
    dst *= 1 - src[..., 3:] / 255
    dst += src


def _sample_grid(padded: np.ndarray, u: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Bilinear samples on a grid of columns `u` and rows `v`: most draws have no rotation, and rows
    then columns is much faster."""
    iu, iv = u.astype(np.int32), v.astype(np.int32)
    fu, fv = (u - iu)[None, :, None], (v - iv)[:, None, None]
    low = int(iu.min())
    iu -= low
    cols = padded[:, low : int(iu.max()) + low + 2]  # only the columns this draw samples
    rows = cols[iv] + (cols[iv + 1] - cols[iv]) * fv
    grid: np.ndarray = rows[:, iu] + (rows[:, iu + 1] - rows[:, iu]) * fu
    return grid


def _sample_points(padded: np.ndarray, u: np.ndarray, v: np.ndarray) -> np.ndarray:
    iu, iv = u.astype(np.int32), v.astype(np.int32)
    fu, fv = (u - iu)[..., None], (v - iv)[..., None]
    top = padded[iv, iu] + (padded[iv, iu + 1] - padded[iv, iu]) * fu
    bottom = padded[iv + 1, iu] + (padded[iv + 1, iu + 1] - padded[iv + 1, iu]) * fu
    points: np.ndarray = top + (bottom - top) * fv
    return points

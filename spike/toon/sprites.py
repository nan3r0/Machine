"""Throwaway p3d-toon-round2 sprites: keying Flux line art, key checks, the round 1 vector glyphs as the
fallback, and numpy sampling of a sprite into the RGBA sprite layer.

Keying is numpy on the decoded RGB (green chroma distance, despill, a 1 px alpha erode, posterise to
the D1 line and fill), so every step runs locally on a synthetic sprite; FFmpeg only decodes the JPEG,
in the render job. A sprite is stored as alpha plus a line mask; colour variants (plain, accent,
theory ghost, crack stages) are made from those and cached with their mip levels.
"""

import math
import random
import subprocess
from collections.abc import Callable
from pathlib import Path

import numpy as np

from pipeline.visuals import flux_cf

# Round 3 looks. A is D1 (cream and orange); B is dark with a glowing orange; C is light with a cool
# accent. Sprites are keyed to an alpha and a line mask, so `line` recolours their ink and `fill` their
# white. `ground` draws the floor and grid frames (dimmed on B so the subject leads); `glow` is a darker
# accent behind the big number and rings, empty for none; `shadow` is the soft ellipse under a subject.
PALETTES = {
    "A": {
        "bg": "F4F1EA",
        "line": "1A1A1A",
        "accent": "E8501E",
        "ghost": "8A8A8A",
        "fill": "F4F1EA",
        "ground": "1A1A1A",
        "trail": "C9BBA0",
        "ice": "C9DDE6",
        "text": "1A1A1A",
        "glow": "",
        "shadow": "6B5E4A",
    },
    "B": {  # bg channel sum stays over 60, so evidence's black-edge check does not fire on it
        "bg": "1A1D24",
        "line": "F2EDE4",
        "accent": "FF7A1A",
        "ghost": "7D838F",
        "fill": "262A33",
        "ground": "5E6573",
        "trail": "2E323B",
        "ice": "3E5563",
        "text": "F2EDE4",
        "glow": "A8460E",
        "shadow": "000000",
    },
    "C": {
        "bg": "EEF2F6",
        "line": "1B2430",
        "accent": "1F6FE5",
        "ghost": "8C95A3",
        "fill": "FFFFFF",
        "ground": "1B2430",
        "trail": "C5CED9",
        "ice": "CFE3F2",
        "text": "1B2430",
        "glow": "",
        "shadow": "5A6B80",
    },
}
PAL = dict(PALETTES["A"])  # the palette in use; changed in place, since render and preview import it
SHADOW_ALPHA, SHADOW_SIZE = 0.45, (128, 32)  # peak opacity; blob px (a 4:1 ellipse)
STEP_MAX = 24  # neighbour colour step (max over channels) the background grows across from the edge
KEY_CHROMA = 30  # a key colour with max - min channel above this is coloured, so it is also keyed globally
T_CLEAR, T_SOLID = (
    0.6,
    0.3,
)  # share of the key's chroma in a pixel: at or above CLEAR is key, at or below SOLID is subject
# An opaque pixel holding this share of the key's chroma is residue. JPEG chroma smear adds a fixed amount
# of chroma to line pixels, a bigger share of the paler keys Flux draws (round 2 push A), so 0.15 failed
# clean sprites; an unkeyed pocket is near 1.0 and still counts.
RESIDUE_T = 0.2
LINE_LUMA = 110  # posterise: darker is line, lighter is fill
RING = 0.02  # border ring checked clear, as a share of the side
OPAQUE_SHARE = (0.03, 0.75)
RESIDUE_MAX = 0.01
# ink share of the opaque outer 2 px: line art is outlined, a card left unkeyed is not (0.0). Push B's
# thin-lined submarine read 0.306 on a Pillow decode and missed CI's keyed/, so 0.3 had no margin.
RIM_INK_MIN = 0.2
GHOST_ALPHA = 0.6
CRACK_STEPS = 8
CROP_PAD = 4
FOOT_ROWS = 0.1  # bottom share of the sprite whose width is its foot

Pt = tuple[float, float]


def rgb(hex6: str) -> np.ndarray:
    return np.array([int(hex6[k : k + 2], 16) for k in (0, 2, 4)], np.float32)


def use_palette(name: str) -> None:
    """Switch PAL to PALETTES[name] in place. Sprites built before the switch keep their cached colours."""
    PAL.clear()
    PAL.update(PALETTES[name])


# ---------- path helpers (ASS drawings and glyphs) ----------


def fmt(p: Pt) -> str:
    return f"{p[0]:.0f} {p[1]:.0f}"


def poly(pts: list[Pt]) -> str:
    return f"m {fmt(pts[0])} l " + " ".join(fmt(p) for p in pts[1:]) + " "


def smooth(pts: list[Pt]) -> str:
    """Closed Catmull-Rom curve through `pts` as cubic beziers."""
    n, out = len(pts), f"m {fmt(pts[0])} "
    for i in range(n):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        out += f"b {fmt(c1)} {fmt(c2)} {fmt(p2)} "
    return out


def circle_pts(cx: float, cy: float, rx: float, ry: float | None = None, n: int = 10) -> list[Pt]:
    ry = rx if ry is None else ry
    return [
        (cx + rx * math.cos(2 * math.pi * k / n), cy + ry * math.sin(2 * math.pi * k / n)) for k in range(n)
    ]


def stroke(pts: list[Pt], w: float) -> str:
    """An open polyline of width `w` as one quad per segment."""
    out = ""
    for (x0, y0), (x1, y1) in zip(pts, pts[1:], strict=False):
        d = math.hypot(x1 - x0, y1 - y0) or 1.0
        nx, ny = -(y1 - y0) / d * w / 2, (x1 - x0) / d * w / 2
        out += poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)])
    return out


# ---------- round 1 glyphs (fallback): origin at the bottom centre, about 100 units tall ----------

Body = tuple[str, list[Pt]]  # ("s" smooth | "p" polygon, points)
Glyph = tuple[list[Body], list[list[Pt]]]


def _g_rock() -> Glyph:
    body = [("s", [(-50, 0), (-48, -24), (-28, -44), (2, -50), (30, -42), (48, -22), (50, 0)])]
    return body, [[(-26, -30), (-8, -37)], [(10, -18), (28, -25)]]


def _g_ice() -> Glyph:
    return [("p", [(-60, 0), (-48, -16), (52, -16), (62, 0)])], [[(-8, -16), (-2, -8), (-10, 0)]]


def _g_ship() -> Glyph:
    hull = ("p", [(-64, -20), (64, -20), (48, 4), (-48, 4)])
    cabin = ("p", [(-24, -20), (-24, -42), (14, -42), (14, -20)])
    return [hull, cabin], [[(30, -20), (30, -70)], [(30, -70), (-40, -22)], [(-16, -32), (6, -32)]]


def _g_person() -> Glyph:
    body = [("s", circle_pts(0, -90, 12, 12, 8)), ("p", [(-15, -76), (15, -76), (12, -36), (-12, -36)])]
    limbs = [[(-6, -36), (-11, 0)], [(6, -36), (11, 0)], [(-15, -72), (-26, -46)], [(15, -72), (26, -46)]]
    return body, limbs


def _g_cloud() -> Glyph:
    return [
        ("s", [(-60, 0), (-62, -20), (-38, -34), (-18, -52), (12, -50), (30, -34), (56, -30), (62, 0)])
    ], []


def _g_blob() -> Glyph:
    return [("s", [(-44, 0), (-50, -30), (-24, -56), (8, -50), (40, -58), (50, -26), (38, 0)])], []


def _g_box() -> Glyph:
    return [("p", [(-40, 0), (-40, -80), (40, -80), (40, 0)])], [[(-40, -62), (40, -62)]]


GLYPHS: dict[str, Callable[[], Glyph]] = {
    "rock": _g_rock,
    "ice": _g_ice,
    "ship": _g_ship,
    "person": _g_person,
    "cloud": _g_cloud,
    "camera": _g_box,
    "blob": _g_blob,
}


def glyph_for(cast_id: str) -> Glyph:
    """The round 1 glyph whose name is in the cast id, else the blob."""
    return next((g for name, g in GLYPHS.items() if name in cast_id), _g_blob)()


# ---------- raster helpers (fallback glyphs, synthetic sprites, preview) ----------


def bezier_subpaths(path: str) -> list[np.ndarray]:
    """ASS drawing commands (m, l, b) as point arrays, beziers flattened to 8 segments."""
    out: list[list[Pt]] = []
    toks, i, cmd = path.split(), 0, ""
    while i < len(toks):
        if toks[i] in ("m", "l", "b"):
            cmd, i = toks[i], i + 1
            if cmd == "m":
                out.append([])
            continue
        n = 6 if cmd == "b" else 2
        v = [float(x) for x in toks[i : i + n]]
        i += n
        if cmd == "b":
            (x0, y0), (x1, y1, x2, y2, x3, y3) = out[-1][-1], v
            for u in np.linspace(0.125, 1, 8):
                a, b_, c, d = (1 - u) ** 3, 3 * u * (1 - u) ** 2, 3 * u * u * (1 - u), u**3
                out[-1].append((a * x0 + b_ * x1 + c * x2 + d * x3, a * y0 + b_ * y1 + c * y2 + d * y3))
        else:
            out[-1].append((v[0], v[1]))
    return [np.array(p) for p in out if len(p) > 1]


def fill_mask(shape: tuple[int, int], polys: list[np.ndarray]) -> np.ndarray:
    """Even-odd scanline fill of `polys` (pixel coordinates) as a bool mask."""
    h, w = shape
    toggles = np.zeros((h, w + 1), np.int32)
    for p in polys:
        for (x0, y0), (x1, y1) in zip(p, np.roll(p, -1, axis=0), strict=True):
            lo, hi = int(np.ceil(min(y0, y1) - 0.5)), int(np.ceil(max(y0, y1) - 0.5))
            if lo >= hi:
                continue
            ys = np.arange(lo, hi)
            ys = ys[(ys >= 0) & (ys < h)]
            xs = x0 + (ys + 0.5 - y0) * (x1 - x0) / (y1 - y0)
            np.add.at(toggles, (ys, np.clip(np.ceil(xs - 0.5).astype(int), 0, w)), 1)
    return (np.cumsum(toggles, axis=1)[:, :w] % 2).astype(bool)


def erode(mask: np.ndarray, px: int) -> np.ndarray:
    out = mask.copy()
    for _ in range(px):
        m = out.copy()
        m[1:] &= out[:-1]
        m[:-1] &= out[1:]
        m[:, 1:] &= out[:, :-1]
        m[:, :-1] &= out[:, 1:]
        out = m
    return out


def glyph_image(glyph: Glyph, height: int = 420, line_px: int = 9) -> np.ndarray:
    """A glyph as an RGB image on pure green, line art in black and white, about `height` px tall."""
    bodies, lines = glyph
    k = height / 110
    size = (int(height * 1.4), int(height * 1.5))
    ox, oy = size[1] / 2, size[0] - height * 0.2

    def pts(p: list[Pt]) -> list[Pt]:
        return [(ox + x * k, oy + y * k) for x, y in p]

    body = np.zeros(size, bool)
    for kind, p in bodies:
        body |= fill_mask(size, bezier_subpaths((smooth if kind == "s" else poly)(pts(p))))
    line = body & ~erode(body, line_px)
    for pl in lines:
        line |= fill_mask(size, bezier_subpaths(stroke(pts(pl), line_px))) & body
    img = np.zeros((*size, 3), np.float32)
    img[:] = (20, 235, 30)
    img[body] = 250
    img[line] = 10
    return img


# ---------- keying ----------


def decode(jpeg: Path) -> np.ndarray:
    """RGB float array of a JPEG, decoded by FFmpeg (render job only)."""
    data = jpeg.read_bytes()
    w, h = flux_cf.image_size(data)
    args = ["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-i", str(jpeg)]
    args += ["-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(args, capture_output=True, timeout=60, check=True).stdout
    assert len(raw) == w * h * 3, f"{jpeg.name}: {len(raw)} bytes for {w}x{h}"
    return np.frombuffer(raw, np.uint8).reshape(h, w, 3).astype(np.float32)


def _spread(ids: np.ndarray, reached: np.ndarray) -> np.ndarray:
    hit = np.zeros(int(ids.max()) + 1, bool)
    hit[ids[reached]] = True
    return hit[ids]


def _grow(img: np.ndarray, seeds: np.ndarray, allowed: np.ndarray) -> np.ndarray:
    """`allowed` pixels joined to `seeds` by neighbour steps of at most STEP_MAX, grown along whole runs
    of rows and columns, so it converges in a few passes."""
    h, w = allowed.shape
    row_start = ~allowed
    row_start[:, 0] = True
    row_start[:, 1:] |= ~allowed[:, :-1] | (np.abs(np.diff(img, axis=1)).max(-1) > STEP_MAX)
    col_start = ~allowed.T
    col_start[:, 0] = True
    col_start[:, 1:] |= ~allowed.T[:, :-1] | (np.abs(np.diff(img, axis=0)).max(-1) > STEP_MAX).T
    row_ids = np.cumsum(row_start.ravel()).reshape(h, w)
    col_ids = np.cumsum(col_start.ravel()).reshape(w, h).T
    reached = seeds & allowed
    while True:
        grown = _spread(col_ids, _spread(row_ids, reached)) & allowed
        if (grown == reached).all():
            return grown
        reached = grown


def background(img: np.ndarray) -> np.ndarray:
    """The key plus any frame, card or vignette around it, grown from the image edge: first through
    white or grey (a frame), then through coloured pixels only (the key or card), so the growth never
    walks back out of a coloured key into the subject's white fill. Ink is never background: small steps
    along a shallow anti-aliased edge would otherwise walk into it."""
    h, w = img.shape[:2]
    ink = img @ np.array([0.3, 0.59, 0.11], np.float32) < LINE_LUMA
    coloured = np.ptp(img, axis=-1) > KEY_CHROMA / 2
    ring = np.zeros((h, w), bool)
    ring[[0, -1]] = True
    ring[:, [0, -1]] = True
    # seed only edge pixels near the edge's median colour, so a subject cut by the edge is not grown into
    seeds = ring & (np.abs(img - np.median(img[ring], axis=0)).max(-1) <= 2 * STEP_MAX)
    frame = _grow(img, seeds, ~ink & ~coloured)
    return frame | _grow(img, seeds | frame, ~ink & (coloured | frame))


def key(img: np.ndarray) -> tuple[np.ndarray, np.ndarray, dict]:
    """(alpha 0..1, line mask, key-check report) of line art on any flat background. The background is
    grown from the edge (cards and frames included) and its colour K sampled where it meets the subject.
    A coloured K is also keyed everywhere by its chroma share, which clears enclosed pockets and soft
    edges and drives the despill; a white or grey K is keyed only where grown, so white fill survives."""
    bg = background(img)
    edge = bg & ~erode(bg, 2)
    edge[[0, -1]] = False
    edge[:, [0, -1]] = False
    k = np.median(img[edge if edge.any() else bg], axis=0)
    if np.ptp(k) <= KEY_CHROMA:  # a white frame: a coloured card just inside it is the key
        inner = erode(~bg, 3) & ~erode(~bg, 8) & (img @ np.array([0.3, 0.59, 0.11], np.float32) >= LINE_LUMA)
        k_in = np.median(img[inner], axis=0) if inner.any() else k
        k = k_in if np.ptp(k_in) > KEY_CHROMA else k
    chroma_k = (k - k.mean()).astype(np.float32)
    t = np.zeros(bg.shape, np.float32)
    if np.ptp(k) > KEY_CHROMA:
        t = (img - img.mean(-1, keepdims=True)) @ chroma_k / float(chroma_k @ chroma_k)
    alpha = np.where(bg, 0.0, np.clip((T_CLEAR - t) / (T_CLEAR - T_SOLID), 0, 1))
    solid = erode(alpha > 0.5, 1)
    alpha = np.where(solid, alpha, 0.0).astype(np.float32)  # 1 px erode against JPEG fringes
    luma = (img - np.clip(t, 0, 1)[..., None] * chroma_k) @ np.array([0.3, 0.59, 0.11], np.float32)
    h, w = alpha.shape
    ring = max(2, int(RING * min(h, w)))
    border = np.ones((h, w), bool)
    border[ring:-ring, ring:-ring] = False
    opaque = alpha > 0.5
    line = luma < LINE_LUMA
    inner = erode(opaque, 2)
    rim = opaque & ~inner
    report = {
        "key": "".join(f"{round(float(c)):02X}" for c in k),
        "border_opaque_px": int((opaque & border).sum()),
        "opaque_share": round(float(opaque.mean()), 4),
        # inside the rim only: JPEG chroma fringe on the rim is not an unkeyed pocket (round 6)
        "residue_share": round(float((inner & (t > RESIDUE_T)).sum() / max(1, int(inner.sum()))), 4),
        "rim_ink": round(float((line & rim).sum() / max(1, rim.sum())), 4),
    }
    report["ok"] = (
        report["border_opaque_px"] == 0
        and report["rim_ink"] >= RIM_INK_MIN
        and OPAQUE_SHARE[0] <= report["opaque_share"] <= OPAQUE_SHARE[1]
        and report["residue_share"] < RESIDUE_MAX
    )
    return alpha, line, report


def crop(alpha: np.ndarray, line: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    ys, xs = np.nonzero(alpha > 0.05)
    y0, y1 = max(0, ys.min() - CROP_PAD), min(alpha.shape[0], ys.max() + 1 + CROP_PAD)
    x0, x1 = max(0, xs.min() - CROP_PAD), min(alpha.shape[1], xs.max() + 1 + CROP_PAD)
    return alpha[y0:y1, x0:x1], line[y0:y1, x0:x1]


# ---------- sprites ----------


class Sprite:
    """A keyed sprite: alpha and line mask, its origin the bottom centre. Variants are cached mip chains of
    premultiplied RGBA (0..255): `tone` is plain, accent or ghost; `part` is whole, main or piece (crack);
    `crack` is how many of CRACK_STEPS of the crack line are drawn."""

    def __init__(self, alpha: np.ndarray, line: np.ndarray, seed: str, real: bool) -> None:
        self.alpha, self.line, self.real = alpha, line, real
        self.h, self.w = alpha.shape
        self.crack_path, self.piece = crack_split(alpha, seed)
        self.pivot_x = float(np.argmax(self.piece[-1]))  # the crack's foot: the piece tilts about it
        self.piece_x0 = float(np.argmax(self.piece.any(axis=0)))  # the piece's left edge
        foot = np.nonzero((alpha[int(self.h * (1 - FOOT_ROWS)) :] > 0.5).any(axis=0))[0]
        # where it touches the ground: a rounded base is narrower than the crop box
        self.foot_w = float(foot.max() - foot.min() + 1) if len(foot) else float(self.w)
        self._cache: dict[tuple[str, str, int], list[np.ndarray]] = {}

    def mips(self, tone: str, part: str = "whole", crack: int = 0) -> list[np.ndarray]:
        k = (tone, part, crack)
        if k not in self._cache:
            line = self.line.copy()
            if crack:
                line |= self.crack_path[min(crack, CRACK_STEPS) - 1]
            fill = PAL["accent"] if tone == "accent" else PAL["fill"]
            colour = np.where(line[..., None], rgb(PAL["ghost" if tone == "ghost" else "line"]), rgb(fill))
            a = self.alpha * (GHOST_ALPHA if tone == "ghost" else 1.0)
            if part != "whole":
                a = a * (self.piece if part == "piece" else ~self.piece)
            self._cache[k] = mip_chain(colour, a)
        return self._cache[k]


def mip_chain(colour: np.ndarray, a: np.ndarray) -> list[np.ndarray]:
    """Premultiplied RGBA (0..255) of `colour` at alpha `a`, halved down to 16 px, each level padded with
    a clear border for sampling."""
    chain = [np.concatenate([colour * a[..., None], 255 * a[..., None]], axis=2).astype(np.float32)]
    while min(chain[-1].shape[:2]) > 16:
        p = chain[-1][: chain[-1].shape[0] // 2 * 2, : chain[-1].shape[1] // 2 * 2]
        chain.append(0.25 * (p[0::2, 0::2] + p[1::2, 0::2] + p[0::2, 1::2] + p[1::2, 1::2]))
    return [np.pad(c, ((1, 1), (1, 1), (0, 0))) for c in chain]


def shadow_chain() -> list[np.ndarray]:
    """A soft ellipse in PAL's shadow colour, SHADOW_SIZE px, opaque SHADOW_ALPHA at its centre."""
    w, h = SHADOW_SIZE
    x = (np.arange(w, dtype=np.float32) + 0.5) / w * 2 - 1
    y = (np.arange(h, dtype=np.float32) + 0.5) / h * 2 - 1
    r2 = x[None, :] ** 2 + y[:, None] ** 2
    a = SHADOW_ALPHA * np.clip(1 - r2, 0, 1) ** 2
    return mip_chain(np.broadcast_to(rgb(PAL["shadow"]), (h, w, 3)), a)


def crack_split(alpha: np.ndarray, seed: str) -> tuple[list[np.ndarray], np.ndarray]:
    """A jagged near-vertical crack at about 62% of the width, seeded from the cast id: the crack line as
    masks growing from the top in CRACK_STEPS steps, and the piece right of it."""
    h, w = alpha.shape
    rng = random.Random(seed)
    xs = [0.62 * w]
    for _ in range(9):
        xs.append(min(0.85 * w, max(0.4 * w, xs[-1] + rng.uniform(-0.06, 0.06) * w)))
    ys = np.arange(h)
    crack_x = np.interp(ys, np.linspace(0, h - 1, len(xs)), xs)
    cols = np.arange(w)[None, :]
    piece = cols > crack_x[:, None]
    band = np.abs(cols - crack_x[:, None]) <= max(2.0, w / 120)
    steps = [band & (ys[:, None] <= h * (k + 1) / CRACK_STEPS) & (alpha > 0.3) for k in range(CRACK_STEPS)]
    return steps, piece


def load(jpeg: Path | None, cast_id: str, keyed_dir: Path | None) -> tuple[Sprite, dict]:
    """A keyed Flux sprite, or the round 1 glyph when the JPEG is missing or fails a key check."""
    report: dict = {"id": cast_id, "file": jpeg.name if jpeg else None}
    if jpeg is not None and jpeg.is_file():
        alpha, line, checks = key(decode(jpeg))
        report.update(checks)
        if checks["ok"]:
            alpha, line = crop(alpha, line)
            if keyed_dir is not None:
                keyed_dir.mkdir(parents=True, exist_ok=True)
                np.save(keyed_dir / f"{cast_id}_alpha.npy", alpha)
                np.save(keyed_dir / f"{cast_id}_line.npy", line)
            return Sprite(alpha, line, cast_id, True), {**report, "real": True}
    alpha, line, _ = key(glyph_image(glyph_for(cast_id)))
    alpha, line = crop(alpha, line)
    return Sprite(alpha, line, cast_id, False), {**report, "real": False}


def load_keyed(keyed_dir: Path, cast_id: str) -> Sprite | None:
    """A sprite keyed in CI (artifact `keyed/`), for local preview."""
    a, ln = keyed_dir / f"{cast_id}_alpha.npy", keyed_dir / f"{cast_id}_line.npy"
    if not a.is_file():
        return None
    return Sprite(np.load(a, allow_pickle=False), np.load(ln, allow_pickle=False), cast_id, True)


# ---------- drawing into the layer ----------


def draw(layer: np.ndarray, chain: list[np.ndarray], m: np.ndarray) -> None:
    """Composite a sprite over `layer` (premultiplied RGBA float, 0..255) with the 2x3 affine `m` from
    level-0 sprite px to layer px, bilinear from the mip level nearest a 1:1 to 2:1 minification."""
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
    np.clip(u, 0, w, out=u)
    np.clip(v, 0, h, out=v)
    if inv[0, 1] == 0 and inv[1, 0] == 0:  # no rotation: separable, rows then columns (most draws)
        u1, v1 = u[0], v[:, 0]
        iu, iv = u1.astype(np.int32), v1.astype(np.int32)
        fu, fv = (u1 - iu)[None, :, None], (v1 - iv)[:, None, None]
        lo = int(iu.min())
        iu -= lo
        cols = padded[:, lo : int(iu.max()) + lo + 2]  # only the columns this draw samples
        r0, r1 = cols[iv], cols[iv + 1]
        rows = r0 + (r1 - r0) * fv
        c0, c1 = rows[:, iu], rows[:, iu + 1]
        src = c0 + (c1 - c0) * fu
    else:
        iu, iv = u.astype(np.int32), v.astype(np.int32)
        fu, fv = (u - iu)[..., None], (v - iv)[..., None]
        top = padded[iv, iu] + (padded[iv, iu + 1] - padded[iv, iu]) * fu
        low = padded[iv + 1, iu] + (padded[iv + 1, iu + 1] - padded[iv + 1, iu]) * fu
        src = top + (low - top) * fv
    dst = layer[y0:y1, x0:x1]
    dst *= 1 - src[..., 3:] / 255
    dst += src

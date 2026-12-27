"""Pen, lettering and paint of the whiteboard (Phase 3i, task p3i-ink; port of `wobble`, `cut`,
`letters`, `write` and `paint` of spike/toon/b9/sample.py on branch spike/b9-sample). Rasterizes with
visuals.shots.draw only. Contract: signatures and docstrings are the Architect's.
"""

import math
import unicodedata
from collections.abc import Sequence
from typing import Literal

import numpy as np

from pipeline import constants as c
from pipeline.visuals.board.types import Mark, Points, Rgb, Traced, View
from pipeline.visuals.shots import draw
from pipeline.visuals.shots.types import Layer
from pipeline.visuals.toon.types import ToonError

# An added point of a wobbled line moves at most this many sigmas per axis.
WOBBLE_CLIP_SIGMAS = 3.0

# Lettering is drawing data: every glyph is strokes on a grid GLYPH_H high and at most 4 wide. A glyph
# takes the width of its strokes, a letter starts GLYPH_GAP grid units after the one before it, and a
# space is GLYPH_SPACE wide, so a word gap is much wider than a letter gap.
GLYPH_H, GLYPH_GAP, GLYPH_SPACE = 6.0, 1.4, 3.0
_Glyph = list[list[tuple[float, float]]]
_RING_O: list[tuple[float, float]] = [(2, 0), (3.4, 0.5), (4, 2), (4, 4), (3.4, 5.5), (2, 6), (0.6, 5.5),
                                      (0, 4), (0, 2), (0.6, 0.5), (2, 0)]
_DOT: list[tuple[float, float]] = [(2, 5.3), (2, 6)]
_GLYPHS: dict[str, _Glyph] = {
    "0": [[(1, 0), (2.4, 0), (3.2, 1.5), (3.2, 4.5), (2.4, 6), (1, 6), (0.2, 4.5), (0.2, 1.5), (1, 0)]],
    "1": [[(1, 1.2), (2.2, 0), (2.2, 6)]],
    "2": [[(0.2, 1.4), (1.4, 0), (3, 0), (4, 1.4), (3.4, 2.8), (0, 6), (4, 6)]],
    "3": [[(0, 0.6), (2, 0), (4, 1.2), (1.6, 2.9), (4, 4.5), (2, 6), (0, 5.4)]],
    "4": [[(3, 6), (3, 0), (0, 4), (4, 4)]],
    "5": [[(3.8, 0), (0.4, 0), (0.2, 2.7), (2.4, 2.3), (4, 4), (2.2, 6), (0, 5.3)]],
    "6": [[(3.4, 0), (1, 2), (0, 4.2), (1.6, 6), (3.6, 5.2), (3.7, 3.4), (2, 2.8), (0.4, 3.6)]],
    "7": [[(0, 0), (4, 0), (1.6, 6)]],
    "8": [[(2, 0), (3.6, 0.9), (3.4, 2.2), (2, 3), (0.5, 3.9), (0.3, 5.1), (2, 6), (3.7, 5.1), (3.5, 3.9),
           (2, 3), (0.5, 2.2), (0.4, 0.9), (2, 0)]],
    "9": [[(3.8, 2.4), (2, 3.2), (0.4, 2.2), (0.6, 0.6), (2.4, 0), (3.8, 1), (3.8, 3), (2, 6)]],
    "A": [[(0, 6), (2, 0), (4, 6)], [(0.8, 3.8), (3.2, 3.8)]],
    "B": [[(0, 6), (0, 0), (3, 0.6), (2.8, 2.6), (0, 3), (3.4, 3.4), (3.6, 5.4), (0, 6)]],
    "C": [[(4, 0.8), (2.4, 0), (0.6, 1), (0, 3), (0.6, 5), (2.4, 6), (4, 5.2)]],
    "D": [[(0, 6), (0, 0), (2.4, 0.2), (3.8, 1.6), (4, 3), (3.8, 4.4), (2.4, 5.8), (0, 6)]],
    "E": [[(3.8, 0), (0, 0), (0, 6), (3.8, 6)], [(0, 3), (2.8, 3)]],
    "F": [[(3.8, 0), (0, 0), (0, 6)], [(0, 3), (2.8, 3)]],
    "G": [[(4, 0.8), (2.4, 0), (0.6, 1), (0, 3), (0.6, 5), (2.4, 6), (4, 5), (4, 3.4), (2.4, 3.4)]],
    "H": [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    "I": [[(2, 0), (2, 6)]],
    "J": [[(4, 0), (4, 4.6), (3.2, 5.8), (1.8, 6), (0.6, 5.4), (0, 4.4)]],
    "K": [[(0, 0), (0, 6)], [(4, 0), (0, 3.4), (4, 6)]],
    "L": [[(0, 0), (0, 6), (3.8, 6)]],
    "M": [[(0, 6), (0, 0), (2, 3.6), (4, 0), (4, 6)]],
    "N": [[(0, 6), (0, 0), (4, 6), (4, 0)]],
    "O": [_RING_O],
    "P": [[(0, 6), (0, 0), (3, 0.3), (3.9, 1.6), (3, 3), (0, 3.2)]],
    "Q": [_RING_O, [(2.4, 4.2), (4, 6)]],
    "R": [[(0, 6), (0, 0), (3, 0.3), (3.8, 1.6), (3, 3), (0, 3.2), (4, 6)]],
    "S": [[(3.8, 0.8), (2.6, 0), (1, 0.2), (0.2, 1.2), (0.6, 2.4), (2, 3), (3.5, 3.7), (3.9, 4.8), (3, 5.8),
           (1.4, 6), (0, 5.2)]],
    "T": [[(0, 0), (4, 0)], [(2, 0), (2, 6)]],
    "U": [[(0, 0), (0, 4.4), (0.8, 5.6), (2, 6), (3.2, 5.6), (4, 4.4), (4, 0)]],
    "V": [[(0, 0), (2, 6), (4, 0)]],
    "W": [[(0, 0), (1, 6), (2, 2.4), (3, 6), (4, 0)]],
    "X": [[(0, 0), (4, 6)], [(4, 0), (0, 6)]],
    "Y": [[(0, 0), (2, 3), (4, 0)], [(2, 3), (2, 6)]],
    "Z": [[(0, 0), (4, 0), (0, 6), (4, 6)]],
    "'": [[(2, 0), (2, 1.8)]],
    "(": [[(3, 0), (1.4, 1.8), (1, 3), (1.4, 4.2), (3, 6)]],
    ")": [[(1, 0), (2.6, 1.8), (3, 3), (2.6, 4.2), (1, 6)]],
    "-": [[(0.6, 3.2), (3.4, 3.2)]],
    ".": [_DOT],
    ",": [[(2.6, 4.6), (2.6, 5.5), (1.8, 6)]],
    ":": [[(2, 1.8), (2, 2.4)], _DOT],
    "?": [[(0.4, 1.4), (1.2, 0.2), (2.6, 0), (3.8, 1), (3.6, 2.4), (2, 3.4), (2, 4.4)], _DOT],
    "!": [[(2, 0), (2, 4.2)], _DOT],
    "%": [[(4, 0), (0, 6)], [(0.2, 0.8), (0.9, 0), (1.6, 0.8), (0.9, 1.6), (0.2, 0.8)],
          [(2.4, 5.2), (3.1, 4.4), (3.8, 5.2), (3.1, 6), (2.4, 5.2)]],
    " ": [],
}


def wobble(points: Points, seed: int, amp: float = c.BOARD_WOBBLE_PX) -> Points:
    """The polyline with a point at least every BOARD_WOBBLE_STEP_PX and the added points shaken, so it
    looks drawn by hand. The given points stay exactly where they are and in order; an added point moves
    at most 3 x `amp` px per axis (a normal of sigma `amp`, clipped). The same seed gives the same line;
    `amp` 0 only resamples."""
    pts = np.asarray(points, np.float64)
    rng = np.random.default_rng(seed)
    clip = WOBBLE_CLIP_SIGMAS * amp
    parts = [pts[:1]]
    for a, b in zip(pts[:-1], pts[1:], strict=True):
        length = float(np.linalg.norm(b - a))
        n = max(1, math.ceil(length / c.BOARD_WOBBLE_STEP_PX))
        seg = a + (b - a) * (np.arange(1, n + 1) / n)[:, None]
        # A segment just over one step gets one point that barely moves, so a short stroke does not kink.
        eased = min(1.0, length / c.BOARD_WOBBLE_STEP_PX - 1)
        seg[:-1] += np.clip(rng.normal(0, amp, (n - 1, 2)), -clip, clip) * eased
        seg[-1] = b
        parts.append(seg)
    return np.vstack(parts)


def cut(points: Points, share: float) -> Points:
    """The first `share` (clipped to 0 to 1) of a polyline by length, ending exactly there; 1 gives the
    whole polyline. A share of 0 is the first point alone, as a (1, 2) array."""
    share = min(max(share, 0.0), 1.0)
    if share >= 1 or len(points) < 2:
        return points
    if share == 0:
        return points[:1]
    steps = np.linalg.norm(np.diff(points, axis=0), axis=1)
    reached = np.r_[0, np.cumsum(steps)]
    want = reached[-1] * share
    i = min(int(np.searchsorted(reached, want, "right")) - 1, len(steps) - 1)
    end = points[i] + (points[i + 1] - points[i]) * (want - reached[i]) / max(steps[i], 1e-9)
    return np.vstack([points[: i + 1], end])


def draw_on(paths: Sequence[Points], share: float, rgb: Rgb, width: float,
            kind: Literal["line", "body"] = "line") -> list[Mark]:
    """`paths` as the pen has drawn them after `share` (0 to 1) of their total length: one path after the
    other in the given order, the current one cut, the later ones missing. No mark at share 0 or below,
    else one mark; every path whole from share 1."""
    if share <= 0:
        return []
    if share >= 1:
        return [Mark(kind, tuple(paths), rgb, width)]
    left = share * sum(_length(p) for p in paths)
    drawn: list[Points] = []
    for path in paths:
        if left <= 0:
            break
        size = _length(path)
        drawn.append(path if left >= size else cut(path, left / size))
        left -= size
    return [Mark(kind, tuple(drawn), rgb, width)]


def _length(path: Points) -> float:
    return float(np.linalg.norm(np.diff(path, axis=0), axis=1).sum())


def _closed(rings: Sequence[Points]) -> list[Points]:
    return [np.vstack([ring, ring[:1]]) for ring in rings]


def draw_object(traced: Traced, share: float, rgb: Rgb) -> list[Mark]:
    """A traced object as drawn after `share` of its time. Up to BOARD_RIM_SHARE the pen goes round the
    silhouette (closed, BOARD_RIM_PX wide); from there to 1 it follows the `ink` rings (closed,
    BOARD_DETAIL_PX wide) in their order. From BOARD_TINT_SHARE the silhouette is filled with `rgb`
    under the lines. From share 1 the ink rings are one `fill` in BOARD_INK in place of their outlines,
    so solid black areas are solid; before that there is no BOARD_INK fill. No mark at share 0 or
    below."""
    if share <= 0:
        return []
    marks: list[Mark] = []
    if share >= c.BOARD_TINT_SHARE:
        marks.append(Mark("fill", traced.silhouette, rgb))
    marks += draw_on(_closed(traced.silhouette), share / c.BOARD_RIM_SHARE, c.BOARD_INK, c.BOARD_RIM_PX)
    if share >= 1:
        marks.append(Mark("fill", traced.ink, c.BOARD_INK))
    elif share > c.BOARD_RIM_SHARE:
        detail = (share - c.BOARD_RIM_SHARE) / (1 - c.BOARD_RIM_SHARE)
        marks += draw_on(_closed(traced.ink), detail, c.BOARD_INK, c.BOARD_DETAIL_PX)
    return marks


def place(marks: Sequence[Mark], x: float, y: float, scale: float) -> list[Mark]:
    """The marks scaled by `scale` about (0, 0) and moved to (x, y), order kept. A `body` width scales
    too; a `line` keeps its pen width. The given marks are not changed."""
    return [Mark(m.kind, tuple(p * scale + (x, y) for p in m.paths), m.rgb,
                 m.width * scale if m.kind == "body" else m.width) for m in marks]


_DASHES = str.maketrans("\u2013\u2014\u2212", "---")


def _caps(text: str) -> str:
    """`text` as capitals with accents dropped; raises ToonError naming a character there is no glyph for."""
    caps = ""
    for ch in text.translate(_DASHES):
        base ="".join(k for k in unicodedata.normalize("NFKD", ch.upper()) if not unicodedata.combining(k))
        if not base or any(b not in _GLYPHS for b in base):
            raise ToonError(f"no hand lettering for character {ch!r} in {text!r}")
        caps += base
    return caps


def letters(text: str, x: float, y: float, size: float) -> list[Points]:
    """The pen strokes of one line of hand lettering, `size` high, centred on (x, y), in writing order;
    every point is inside the `text_width(text, size)` x `size` box about (x, y). Capitals only: small
    letters are drawn as capitals and an accented letter as its base letter. Knows A to Z, 0 to 9, space
    and ' ( ) - . , : ? ! %, no two of them alike. Raises ToonError naming the character for any other:
    a digit is never dropped in silence."""
    unit = size / GLYPH_H
    left, top = x - text_width(text, size) / 2, y - size / 2
    strokes: list[Points] = []
    cursor = 0.0
    for ch in _caps(text):
        lo, hi = _extent(ch)
        strokes += [np.array([(left + (cursor + px - lo) * unit, top + py * unit) for px, py in part],
                             np.float64) for part in _GLYPHS[ch]]
        cursor += hi - lo + GLYPH_GAP
    return strokes


def _extent(ch: str) -> tuple[float, float]:
    """The left and right edge of a glyph's strokes on the grid; a space is GLYPH_SPACE wide."""
    xs = [px for part in _GLYPHS[ch] for px, _ in part]
    return (min(xs), max(xs)) if xs else (0.0, GLYPH_SPACE)


def text_width(text: str, size: float) -> float:
    """The width of `text` lettered `size` high. Proportional to `size`."""
    caps = _caps(text)
    grid = sum(hi - lo for lo, hi in map(_extent, caps)) + GLYPH_GAP * (len(caps) - 1)
    return grid * size / GLYPH_H if caps else 0.0


def fit_size(text: str, w: float, h: float) -> float:
    """The largest size at which `text` fits a `w` x `h` box."""
    per_size = text_width(text, 1.0)
    if per_size == 0:
        raise ToonError("cannot fit an empty text")
    return min(h, w / per_size)


def _screen(path: Points, view: View) -> Points:
    return (path - (view.x, view.y)) * view.zoom + c.BOARD_FOCUS


def _off(points: Points, layer: Layer, pad: float) -> bool:
    lo, hi = points.min(axis=0), points.max(axis=0)
    return bool(hi[0] < -pad or hi[1] < -pad or lo[0] > layer.shape[1] + pad or lo[1] > layer.shape[0] + pad)


def _pen_width(mark: Mark, zoom: float) -> float:
    if mark.kind == "body":
        return mark.width * zoom
    return float(np.clip(mark.width * zoom, c.BOARD_LINE_MIN_PX, mark.width * c.BOARD_LINE_MAX_SCALE))


def _ink_path(layer: Layer, path: Points, width: float, rgb: Rgb) -> None:
    """Stroke a path one segment at a time: one `draw.stroke` over a long path rasters its whole box."""
    if len(path) == 1:
        if not _off(path, layer, width):
            draw.stroke(layer, [(float(path[0, 0]), float(path[0, 1]))], width, rgb)
        return
    for a, b in zip(path[:-1], path[1:], strict=True):
        if not _off(np.array([a, b]), layer, width / 2 + 2):
            draw.stroke(layer, [(float(a[0]), float(a[1])), (float(b[0]), float(b[1]))], width, rgb)


def paint(layer: Layer, marks: Sequence[Mark], view: View) -> None:
    """Draw the marks over `layer` in place, in order, as seen by `view` (types.View): world (x, y)
    lands on BOARD_FOCUS + ((x, y) - (view.x, view.y)) x zoom. Widths as in types.Mark. A mark outside
    the layer changes nothing; one partly outside is cut at the edge."""
    for mark in marks:
        paths = [_screen(p, view) for p in mark.paths if len(p)]
        if not paths:
            continue
        if mark.kind == "fill":
            if not _off(np.concatenate(paths), layer, 0):
                draw.polygon(layer, paths, mark.rgb)
            continue
        width = _pen_width(mark, view.zoom)
        for path in paths:
            _ink_path(layer, path, width, mark.rgb)


def frame(marks: Sequence[Mark], view: View) -> np.ndarray:
    """The (HEIGHT, WIDTH, 3) uint8 frame: BOARD_PAPER with the marks painted over it to every edge,
    caption rows included; nothing is cleared or faded. The caption is not drawn here: the renderer lays
    it over the finished frame, dark with a white outline (BOARD_CAPTION_*), so nothing covers it."""
    layer: Layer = np.empty((c.HEIGHT, c.WIDTH, 4), np.float32)
    layer[...] = (*c.BOARD_PAPER, 255)
    paint(layer, marks, view)
    rgb: np.ndarray = np.clip(layer[..., :3] + 0.5, 0, 255).astype(np.uint8)
    return rgb

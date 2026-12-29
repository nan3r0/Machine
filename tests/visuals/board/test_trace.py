"""Locked tests of pipeline/visuals/board/trace.py (task p3i-trace): a painted sprite as vector rings.
Masks are synthetic, so nothing here decodes an image.
"""

import numpy as np
import pytest

from pipeline import constants as c
from pipeline.visuals.board import trace
from pipeline.visuals.board.types import Points
from pipeline.visuals.shots import draw
from pipeline.visuals.toon import sprites
from pipeline.visuals.toon.types import ToonError


def filled(rings: list[Points], h: int, w: int) -> np.ndarray:
    """The rings filled by the even-odd rule, as a bool mask."""
    layer = np.zeros((h, w, 4), np.float32)
    if rings:
        draw.polygon(layer, rings, (255, 255, 255))
    return layer[..., 3] > 127


def area(ring: Points) -> float:
    x, y = ring.T
    return abs(float((x * np.roll(y, -1) - y * np.roll(x, -1)).sum())) / 2


def disc(h: int, w: int, cx: float, cy: float, r: float) -> np.ndarray:
    yy, xx = np.mgrid[0:h, 0:w] + 0.5
    out: np.ndarray = np.hypot(xx - cx, yy - cy) <= r
    return out


def pot(h: int = 300, w: int = 240) -> tuple[np.ndarray, np.ndarray]:
    """(alpha, line) of a round pot: an outline, two bands, a solid black mouth and a stray speck."""
    body = disc(h, w, 120, 150, 110)
    line = body & ~sprites.erode(body, 6)
    line |= body & (np.abs(np.arange(h)[:, None] - 120) < 3)
    line |= body & (np.abs(np.arange(h)[:, None] - 200) < 3)
    line |= disc(h, w, 120, 70, 18)
    line[160:162, 60:62] = True
    return body.astype(np.float32), line


def sprite(alpha: np.ndarray, line: np.ndarray) -> sprites.Sprite:
    return sprites.Sprite(alpha, line, "pot")


def test_rings_give_the_mask_back_with_its_holes() -> None:
    mask = disc(60, 80, 40, 30, 25) & ~disc(60, 80, 34, 30, 9)
    mask[2:6, 70:78] = True
    rings = trace.rings(mask)
    assert len(rings) == 3 and np.array_equal(filled(rings, 60, 80), mask)


def test_rings_close_a_mask_that_touches_its_edge() -> None:
    mask = np.ones((20, 30), bool)
    [ring] = trace.rings(mask)
    assert area(ring) == 600 and ring.min() == 0 and tuple(ring.max(axis=0)) == (30, 20)
    assert trace.rings(np.zeros((20, 30), bool)) == []


def test_rings_of_noise_still_give_the_mask_back() -> None:
    mask = np.random.default_rng(2).random((40, 40)) > 0.5
    assert np.array_equal(filled(trace.rings(mask), 40, 40), mask)


def test_simplify_drops_most_points_and_stays_on_the_shape() -> None:
    mask = disc(240, 240, 120, 120, 100)
    [ring] = trace.rings(mask)
    small = trace.simplify(ring, c.TRACE_TOLERANCE_PX)
    assert 8 <= len(small) < len(ring) / 8
    radius = np.hypot(*(small - 120).T)
    assert np.abs(radius - 100).max() <= c.TRACE_TOLERANCE_PX + 1
    assert area(small) == pytest.approx(area(ring), rel=0.02)


def test_a_slope_is_not_a_staircase() -> None:
    rows, cols = np.mgrid[0:120, 0:240]
    [ring] = trace.rings(cols < 2 * rows + 1)
    small = trace.simplify(ring, c.TRACE_TOLERANCE_PX)
    assert len(small) <= 8


def test_thin_keeps_the_corners_of_a_traced_ring() -> None:
    """Layout thins traced rings to fit copies in the point budget (p3i-scene-contracts). simplify would
    move a sparse ring's points to its edge middles and cut every corner; thin keeps them."""
    square = np.array([(0, 0), (100, 0), (100, 100), (0, 100)], np.float64)
    assert np.array_equal(trace.thin(square, 2.0), square)
    a = np.linspace(0, 2 * np.pi, 400, endpoint=False)
    circle = np.column_stack([100 * np.cos(a), 100 * np.sin(a)])
    small = trace.thin(circle, 2.0)
    assert 8 <= len(small) < 40
    assert np.abs(np.hypot(*small.T) - 100).max() < 1e-9
    assert area(small) == pytest.approx(area(circle), rel=0.04)


def test_a_trace_stands_on_its_bottom_centre_with_the_largest_ring_first() -> None:
    alpha, line = pot()
    got = trace.trace(sprite(alpha, line))
    assert (got.w, got.h) == (240, 300)
    every = np.concatenate([*got.silhouette, *got.ink])
    assert every[:, 1].max() <= 0 and every[:, 1].min() >= -300 and np.abs(every[:, 0]).max() <= 120
    for rings in (got.silhouette, got.ink):
        areas = [area(r) for r in rings]
        assert areas == sorted(areas, reverse=True)


def test_specks_are_left_out() -> None:
    alpha, line = pot()
    clean = line.copy()
    clean[160:162, 60:62] = False
    assert len(trace.trace(sprite(alpha, line)).ink) == len(trace.trace(sprite(alpha, clean)).ink)


def test_ink_outside_the_shape_is_not_traced() -> None:
    alpha, line = pot()
    line[2:12, 2:12] = True
    ink = np.concatenate(trace.trace(sprite(alpha, line)).ink)
    assert np.hypot(ink[:, 0], ink[:, 1] + 150).max() < 113


def test_a_page_of_fine_print_is_refused_with_its_match() -> None:
    alpha = np.ones((200, 200), np.float32)
    line = np.zeros((200, 200), bool)
    line[2::4, 2::4] = True
    line[:3] = line[-3:] = True
    with pytest.raises(ToonError, match=r"0\.\d"):
        trace.trace(sprite(alpha, line))


def test_too_many_points_are_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(c, "TRACE_POINTS_MAX", 20)
    with pytest.raises(ToonError, match=r"\d+"):
        trace.trace(sprite(*pot()))


@pytest.mark.parametrize("missing", ["ink", "shape"])
def test_an_empty_sprite_is_refused(missing: str) -> None:
    alpha, line = pot()
    if missing == "ink":
        line = np.zeros_like(line)
    else:
        alpha = np.zeros_like(alpha)
        alpha[0, 0] = 1  # Sprite needs a pixel; one is under TRACE_RING_MIN_PX2
    with pytest.raises(ToonError):
        trace.trace(sprite(alpha, line))


def test_acceptance() -> None:
    """The traced pot, filled back at sprite size, is the painted pot: same shape, same ink, and its
    reported match is the measured one."""
    alpha, line = pot()
    got = trace.trace(sprite(alpha, line))
    move = np.array([got.w / 2, got.h])
    shape = filled([r + move for r in got.silhouette], 300, 240)
    ink = filled([r + move for r in got.ink], 300, 240)
    want = line & (alpha > 0.5)
    match = (ink & want).sum() / (ink | want).sum()
    assert got.match == pytest.approx(match, abs=0.03) and match >= 0.85
    assert (shape & (alpha > 0.5)).sum() / (shape | (alpha > 0.5)).sum() >= 0.98
    assert sum(map(len, got.ink)) < 400

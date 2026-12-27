"""Locked tests of pipeline/visuals/shots/draw.py, the one antialiased rasterizer (task p3h-look; moved
from test_look.py by p3i-retire-tests, since draw.py outlives the shot look and board.ink paints with it).
"""

import numpy as np
import pytest

from pipeline import constants as c
from pipeline.visuals.shots import draw
from pipeline.visuals.shots.types import Layer


def new_layer() -> Layer:
    return np.zeros((c.HEIGHT, c.WIDTH, 4), np.float32)


def test_disc_fills_inside_and_antialiases_its_edge() -> None:
    layer = new_layer()
    draw.disc(layer, (500.0, 500.0), 50.0, (10, 20, 30))
    assert layer[500, 500, 3] == pytest.approx(255) and np.allclose(layer[500, 500, :3], (10, 20, 30))
    assert layer[500, 600, 3] == 0
    edge = layer[500, 540:560, 3]
    assert ((edge > 0) & (edge < 255)).any()


def test_stroke_polygon_and_outline_draw_where_asked() -> None:
    layer = new_layer()
    draw.stroke(layer, [(100.0, 100.0), (300.0, 100.0)], 10.0, (255, 0, 0))
    assert layer[100, 200, 3] > 250 and layer[120, 200, 3] == 0
    ring = np.array([[600, 600], [800, 600], [800, 800], [600, 800]], np.float64)
    hole = np.array([[650, 650], [750, 650], [750, 750], [650, 750]], np.float64)
    draw.polygon(layer, [ring, hole], (0, 255, 0))
    assert layer[620, 620, 3] > 250 and layer[700, 700, 3] == 0, "even-odd: the inner ring is a hole"
    lined = new_layer()
    draw.outline(lined, [ring], 4.0, (0, 0, 255))
    assert lined[600, 700, 3] > 200 and lined[700, 700, 3] == 0


def test_shapes_past_the_frame_edge_are_clipped() -> None:
    layer = new_layer()
    draw.disc(layer, (-20.0, -20.0), 60.0, (1, 2, 3))
    draw.stroke(layer, [(c.WIDTH - 5.0, 10.0), (c.WIDTH + 400.0, 10.0)], 8.0, (1, 2, 3))
    assert layer[5, 5, 3] > 0 and layer[10, c.WIDTH - 2, 3] > 0

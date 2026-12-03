"""Ripples keep every column of the frame (task p3c-render-fixes). Heavy (FFmpeg, CI only).

M1 visual QA (render.yml runs 47031596465 and 47031654506) found a black, jagged strip about 8 px wide
down the right edge of every ripples shot, from the calm top (RIPPLE_CALM_TOP * HEIGHT) to the
bottom. On a flat painting the ripples move nothing visible, so every column below the calm top must
match its neighbours, each edge column checked on its own so a thin leftover strip still fails.
"""

from pathlib import Path

import pytest

from pipeline import constants as c
from tests.render.stills_kit import make_painting, row
from tests.render.test_compose_motion import GREY, render, still

pytestmark = pytest.mark.heavy
EDGE = 10  # columns checked at each side
TOLERANCE = 16  # luma steps; codec noise on flat grey is a few


def luma(line: bytes, x: int) -> float:
    r, g, b = line[3 * x:3 * x + 3]
    return 0.299 * r + 0.587 * g + 0.114 * b


def test_acceptance(tmp_path: Path) -> None:
    """Below the calm top, each of the EDGE outermost columns on both sides stays within TOLERANCE of
    the mean of the columns just inside them, at two times and three heights."""
    image = make_painting(tmp_path / "grey.jpg", GREY)
    out = render(tmp_path, "ripples", [still(image, "ripples")], 3.0)
    calm = round(c.HEIGHT * c.RIPPLE_CALM_TOP)
    for at in (1.0, 2.0):
        for y in (calm + 20, (calm + c.HEIGHT) // 2, c.HEIGHT - 20):
            line = row(out, at, y)
            sides = {"left": (range(EDGE), range(30, 50)),
                     "right": (range(c.WIDTH - EDGE, c.WIDTH), range(c.WIDTH - 50, c.WIDTH - 30))}
            for side, (edge, inside) in sides.items():
                ref = sum(luma(line, x) for x in inside) / len(inside)
                off = [x for x in edge if abs(luma(line, x) - ref) > TOLERANCE]
                assert not off, f"{side} edge columns {off} differ from the grey inside at y={y}, {at} s"

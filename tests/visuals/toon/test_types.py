"""Toon camera contract (p3g-contracts-render). types.py is complete, so these always run."""

import pytest

from pipeline.constants import HEIGHT, TOON_FOCUS, TOON_WORLD_BOTTOM, WIDTH
from pipeline.visuals.toon.types import HOME, Cam, blend


def test_home_camera_is_world_equals_screen() -> None:
    assert HOME(0, 0) == (0, 0)
    assert HOME(WIDTH, HEIGHT) == (WIDTH, HEIGHT)


def test_camera_keeps_its_centre_on_the_focus_and_scales_about_it() -> None:
    cam = Cam(2.0, 300.0, 900.0)
    assert cam(300.0, 900.0) == TOON_FOCUS
    assert cam(310.0, 900.0) == (TOON_FOCUS[0] + 20.0, TOON_FOCUS[1])


@pytest.mark.parametrize(("cam", "want"), [
    (Cam(0.5, 540.0, 810.0), Cam(1.0, 540.0, 810.0)),
    (Cam(2.0, 0.0, 810.0), Cam(2.0, TOON_FOCUS[0] / 2, 810.0)),
    (Cam(2.0, WIDTH, 810.0), Cam(2.0, WIDTH - TOON_FOCUS[0] / 2, 810.0)),
    (Cam(2.0, 540.0, 5000.0), Cam(2.0, 540.0, TOON_WORLD_BOTTOM - (HEIGHT - TOON_FOCUS[1]) / 2)),
    (Cam(2.0, 540.0, -5000.0), Cam(2.0, 540.0, -5000.0)),
])
def test_clamped_never_shows_past_the_world_sides_or_bottom(cam: Cam, want: Cam) -> None:
    got = cam.clamped()
    assert (got.z, got.cx, got.cy) == pytest.approx((want.z, want.cx, want.cy))
    left, _ = got(0, 0)
    right, _ = got(WIDTH, 0)
    _, bottom = got(0, TOON_WORLD_BOTTOM)
    assert left <= 0 + 1e-9 and right >= WIDTH - 1e-9 and bottom >= HEIGHT - 1e-9


def test_blend_is_linear_in_each_field() -> None:
    a, b = Cam(1.0, 100.0, 200.0), Cam(3.0, 300.0, 600.0)
    assert blend(a, b, 0.0) == a
    assert blend(a, b, 1.0) == b
    assert blend(a, b, 0.25) == Cam(1.5, 150.0, 300.0)

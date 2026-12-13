"""Locked tests of pipeline/visuals/toon/layer.py (task p3g-compose-toon). Spike: render.py at e2c22e7,
layer_frames, Scene.draw_layer and straight_bytes. Small cases use a stand-in scene (the attributes the
layer reads) with real layout members and blob sprites; the acceptance case draws the sample-65s dry
build.
"""

import math
from types import SimpleNamespace

import numpy as np
import pytest

from pipeline import constants as c
from pipeline.visuals.toon import layer
from pipeline.visuals.toon.layout import Inst, Member
from pipeline.visuals.toon.sprites import rgb
from pipeline.visuals.toon.types import HOME, Cam
from tests.visuals.toon.toon_kit import blob, built

X, Y, H = 540.0, 900.0, 300.0  # the stand-in instance: bottom centre and height, world px


def member(place: str, frame: str = "fact", accent: bool = False) -> Member:
    return Member(id="rock", place=place, count=1, accent=accent, kind="object", sprite=blob("rock"),
                  insts=[Inst(X, Y, H, 0.0)], segs=[(0.0, "still", frame)])


def stand_in(members: list[Member], cams: dict[int, Cam] | None = None, *, grid: int = 0,
             water: bool = False, globe: bool = False) -> SimpleNamespace:
    return SimpleNamespace(a=0.0, b=1.0, members=members, cams=cams or {0: HOME}, grid=grid, water=water,
                           globe_on=lambda t: globe)


def frame(*args: object, **kw: object) -> np.ndarray:
    return layer.draw_frame([stand_in(*args, **kw)], 0)  # type: ignore[list-item]


def shadow_alpha(img: np.ndarray) -> float:
    """Alpha just under the instance's foot, where only a shadow can be."""
    return float(img[int(Y) + 5 : int(Y) + 15, int(X) - 10 : int(X) + 10, 3].max())


def test_straight_bytes_divides_only_the_soft_edge() -> None:
    px = np.array([[[0, 0, 0, 0], [10, 20, 30, 255], [50, 25, 0, 127.5], [300, -5, 0, 255]]], np.float32)
    out = np.frombuffer(layer.straight_bytes(px), np.uint8).reshape(1, 4, 4)
    assert out[0, 0].tolist() == [0, 0, 0, 0]
    assert out[0, 1].tolist() == [10, 20, 30, 255]
    assert out[0, 2].tolist() == [100, 50, 0, 127]
    assert out[0, 3].tolist() == [255, 0, 0, 255]


def test_straight_bytes_caps_an_edge_over_255() -> None:
    out = layer.straight_bytes(np.array([[[200, 0, 0, 100]]], np.float32))
    assert out[0] == 255


def test_affine_puts_the_anchor_on_the_screen_point() -> None:
    cam = Cam(2.0, 500.0, 800.0)
    m = layer.affine((600.0, 900.0), 1.5, 0.0, (10.0, 20.0), cam)
    assert m.shape == (2, 3)
    np.testing.assert_allclose(m @ [10, 20, 1], cam(600.0, 900.0))
    np.testing.assert_allclose(m[:, :2], [[3.0, 0.0], [0.0, 3.0]])


def test_affine_turns_clockwise_on_screen_about_the_anchor() -> None:
    m = layer.affine((0.0, 0.0), 1.0, math.pi / 2, (0.0, 0.0), HOME)
    np.testing.assert_allclose(m @ [1, 0, 1] - m @ [0, 0, 1], [0.0, 1.0], atol=1e-9)  # right turns down


def test_a_frame_with_no_camera_is_clear() -> None:
    img = layer.draw_frame([stand_in([member("ground")])], 5)  # type: ignore[list-item]
    assert img.shape == (c.HEIGHT, c.WIDTH, 4)
    assert not img.any()


def test_a_globe_frame_is_clear() -> None:
    assert not frame([member("ground")], globe=True).any()


def test_a_standing_subject_has_a_shadow() -> None:
    assert shadow_alpha(frame([member("ground")])) > 0


@pytest.mark.parametrize("place", ["sky", "in_water"])
def test_a_subject_off_the_ground_has_no_shadow(place: str) -> None:
    assert shadow_alpha(frame([member(place)])) == 0


def test_a_grid_has_no_shadows() -> None:
    assert shadow_alpha(frame([member("ground")], grid=1)) == 0


def test_a_ghost_has_no_shadow() -> None:
    img = frame([member("ground", frame="theory")])
    assert shadow_alpha(img) == 0
    assert img[int(Y - H / 2), int(X), 3] > 0  # the ghost itself is drawn


def test_bodies_are_drawn_over_the_shadows() -> None:
    px = frame([member("ground")])[int(Y) - 15, int(X)]  # inside the body, inside the shadow's ellipse
    np.testing.assert_allclose(px, [*rgb(c.TOON_RGB["fill"]), 255], atol=0.5)


def test_an_accent_subject_is_filled_accent() -> None:
    px = frame([member("ground", accent=True)])[int(Y - H / 2), int(X)]
    np.testing.assert_allclose(px, [*rgb(c.TOON_RGB["accent"]), 255], atol=0.5)


@pytest.mark.parametrize("cam", [HOME, Cam(3.0, 540.0, 780.0)])
def test_the_water_line_is_a_capped_row(cam: Cam) -> None:
    img = frame([], {0: cam}, water=True)
    w = min(c.TOON_LINE_PX * cam.z, c.TOON_LINE_MAX_PX)
    y = cam(0.0, c.TOON_WATER_Y)[1]
    top = int(y - w / 2)
    rows = np.nonzero(img[:, :, 3].max(axis=1))[0].tolist()
    assert rows == list(range(top, top + max(1, round(w))))
    np.testing.assert_allclose(img[top, ::97], [[*rgb(c.TOON_RGB["line"]), 255]] * len(img[top, ::97]))


def test_no_water_line_without_water() -> None:
    assert not frame([]).any()


def test_frames_gives_exactly_n_frames_of_full_size() -> None:
    sc = stand_in([member("ground")], {0: HOME, 1: HOME})
    out = list(layer.frames([sc], 4))  # type: ignore[list-item]
    assert len(out) == 4
    assert {len(f) for f in out} == {c.WIDTH * c.HEIGHT * 4}
    assert any(out[0]) and not any(out[3])


def test_knock_times_are_every_tap_sorted() -> None:
    a, b, d = member("ground"), member("sky"), member("horizon")
    a.taps, b.taps = [3.0, 1.0], [2.0]
    scenes = [stand_in([a, d]), stand_in([b])]
    assert layer.knock_times(scenes) == [1.0, 2.0, 3.0]  # type: ignore[arg-type]


def test_acceptance() -> None:
    """The sample-65s dry build: every scene's middle frame outside the globe holds opaque pixels in a
    sprite colour (line, fill or accent: the grid's 40 px droplets have no pure line pixel), and a globe
    frame is clear."""
    scenes = built("sample-65s").scenes
    inks = [rgb(c.TOON_RGB[k]) for k in ("line", "fill", "accent")]
    for i, sc in enumerate(scenes):
        ks = sorted(k for k in sc.cams if not sc.globe_on(k / c.FPS))
        img = layer.draw_frame(scenes, ks[len(ks) // 2])
        solid = img[img[..., 3] > 254.5][:, :3]
        assert any((np.abs(solid - ink).max(axis=1) < 2).any() for ink in inks), f"scene {i + 1}: no sprite"
        globe = [k for k in sc.cams if sc.globe_on(k / c.FPS)]
        if globe:
            assert not layer.draw_frame(scenes, globe[0]).any()

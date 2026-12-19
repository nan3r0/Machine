"""Locked tests of pipeline/visuals/shots/look.py and draw.py (task p3h-look): the channel look in
numpy. Frames are measured, never compared to golden images.
"""

import numpy as np
import pytest

from pipeline import constants as c
from pipeline.visuals.shots import draw, look
from pipeline.visuals.shots.types import Picture
from pipeline.visuals.toon.types import ToonError
from tests.visuals.shots.kit import blob, opaque

MID = (c.WIDTH / 2, c.HEIGHT / 2)


def square(rgb: tuple[int, int, int], size: int = 200) -> np.ndarray:
    layer = look.new_layer()
    x0, y0 = int(MID[0] - size / 2), int(MID[1] - size / 2)
    layer[y0 : y0 + size, x0 : x0 + size, :3] = rgb
    layer[y0 : y0 + size, x0 : x0 + size, 3] = 255
    return layer


def test_new_layer_is_clear_and_frame_sized() -> None:
    layer = look.new_layer()
    assert layer.shape == (c.HEIGHT, c.WIDTH, 4) and layer.dtype == np.float32 and not layer.any()


def test_pop_starts_at_0_ends_at_1_and_overshoots() -> None:
    assert look.pop(-1) == pytest.approx(0) and look.pop(0) == pytest.approx(0)
    assert look.pop(1) == pytest.approx(1) and look.pop(5) == pytest.approx(1)
    assert max(look.pop(u / 100) for u in range(101)) > 1.0


def test_push_grows_by_shot_push_a_second() -> None:
    assert look.push(0) == 1 and look.push(2) == pytest.approx(1 + 2 * c.SHOT_PUSH)


def test_the_shot_clock_is_real_time_in_long_beats_and_faster_in_short_ones() -> None:
    long_beat = c.SHOT_REVEAL_S / c.CRITIC_FRAME_AT
    assert look.shot_time(1.5, long_beat) == pytest.approx(1.5)
    assert look.shot_time(1.5, long_beat * 2) == pytest.approx(1.5)
    assert look.shot_time(c.CRITIC_FRAME_AT * 2.0, 2.0) == pytest.approx(c.SHOT_REVEAL_S)


def test_compose_is_pure_and_frame_sized() -> None:
    pic = Picture(square((255, 214, 84)))
    a, b = look.compose(pic, 1.0, "sea"), look.compose(pic, 1.0, "sea")
    assert a.shape == (c.HEIGHT, c.WIDTH, 3) and a.dtype == np.uint8 and np.array_equal(a, b)


def test_background_is_the_setting_gradient_with_grain() -> None:
    frame = look.compose(Picture(look.new_layer()), 0.0, "sea").astype(np.float32)
    centre, edge = c.LOOK_SETTINGS["sea"]
    fx, fy = int(c.TOON_FOCUS[0]), int(c.TOON_FOCUS[1])
    patch = frame[fy - 4 : fy + 4, fx - 4 : fx + 4].reshape(-1, 3).mean(axis=0)
    assert np.abs(patch - np.array(centre)).max() <= 3 * c.LOOK_GRAIN
    corner = frame[-6:, -6:].reshape(-1, 3).mean(axis=0)
    assert np.abs(corner - np.array(edge) * (1 - c.LOOK_VIGNETTE)).max() <= 3 * c.LOOK_GRAIN + 2


def test_settings_differ_and_an_unknown_one_raises() -> None:
    blank = Picture(look.new_layer())
    frames = [look.compose(blank, 0.0, name) for name in c.LOOK_SETTINGS]
    assert all(not np.array_equal(frames[0], f) for f in frames[1:])
    with pytest.raises(ToonError):
        look.compose(blank, 0.0, "jungle")


def test_grain_is_grey_and_changes_with_the_frame() -> None:
    blank = Picture(look.new_layer())
    fx, fy = int(c.TOON_FOCUS[0]), int(c.TOON_FOCUS[1])
    patch = np.s_[fy - 100 : fy + 100, fx - 100 : fx + 100]  # bright enough that no channel clips
    a = look.compose(blank, 0.0, "sea")[patch].astype(np.int16)
    b = look.compose(blank, 1 / c.FPS, "sea")[patch].astype(np.int16)
    diff = a - b
    assert diff.any(), "grain must move from frame to frame"
    for i, j in ((0, 1), (1, 2)):
        assert np.abs(diff[..., i] - diff[..., j]).max() <= 1, "the same noise on R, G and B (rounding aside)"
    assert diff.std() == pytest.approx(c.LOOK_GRAIN * 2**0.5, rel=0.35)


def test_the_hard_shadow_falls_down_right_and_has_no_blur() -> None:
    pic = Picture(square((255, 255, 255)))
    with_subject = look.compose(pic, 0.0, "sea").astype(np.float32)
    blank = look.compose(Picture(look.new_layer()), 0.0, "sea").astype(np.float32)
    dx, dy = c.LOOK_SHADOW_PX
    x1, y1 = int(MID[0] + 100), int(MID[1] + 100)
    spot = np.s_[y1 + dy // 2 - 5 : y1 + dy // 2 + 5, x1 + 2 : x1 + 12]  # in the shadow, off the subject
    shade = with_subject[spot].mean(axis=(0, 1)) / blank[spot].mean(axis=(0, 1))
    assert shade[1:].mean() == pytest.approx(1 - c.LOOK_SHADOW_ALPHA, abs=0.05)
    outside = with_subject[y1 + dy + 6, x1 + dx + 6] - blank[y1 + dy + 6, x1 + dx + 6]
    assert np.abs(outside).max() <= 1, "no soft shadow or glow past the hard edge"
    y, x = int(MID[1] - 110), int(MID[0] - 110)
    assert np.abs(with_subject[y, x] - blank[y, x]).max() <= 1, "no glow round the subject"


def test_the_front_is_drawn_over_the_background_and_back() -> None:
    back = look.new_layer()
    back[...] = (40, 128, 176, 255)
    frame = look.compose(Picture(square((255, 0, 0)), back), 0.0, "sea").astype(np.float32)
    assert frame[int(MID[1]), int(MID[0]), 0] > 200
    corner = frame[200, 200]
    assert np.abs(corner - np.array([40, 128, 176]) * (1 - c.LOOK_VIGNETTE * 0.3)).max() <= 40


def test_dust_draws_only_behind_the_subject() -> None:
    pic = Picture(square((255, 255, 255), size=600))
    off = look.compose(pic, 2.0, "sea")
    on = look.compose(pic, 2.0, "sea", dust=True)
    inside = opaque(pic.front)
    assert np.array_equal(on[inside], off[inside]), "subject pixels are the same with dust on"
    assert not np.array_equal(on[~inside], off[~inside]), "dust shows on the background"


def test_dust_is_off_by_default() -> None:
    pic = Picture(look.new_layer())
    assert np.array_equal(look.compose(pic, 2.0, "sea"), look.compose(pic, 2.0, "sea", dust=False))


def test_tinted_ink_and_fill_follow_the_look() -> None:
    sprite = blob("gear")
    chain = look.tinted(sprite, "gold")
    assert chain is look.tinted(sprite, "gold"), "cached"
    top = chain[0][1:-1, 1:-1]  # mip levels carry a 1 px clear border
    ink = top[sprite.line & (sprite.alpha > 0.99)]
    assert np.allclose(ink[:, :3] / ink[:, 3:] * 255, c.LOOK_RGB["line"], atol=2)
    fill = top[~sprite.line & (sprite.alpha > 0.99)][:, :3]
    light, dark = np.array(c.LOOK_TINTS["gold"])
    lo, hi = np.minimum(light, dark) - 2, np.maximum(light, dark) + 2
    assert ((fill >= lo) & (fill <= hi)).all()
    assert not np.array_equal(look.tinted(sprite, "ice")[0], top)


def test_tinted_rejects_unknown_tints_and_parts() -> None:
    with pytest.raises(ToonError):
        look.tinted(blob("a"), "purple")
    with pytest.raises(ToonError):
        look.tinted(blob("a"), "gold", part="half")


def test_put_centres_and_sizes_the_sprite() -> None:
    layer = look.new_layer()
    look.put(layer, blob("a"), "gold", (400.0, 900.0), 300.0)
    ys, xs = np.nonzero(layer[..., 3] > 127)
    assert abs((xs.min() + xs.max()) / 2 - 400) <= 3 and abs((ys.min() + ys.max()) / 2 - 900) <= 3
    assert abs((xs.max() - xs.min() + 1) - 300) <= 4
    empty = look.new_layer()
    look.put(empty, blob("a"), "gold", (400.0, 900.0), 0.5)
    assert not empty.any()


def test_fit_keeps_the_sprite_inside_the_box() -> None:
    wide = blob("a", h=100, aspect=3.0)
    assert look.fit(wide, 600, 600) == pytest.approx(600)
    assert look.fit(wide, 900, 100) == pytest.approx(300)


def test_disc_fills_inside_and_antialiases_its_edge() -> None:
    layer = look.new_layer()
    draw.disc(layer, (500.0, 500.0), 50.0, (10, 20, 30))
    assert layer[500, 500, 3] == pytest.approx(255) and np.allclose(layer[500, 500, :3], (10, 20, 30))
    assert layer[500, 600, 3] == 0
    edge = layer[500, 540:560, 3]
    assert ((edge > 0) & (edge < 255)).any()


def test_stroke_polygon_and_outline_draw_where_asked() -> None:
    layer = look.new_layer()
    draw.stroke(layer, [(100.0, 100.0), (300.0, 100.0)], 10.0, (255, 0, 0))
    assert layer[100, 200, 3] > 250 and layer[120, 200, 3] == 0
    ring = np.array([[600, 600], [800, 600], [800, 800], [600, 800]], np.float64)
    hole = np.array([[650, 650], [750, 650], [750, 750], [650, 750]], np.float64)
    draw.polygon(layer, [ring, hole], (0, 255, 0))
    assert layer[620, 620, 3] > 250 and layer[700, 700, 3] == 0, "even-odd: the inner ring is a hole"
    lined = look.new_layer()
    draw.outline(lined, [ring], 4.0, (0, 0, 255))
    assert lined[600, 700, 3] > 200 and lined[700, 700, 3] == 0


def test_shapes_past_the_frame_edge_are_clipped() -> None:
    layer = look.new_layer()
    draw.disc(layer, (-20.0, -20.0), 60.0, (1, 2, 3))
    draw.stroke(layer, [(c.WIDTH - 5.0, 10.0), (c.WIDTH + 400.0, 10.0)], 8.0, (1, 2, 3))
    assert layer[5, 5, 3] > 0 and layer[10, c.WIDTH - 2, 3] > 0

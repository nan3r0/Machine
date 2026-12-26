"""Locked tests of pipeline/visuals/board/ink.py and camera.py (task p3i-ink): the pen, the lettering,
the paint and the one-take camera. Points are measured where points are enough; few tests paint.
"""

import json
import math
from pathlib import Path

import numpy as np
import pytest

from pipeline import constants as c
from pipeline.visuals.board import camera, ink
from pipeline.visuals.board.types import Key, Mark, Points, Traced, View
from pipeline.visuals.toon.types import ToonError

HOME = View(0.0, 0.0, 1.0)
FX, FY = (round(v) for v in c.BOARD_FOCUS)
BLUE = (40, 110, 160)
CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'()-.,:?!%"


def pts(*points: tuple[float, float]) -> Points:
    return np.array(points, np.float64)


def box(x0: float, y0: float, x1: float, y1: float) -> Points:
    return pts((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def length(path: Points) -> float:
    return float(np.linalg.norm(np.diff(path, axis=0), axis=1).sum())


def total(mark: Mark) -> float:
    return sum(length(path) for path in mark.paths)


def clear(h: int = c.HEIGHT, w: int = c.WIDTH) -> np.ndarray:
    return np.zeros((h, w, 4), np.float32)


def painted(marks: list[Mark], view: View = HOME) -> np.ndarray:
    """The alpha of the marks on a clear frame-sized layer."""
    layer = clear()
    ink.paint(layer, marks, view)
    return layer[..., 3]


# The pen


def test_wobble_keeps_the_given_points_and_shakes_only_the_added_ones() -> None:
    given = pts((0, 0), (400, 0), (400, 300), (410, 300))
    line = ink.wobble(given, seed=3)
    at = [int(np.flatnonzero((line == p).all(axis=1))[0]) for p in given]
    assert at == sorted(at) and at[0] == 0 and at[-1] == len(line) - 1
    shake = 6 * math.sqrt(2) * c.BOARD_WOBBLE_PX
    assert np.linalg.norm(np.diff(line, axis=0), axis=1).max() <= c.BOARD_WOBBLE_STEP_PX + shake
    first = line[at[0] : at[1] + 1]
    assert 0 < np.abs(first[:, 1]).max() <= 3 * c.BOARD_WOBBLE_PX


def test_wobble_is_the_same_for_the_same_seed_only() -> None:
    line = pts((0, 0), (900, 0))
    assert np.array_equal(ink.wobble(line, 5), ink.wobble(line, 5))
    assert not np.array_equal(ink.wobble(line, 5), ink.wobble(line, 6))
    assert np.abs(ink.wobble(line, 5, amp=0)[:, 1]).max() == 0


@pytest.mark.parametrize("share", [0.1, 0.25, 0.5, 0.8])
def test_cut_ends_at_the_share_of_the_length(share: float) -> None:
    line = pts((0, 0), (100, 0), (100, 50), (100, 50), (0, 50))
    part = ink.cut(line, share)
    assert length(part) == pytest.approx(share * 250)
    assert np.array_equal(part[0], line[0])


def test_cut_at_the_ends() -> None:
    line = pts((0, 0), (100, 0), (100, 50))
    assert np.array_equal(ink.cut(line, 1), line) and np.array_equal(ink.cut(line, 7), line)
    assert ink.cut(line, 0).shape == (1, 2) and np.array_equal(ink.cut(line, -1)[0], line[0])


def test_draw_on_draws_one_path_after_the_other() -> None:
    paths = [pts((0, 0), (100, 0)), pts((0, 50), (300, 50))]
    assert ink.draw_on(paths, 0, BLUE, 8) == []
    [early] = ink.draw_on(paths, 0.125, BLUE, 8)
    assert len(early.paths) == 1 and total(early) == pytest.approx(50)
    [late] = ink.draw_on(paths, 0.625, BLUE, 8)
    assert len(late.paths) == 2 and np.array_equal(late.paths[0], paths[0])
    assert total(late) == pytest.approx(250)
    [done] = ink.draw_on(paths, 1, BLUE, 8, kind="body")
    assert (done.kind, done.rgb, done.width, total(done)) == ("body", BLUE, 8, pytest.approx(400))


# A traced object


def thing() -> Traced:
    return Traced(200, 200, (box(-100, -200, 100, 0),),
                  (box(-60, -160, 60, -40), box(-20, -20, 0, -10)), 0.9)


def test_an_object_is_outlined_then_detailed_then_solid() -> None:
    rim, detail = 4 * 200, 480 + 60
    assert ink.draw_object(thing(), 0, BLUE) == []
    [half] = ink.draw_object(thing(), c.BOARD_RIM_SHARE / 2, BLUE)
    assert (half.kind, half.width, half.rgb) == ("line", c.BOARD_RIM_PX, c.BOARD_INK)
    assert total(half) == pytest.approx(rim / 2)
    middle = ink.draw_object(thing(), (1 + c.BOARD_RIM_SHARE) / 2, BLUE)
    lines = {m.width: total(m) for m in middle if m.kind == "line"}
    assert lines == {c.BOARD_RIM_PX: pytest.approx(rim), c.BOARD_DETAIL_PX: pytest.approx(detail / 2)}


def test_an_object_gets_its_colour_under_the_lines_and_its_black_at_the_end() -> None:
    def fills(share: float) -> list[Mark]:
        return [m for m in ink.draw_object(thing(), share, BLUE) if m.kind == "fill"]

    assert fills(c.BOARD_TINT_SHARE - 0.01) == []
    assert [m.rgb for m in fills(c.BOARD_TINT_SHARE)] == [BLUE]
    assert ink.draw_object(thing(), c.BOARD_TINT_SHARE, BLUE)[0].kind == "fill"
    assert [m.rgb for m in fills(1)] == [BLUE, c.BOARD_INK]
    assert not any(m.width == c.BOARD_DETAIL_PX for m in ink.draw_object(thing(), 1, BLUE))


def test_place_scales_about_the_origin_then_moves() -> None:
    marks = [Mark("body", (pts((0, 0), (10, -20)),), BLUE, 6), Mark("line", (pts((1, 1), (2, 2)),), BLUE, 6)]
    body, line = ink.place(marks, 100, 200, 0.5)
    assert np.allclose(body.paths[0], [(100, 200), (105, 190)]) and body.width == 3
    assert np.allclose(line.paths[0], [(100.5, 200.5), (101, 201)]) and line.width == 6
    assert np.array_equal(marks[0].paths[0], pts((0, 0), (10, -20)))


# Lettering


def shape(text: str) -> tuple[bytes, ...]:
    return tuple(np.round(s, 6).tobytes() for s in ink.letters(text, 0, 0, 60))


def test_every_character_has_its_own_strokes() -> None:
    shapes = [shape(ch) for ch in CHARS]
    assert all(shapes) and len(set(shapes)) == len(CHARS)


@pytest.mark.parametrize("text", ["1901", "87 BC", "ANTIKYTHERA", "35", "I", "What?"])
def test_letters_fill_the_height_inside_their_box(text: str) -> None:
    every = np.concatenate(ink.letters(text, 300, 500, 60))
    half = ink.text_width(text, 60) / 2
    assert every[:, 0].min() >= 300 - half - 1e-6 and every[:, 0].max() <= 300 + half + 1e-6
    assert every[:, 1].min() == pytest.approx(470) and every[:, 1].max() == pytest.approx(530)


def test_letters_are_written_left_to_right() -> None:
    first = np.concatenate(ink.letters("1878", 0, 0, 60)[:1])
    last = np.concatenate(ink.letters("1878", 0, 0, 60)[-1:])
    assert first[:, 0].max() < last[:, 0].min()


def test_small_and_accented_letters_are_drawn_as_plain_capitals() -> None:
    assert shape("Côte") == shape("COTE")


def test_an_unknown_character_is_refused_by_name() -> None:
    with pytest.raises(ToonError, match="€"):
        ink.letters("35 €", 0, 0, 60)


def test_every_place_on_the_globe_can_be_lettered() -> None:
    world = json.loads(Path(c.GEO_WORLD_PATH).read_text(encoding="utf-8"))
    names = {f["name"] for group in ("states", "countries", "marine") for f in world[group]}
    chars = {ch for name in names for ch in name}
    for ch in sorted(chars - {" "}):
        assert ink.letters(ch, 0, 0, 60), ch


def test_the_channel_name_is_printed_one_word_a_line_and_can_be_lettered() -> None:
    assert "".join(c.CHANNEL_PRINT).lower() == c.CHANNEL_NAME
    assert all(ink.letters(word, 0, 0, c.BOARD_NAME_MIN_PX) for word in c.CHANNEL_PRINT)


@pytest.mark.parametrize("text", ["1901", "205-87 BC", "7"])
@pytest.mark.parametrize("room", [(300.0, 90.0), (120.0, 400.0)])
def test_a_text_fitted_to_a_box_fills_it_in_one_direction(text: str, room: tuple[float, float]) -> None:
    size = ink.fit_size(text, *room)
    w = ink.text_width(text, size)
    assert w <= room[0] + 1e-6 and size <= room[1] + 1e-6
    assert w == pytest.approx(room[0]) or size == pytest.approx(room[1])


# Paint and frame


def test_a_world_point_lands_where_the_view_puts_it() -> None:
    dot = Mark("fill", (box(140, 60, 160, 80),), BLUE)
    alpha = painted([dot], View(100, 50, 3))
    ys, xs = np.nonzero(alpha > 127)
    assert xs.mean() == pytest.approx(c.BOARD_FOCUS[0] + 150, abs=1)
    assert ys.mean() == pytest.approx(c.BOARD_FOCUS[1] + 60, abs=1)
    assert xs.max() - xs.min() + 1 == pytest.approx(60, abs=1)


@pytest.mark.parametrize(("kind", "zoom", "want"), [
    ("line", 1.0, 8.0), ("line", 10.0, 8.0 * c.BOARD_LINE_MAX_SCALE), ("line", 0.05, c.BOARD_LINE_MIN_PX),
    ("body", 1.0, 8.0), ("body", 10.0, 80.0),
])
def test_a_pen_line_keeps_its_weight_under_zoom_and_a_limb_does_not(kind: str, zoom: float,
                                                                   want: float) -> None:
    reach = 200 / zoom
    alpha = painted([Mark(kind, (pts((-reach, 0), (reach, 0)),), BLUE, 8)],  # type: ignore[arg-type]
                    View(0, 0, zoom))
    assert alpha[:, FX].sum() / 255 == pytest.approx(want, abs=0.6)


def test_a_ring_inside_a_ring_is_a_hole() -> None:
    alpha = painted([Mark("fill", (box(-100, -100, 100, 100), box(-40, -40, 40, 40)), BLUE)])
    assert alpha[FY, FX] == 0 and alpha[FY, FX + 70] == 255


def test_later_marks_lie_over_earlier_ones() -> None:
    layer = clear()
    ink.paint(layer, [Mark("fill", (box(-50, -50, 50, 50),), BLUE),
                      Mark("fill", (box(-50, -50, 50, 50),), c.BOARD_ACCENT)], HOME)
    assert tuple(layer[FY, FX, :3]) == c.BOARD_ACCENT


def test_marks_off_the_layer_change_nothing_and_partly_off_are_cut() -> None:
    far = [Mark("fill", (box(9000, 0, 9100, 100),), BLUE),
           Mark("line", (pts((0, -9000), (100, -9000)),), BLUE, 8)]
    assert not painted(far).any()
    alpha = painted([Mark("line", (pts((0, 0), (9000, 0)),), BLUE, 8)])
    assert alpha[FY, -1] > 250 and alpha[FY, FX - 20] == 0


def test_nothing_reaches_the_caption_and_the_drawing_fades_out_above_it() -> None:
    everything = Mark("fill", (box(-5000, -5000, 5000, 5000),), c.BOARD_INK)
    frame = ink.frame([everything], View(300, -200, 0.7))
    assert frame.shape == (c.HEIGHT, c.WIDTH, 3) and frame.dtype == np.uint8
    assert (frame[c.BOARD_CAPTION_TOP :] == c.BOARD_PAPER).all()
    fade = frame[c.BOARD_CAPTION_TOP - c.BOARD_FADE_PX - 1 : c.BOARD_CAPTION_TOP, 0, 0].astype(int)
    assert fade[0] == c.BOARD_INK[0] and (np.diff(fade) >= 0).all()
    assert np.diff(fade).max() <= 3 * 255 / c.BOARD_FADE_PX


# The camera

KEYS = [Key(1.0, View(0, 0, 1.0)), Key(3.0, View(400, -200, 4.0)), Key(4.0, View(400, 1000, 0.5))]


def test_the_camera_is_at_each_key_at_its_time_and_holds_outside() -> None:
    assert [camera.view_at(KEYS, k.t) for k in KEYS] == [k.view for k in KEYS]
    assert camera.view_at(KEYS, 0) == KEYS[0].view and camera.view_at(KEYS, 99) == KEYS[-1].view


def test_the_camera_eases_halfway_with_the_zoom_in_log_space() -> None:
    mid = camera.view_at(KEYS, 2.0)
    assert (mid.x, mid.y, mid.zoom) == (pytest.approx(200), pytest.approx(-100), pytest.approx(2.0))
    early = camera.view_at(KEYS, 1.5)
    assert early.x == pytest.approx(400 * 0.15625) and early.zoom == pytest.approx(4**0.15625)


@pytest.mark.parametrize("keys", [
    [], [Key(1, HOME), Key(1, HOME)], [Key(2, HOME), Key(1, HOME)], [Key(0, View(0, 0, 0.0))],
])
def test_bad_camera_keys_are_refused(keys: list[Key]) -> None:
    with pytest.raises(ToonError):
        camera.view_at(keys, 0.5)


def test_acceptance() -> None:
    """A dated page draws itself while the camera closes in on it: ink only ever grows, the finished
    year stands inside the page, and the caption's room stays bare in every frame."""
    page = box(-170, -150, 170, 150)
    size = ink.fit_size("1901", 270, 200)
    strokes = [ink.wobble(np.vstack([page, page[:1]]), 1), *ink.letters("1901", 0, 0, size)]
    keys = [Key(0, View(0, 0, 1.0)), Key(2, View(0, 0, 2.0))]
    drawn = [sum(total(m) for m in ink.draw_on(strokes, t / 2, c.BOARD_INK, 8)) for t in np.linspace(0, 2, 9)]
    assert drawn[0] == 0 and (np.diff(drawn) > 0).all()
    for t in (0.0, 1.0, 2.0):
        frame = ink.frame(ink.draw_on(strokes, t / 2, c.BOARD_INK, 8), camera.view_at(keys, t))
        assert (frame[c.BOARD_CAPTION_TOP :] == c.BOARD_PAPER).all()
        dark = (frame < 100).all(axis=-1)
        assert dark.any() == (t > 0)
    inside = dark[FY - 140 * 2 : FY + 140 * 2, FX - 160 * 2 : FX + 160 * 2]
    ys, xs = np.nonzero(inside)
    assert len(ys) and xs.min() > 0 and xs.max() < inside.shape[1] - 1
    assert ys.min() > 0 and ys.max() < inside.shape[0] - 1

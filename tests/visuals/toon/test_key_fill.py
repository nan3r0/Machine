"""Green inside the outline (p3h-key-fill): the painter fills clothes, water or lenses with the background
green or a tint of it. Only green the background reaches from the image edge is background; the rest is
fill, like white. A sprite the background flooded through a gap in its outline is refused. Locked.

The sprites are drawn in numpy with soft edges, noise and halved chroma, as a decoded JPEG has.
"""

import time
from functools import cache
from pathlib import Path

import numpy as np
import pytest

from pipeline import constants as c
from pipeline.schema import Script
from pipeline.visuals.toon import preflight, sprites
from pipeline.visuals.toon.types import ToonError
from tests.visuals.toon import test_sprites as plain
from tests.visuals.toon.toon_kit import FIXTURES

Rgb = tuple[int, int, int]
KEY, PALE = (163, 247, 67), (205, 250, 130)  # a painted parka: 40 to 60 levels off the background
SHADE = (95, 160, 40)  # a darker green suit
DARK_KEY = (36, 180, 59)  # its grey is dark enough to pass for ink
INK, WHITE = (15, 15, 15), (250, 250, 250)
H, W, LINE = 640, 480, 9
TOP, BOTTOM, LEFT, RIGHT = 80, 560, 110, 370  # the body, a box
NECK = 220  # the ink line between the white head and the filled coat


def jpeg_like(img: np.ndarray, seed: int = 0) -> np.ndarray:
    """`img` blurred and noisy with its chroma averaged over 2 x 2 px (4:2:0)."""
    soft = plain.soften(img, seed)
    grey = soft.mean(-1, keepdims=True)
    h, w = soft.shape[:2]
    chroma = (soft - grey).reshape(h // 2, 2, w // 2, 2, 3).mean((1, 3))
    return np.clip(grey + chroma.repeat(2, 0).repeat(2, 1), 0, 255).astype(np.float32)


def box(y0: int, y1: int, x0: int, x1: int) -> np.ndarray:
    mask = np.zeros((H, W), bool)
    mask[y0:y1, x0:x1] = True
    return mask


BODY = box(TOP, BOTTOM, LEFT, RIGHT)
COAT = box(NECK + LINE, BOTTOM - LINE, LEFT + LINE, RIGHT - LINE)
DEEP = box(NECK + LINE + 3, BOTTOM - LINE - 3, LEFT + LINE + 3, RIGHT - LINE - 3)


def drawing(coat: Rgb, key: Rgb = KEY, line: int = LINE) -> np.ndarray:
    """A figure on `key`: an inked box with a white head over a coat of the given colour."""
    img = np.empty((H, W, 3), np.float32)
    img[:] = key
    img[BODY] = INK
    img[box(TOP + line, NECK, LEFT + line, RIGHT - line)] = WHITE
    img[box(NECK + line, BOTTOM - line, LEFT + line, RIGHT - line)] = coat
    return img


def gap(img: np.ndarray, px: int, soft: bool = False) -> np.ndarray:
    """`img` with `px` rows of the coat's left outline missing; `soft` fades the green across it."""
    out = img.copy()
    rows = slice(400, 400 + px)
    span = slice(LEFT - 10, LEFT + LINE + 40)
    fade = np.linspace(0, 1, span.stop - span.start)[None, :, None] if soft else None
    if fade is None:
        out[rows, LEFT:LEFT + LINE] = img[0, 0]
    else:
        out[rows, span] = img[0, 0] * (1 - fade) + img[402, W // 2] * fade
    return out


@cache
def keyed(coat: Rgb, key: Rgb = KEY, line: int = LINE) -> tuple[np.ndarray, np.ndarray, sprites.KeyReport]:
    return sprites.key(jpeg_like(drawing(coat, key, line)))


# Enclosed green is fill --------------------------------------------------------------------------

@pytest.mark.parametrize(("coat", "key"), [
    (PALE, KEY), (KEY, KEY), (SHADE, KEY), (DARK_KEY, DARK_KEY), ((120, 210, 140), DARK_KEY),
])
def test_acceptance(coat: Rgb, key: Rgb) -> None:
    """A coat in any green keys like the same coat in white: opaque, fill and not ink, same outer edge."""
    alpha, line, report = keyed(coat, key)
    white_alpha, white_line, white_report = keyed(WHITE, key)
    assert report.ok and white_report.ok
    assert (alpha[DEEP] == 1).all()
    assert line[DEEP].mean() < 0.001
    assert (alpha > 0.5)[~COAT].tolist() == (white_alpha > 0.5)[~COAT].tolist()
    assert np.abs(alpha - white_alpha)[~BODY].max() < 0.1
    assert (line != white_line)[~COAT & BODY].mean() < 0.02
    assert report.residue_share < 0.001
    assert report.opaque_share == pytest.approx(white_report.opaque_share, abs=0.001)


@pytest.mark.parametrize("line_px", [3, 5, 9])
def test_no_clear_hairline_runs_between_the_ink_and_the_green(line_px: int) -> None:
    alpha = keyed(KEY, KEY, line_px)[0]
    assert (alpha > 0.5)[plain.sprites_free_erode(BODY, 2)].all()


def test_green_patches_in_white_are_filled() -> None:
    img = drawing(WHITE)
    yy, xx = np.mgrid[0:H, 0:W]
    patches = COAT & ((yy // 14 + xx // 22) % 2 == 0)
    img[patches] = KEY
    alpha, line, report = sprites.key(jpeg_like(img))
    assert report.ok
    assert (alpha[DEEP] == 1).all() and line[DEEP].mean() < 0.001


def test_a_faint_green_patch_far_from_any_ink_is_filled() -> None:
    img = drawing(WHITE)
    spot = box(360, 400, 220, 260)
    img[spot] = 0.7 * np.array(WHITE) + 0.3 * np.array(KEY)
    alpha, line, report = sprites.key(jpeg_like(img))
    assert report.ok and (alpha[spot] == 1).all() and not line[spot].any()


def test_dark_green_inside_is_ink_and_not_a_hole() -> None:
    img = drawing(WHITE, (31, 226, 42))
    squares = box(360, 420, 180, 300)
    img[squares] = (6, 96, 10)  # the dark squares of a painted chessboard
    alpha, line, report = sprites.key(jpeg_like(img))
    deep = plain.sprites_free_erode(squares, 3)
    assert report.ok and (alpha[deep] == 1).all() and line[deep].all()


def test_a_true_hole_is_filled_too() -> None:
    """Ruling: a ring's hole and a painted lens hold the same green, so both take the tint."""
    img = drawing(WHITE)
    img[box(300, 440, 180, 300)] = INK
    hole = box(312, 428, 192, 288)
    img[hole] = KEY
    alpha, line, report = sprites.key(jpeg_like(img))
    deep = plain.sprites_free_erode(hole, 3)
    assert report.ok and (alpha[deep] == 1).all() and not line[deep].any()


# A gap in the outline ------------------------------------------------------------------------------

@pytest.mark.parametrize("coat", [KEY, PALE])
def test_a_small_gap_counts_as_closed(coat: Rgb) -> None:
    alpha, _, report = sprites.key(jpeg_like(gap(drawing(coat), 4)))
    assert report.ok
    assert (alpha[DEEP] == 1).all()


@pytest.mark.parametrize(("px", "soft"), [(20, False), (20, True), (60, False)])
def test_a_pale_coat_flooded_through_a_gap_is_refused(px: int, soft: bool) -> None:
    report = sprites.key(jpeg_like(gap(drawing(PALE), px, soft)))[2]
    assert {"residue", "hollow"} & set(report.failures)


def test_a_partly_flooded_pale_coat_fails_residue() -> None:
    """Ink creases keep the flood to one sleeve, too little for `hollow`: the tint gives it away."""
    img = drawing(PALE)
    img[box(NECK + LINE, BOTTOM, 170, 179)] = INK
    report = sprites.key(jpeg_like(gap(img, 20)))[2]
    assert "residue" in report.failures and "hollow" not in report.failures


def test_a_body_flooded_with_the_backgrounds_own_green_is_hollow() -> None:
    img = gap(drawing(KEY), 40)
    report = sprites.key(jpeg_like(img))[2]
    assert "hollow" in report.failures
    assert report.hollow_share >= c.SPRITE_HOLLOW_MAX
    assert keyed(KEY)[2].hollow_share < c.SPRITE_HOLLOW_MAX / 2


def test_background_between_two_legs_stays_clear_and_passes() -> None:
    img = drawing(WHITE)
    img[box(380, BOTTOM, 200, 280)] = INK
    legs = box(389, BOTTOM, 209, 271)
    img[legs] = KEY
    img[box(530, BOTTOM, 200, 225)] = INK  # two feet, 30 px apart
    img[box(530, BOTTOM, 255, 280)] = INK
    alpha, _, report = sprites.key(jpeg_like(img))
    assert report.ok
    assert not alpha[box(395, 520, 215, 265)].any()


# What still fails --------------------------------------------------------------------------------

@pytest.mark.parametrize("coat", [WHITE, PALE, KEY])
def test_a_figure_cut_by_the_image_edge_fails_border(coat: Rgb) -> None:
    img = jpeg_like(drawing(coat))[:500]
    assert "border" in sprites.key(img)[2].failures


def test_a_soft_beam_without_an_outline_fails() -> None:
    img = drawing(KEY)
    img[BODY] = KEY
    yy, xx = np.mgrid[0:H, 0:W]
    beam = np.clip(1.4 - np.abs(xx - W / 2) / (30 + yy / 6), 0, 1) * np.clip((yy - 60) / 60, 0, 1)
    beam *= np.clip((H - 60 - yy) / 60, 0, 1)
    img = img * (1 - 0.8 * beam[..., None]) + np.array(WHITE) * 0.8 * beam[..., None]
    assert not sprites.key(jpeg_like(img.astype(np.float32)))[2].ok


def test_a_coat_that_fades_into_the_background_fails() -> None:
    """The outline is missing on one whole side and the pale coat fades out there."""
    img = drawing(PALE)
    fade = np.clip((np.arange(W) - (LEFT - 40)) / 120, 0, 1)[None, :, None]
    rows = slice(NECK + LINE, BOTTOM - LINE)
    coat = img[rows].copy()
    coat[:, LEFT - 40:LEFT + LINE] = PALE
    img[rows] = np.array(KEY) * (1 - fade) + coat * fade
    assert not sprites.key(jpeg_like(img))[2].ok


def test_small_and_thin_drawings_still_fail_opaque_share() -> None:
    img = np.empty((H, W, 3), np.float32)
    img[:] = KEY
    img[box(300, 340, 200, 240)] = INK
    img[box(306, 334, 206, 234)] = KEY
    assert "opaque_share" in sprites.key(jpeg_like(img))[2].failures


# Unchanged ---------------------------------------------------------------------------------------

# What `key` gave before this task: (opaque pixels, line pixels among them)
BEFORE = {
    "lime": (97829, 8529),
    "mid_green": (97821, 8521),
    "framed_card": (97825, 8525),
    "vignette_card": (98947, 9568),
    "white": (99319, 9416),
    "edge_fringe": (97948, 8888),
}


@pytest.mark.parametrize("name", plain.CLEAN)
def test_a_sprite_without_enclosed_green_keys_as_before(name: str) -> None:
    alpha, line, report = sprites.key(plain.cases()[name][0])
    opaque = alpha > 0.5
    assert int(opaque.sum()) == pytest.approx(BEFORE[name][0], abs=5)
    assert int((line & opaque).sum()) == pytest.approx(BEFORE[name][1], abs=5)
    assert report.ok and report.residue_share == 0


# One definition ----------------------------------------------------------------------------------

def test_the_checks_keep_their_order_and_gain_hollow() -> None:
    assert sprites.CHECKS == ("border", "opaque_share", "residue", "rim_ink", "hollow")


def test_load_and_the_key_check_job_agree(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    path = sorted(FIXTURES.glob("*.json"))[0]
    script = Script.model_validate_json(path.read_text(encoding="utf-8"))
    script = script.model_copy(update={"cast": script.cast[:1]})
    cast_id = script.cast[0].id
    jpeg = tmp_path / script.id / f"{cast_id}.jpg"
    jpeg.parent.mkdir()
    jpeg.write_bytes(b"jpeg")
    monkeypatch.setattr(sprites, "decode", lambda _: jpeg_like(drawing(PALE)))
    assert preflight.failing_sprites([script], tmp_path) == []
    assert sprites.load(jpeg, cast_id)[1].ok
    monkeypatch.setattr(sprites, "decode", lambda _: jpeg_like(gap(drawing(KEY), 40)))
    assert preflight.failing_sprites([script], tmp_path) == [(script.id, cast_id)]
    assert "hollow" in preflight.key_flags([script], tmp_path)[0].reason
    with pytest.raises(ToonError, match=r"hollow.*hollow_share=0\.\d+"):
        sprites.load(jpeg, cast_id)


def test_keying_a_full_size_sprite_stays_fast() -> None:
    """About 1 s on one core with numpy; the wide limit only catches a Python loop over the pixels."""
    img = np.pad(jpeg_like(drawing(PALE)), ((192, 192), (272, 272), (0, 0)), mode="edge")
    assert img.shape == (1024, 1024, 3)
    start = time.perf_counter()
    assert sprites.key(img)[2].ok
    assert time.perf_counter() - start < 10

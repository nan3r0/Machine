"""Toon sprite contract (p3g-sprites): keying, key checks, crop, crack, mip chains and drawing.

The key cases are the spike's key_check.py cases (round 6) on a synthetic outlined subject, since
production has no glyphs. Green inside the outline is test_key_fill.py's. Locked.
"""

import shutil
import subprocess
from functools import cache
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from pipeline import constants as c
from pipeline.visuals.toon import sprites
from pipeline.visuals.toon.types import ToonError

LIME, MID_GREEN, WHITE = (155, 235, 85), (85, 180, 80), (250, 250, 250)
INK, FILL = (26, 26, 26), (245, 245, 245)


def ellipse(h: int, w: int, pad: int, line_px: int = 9) -> tuple[np.ndarray, np.ndarray]:
    """(inside, ink) masks of an outlined ellipse h x w in an image `pad` px larger each side."""
    hh, ww = h + 2 * pad, w + 2 * pad
    yy, xx = np.mgrid[0:hh, 0:ww]
    dx, dy = xx + 0.5 - ww / 2, yy + 0.5 - hh / 2
    inside = (dx / (w / 2)) ** 2 + (dy / (h / 2)) ** 2 <= 1
    core = (dx / (w / 2 - line_px)) ** 2 + (dy / (h / 2 - line_px)) ** 2 <= 1
    return inside, inside & ~core


def paint(inside: np.ndarray, ink: np.ndarray, bg: np.ndarray | tuple[int, int, int]) -> np.ndarray:
    base = np.where(ink[..., None], np.array(INK, np.float32), np.array(FILL, np.float32))
    back = np.broadcast_to(np.asarray(bg, np.float32), (*inside.shape, 3))
    return np.where(inside[..., None], base, back).astype(np.float32)


def soften(img: np.ndarray, seed: int = 0) -> np.ndarray:
    """3 x 3 box blur and noise: an anti-aliased, compressed look."""
    p = np.pad(img, ((1, 1), (1, 1), (0, 0)), mode="edge")
    h, w = img.shape[:2]
    blurred = sum(p[y:y + h, x:x + w] for y in range(3) for x in range(3)) / 9
    noise = np.random.default_rng(seed).normal(0, 4, img.shape)
    return np.clip(blurred + noise, 0, 255).astype(np.float32)


@cache
def subject() -> tuple[np.ndarray, np.ndarray]:
    return ellipse(420, 300, 60)


@cache
def cases() -> dict[str, tuple[np.ndarray, bool]]:
    inside, ink = subject()
    h, w = inside.shape
    yy, xx = np.mgrid[0:h, 0:w]
    inset = np.minimum.reduce([yy, xx, h - 1 - yy, w - 1 - xx]).astype(np.float32)
    framed = np.where((inset < 0.05 * min(h, w))[..., None], WHITE, MID_GREEN)
    fade = np.clip((inset - 0.04 * min(h, w)) / 40, 0, 1)[..., None]
    vignette = np.array(WHITE) * (1 - fade) + np.array(LIME) * fade
    card = np.where((inset > 0.03 * min(h, w))[..., None], WHITE, MID_GREEN)
    out = {
        "lime": (soften(paint(inside, ink, LIME)), True),
        "mid_green": (soften(paint(inside, ink, MID_GREEN)), True),
        "framed_card": (soften(paint(inside, ink, framed)), True),
        "vignette_card": (soften(paint(inside, ink, vignette)), True),
        "white": (soften(paint(inside, ink, WHITE)), True),
        "white_card_on_green": (soften(paint(inside, ink, card)), False),
    }
    out["touching_edge"] = (out["lime"][0][int(h * 0.6):], False)
    box = np.zeros((h, w), bool)
    box[100:440, 80:340] = True
    box_ink = box & ~sprites_free_erode(box, 9)
    out["box_subject"] = (soften(paint(box, box_ink, LIME)), True)
    fringe = inside & ~sprites_free_erode(inside, 2)
    img = paint(inside, ink, LIME)
    img[fringe] = 0.7 * img[fringe] + 0.3 * np.array(LIME, np.float32)
    out["edge_fringe"] = (img, True)
    tiny_in, tiny_ink = ellipse(30, 30, 285)
    out["thin_subject"] = (soften(paint(tiny_in, tiny_ink, LIME)), False)
    return out


def sprites_free_erode(mask: np.ndarray, px: int) -> np.ndarray:
    """A plain erode for building test images, so the cases do not depend on the code under test."""
    out = mask.copy()
    for _ in range(px):
        p = np.pad(out, 1, constant_values=True)
        out = p[1:-1, 1:-1] & p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]
    return out


def iou(a: np.ndarray, b: np.ndarray) -> float:
    return float((a & b).sum() / max(1, (a | b).sum()))


# Keying ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", list(cases()))
def test_key_check_passes_clean_line_art_and_fails_the_rest(name: str) -> None:
    img, want = cases()[name]
    assert sprites.key(img)[2].ok == want


CLEAN = ["lime", "mid_green", "framed_card", "vignette_card", "white", "edge_fringe"]


@pytest.mark.parametrize("name", CLEAN)
def test_keyed_alpha_is_the_subject(name: str) -> None:
    alpha, line, _ = sprites.key(cases()[name][0])
    inside, ink = subject()
    assert alpha.dtype == np.float32 and line.dtype == bool and alpha.shape == inside.shape
    assert iou(alpha > 0.5, inside) > 0.95
    assert iou(line & (alpha > 0.5), ink) > 0.7


@pytest.mark.parametrize(("name", "check"), [
    ("touching_edge", "border"),
    ("thin_subject", "opaque_share"),
])
def test_failures_name_the_failed_check(name: str, check: str) -> None:
    report = sprites.key(cases()[name][0])[2]
    assert check in report.failures
    assert list(report.failures) == [k for k in sprites.CHECKS if k in report.failures]


def test_report_samples_the_key_colour() -> None:
    report = sprites.key(cases()["lime"][0])[2]
    got = sprites.rgb(report.key)
    assert report.key == report.key.upper() and len(report.key) == 6
    assert np.abs(got - np.array(LIME)).max() <= 6
    assert report.failures == () and report.border_opaque_px == 0


def test_background_never_takes_ink() -> None:
    img = cases()["white"][0]
    _, ink = subject()
    bg = sprites.background(img)
    assert not (bg & sprites_free_erode(ink, 2)).any()
    assert bg[0, 0] and bg[-1, -1]


def test_erode_takes_cross_steps_and_not_the_image_edge() -> None:
    mask = np.zeros((12, 12), bool)
    mask[2:10, 2:10] = True
    out = sprites.erode(mask, 2)
    assert out.sum() == 16 and out[4:8, 4:8].all()
    diamond = np.zeros((9, 9), bool)
    diamond[4, 4] = True
    for _ in range(2):
        diamond = ~sprites.erode(~diamond, 1)
    assert diamond.sum() == 13
    assert sprites.erode(np.ones((6, 6), bool), 3).all()


# Crop, sprite, crack -----------------------------------------------------------------------------

def test_crop_keeps_the_pad() -> None:
    alpha = np.zeros((100, 100), np.float32)
    alpha[30:50, 40:70] = 1.0
    line = alpha > 0.5
    a, ln = sprites.crop(alpha, line)
    pad = c.SPRITE_CROP_PAD
    assert a.shape == (20 + 2 * pad, 30 + 2 * pad) == ln.shape
    assert a[pad:-pad, pad:-pad].all() and not a[:pad].any()


def test_crop_stops_at_the_image_edge() -> None:
    alpha = np.zeros((50, 50), np.float32)
    alpha[0:10, 45:50] = 1.0
    a, _ = sprites.crop(alpha, alpha > 0.5)
    assert a.shape == (10 + c.SPRITE_CROP_PAD, 5 + c.SPRITE_CROP_PAD)


def block_sprite(seed: str = "rock") -> sprites.Sprite:
    alpha = np.zeros((200, 120), np.float32)
    alpha[20:200, 10:110] = 1.0
    line = (alpha > 0.5) & ~sprites_free_erode(alpha > 0.5, 3)
    return sprites.Sprite(alpha, line, seed)


def test_sprite_measures_its_foot_and_size() -> None:
    s = block_sprite()
    assert (s.h, s.w) == (200, 120)
    assert s.foot_w == 100.0


def test_a_round_base_has_a_narrower_foot_than_its_box() -> None:
    inside, ink = ellipse(200, 160, 4)
    s = sprites.Sprite(inside.astype(np.float32), ink, "pebble")
    assert s.foot_w < 0.8 * s.w


def test_crack_stages_grow_from_the_top_and_repeat_per_seed() -> None:
    s = block_sprite("iceberg")
    assert len(s.stages) == c.SPRITE_CRACK_STEPS
    rows = [np.nonzero(stage.any(axis=1))[0].max() for stage in s.stages]
    assert rows == sorted(rows) and rows[-1] >= 195
    for a, b in zip(s.stages, s.stages[1:], strict=False):
        assert not (a & ~b).any()
    again = block_sprite("iceberg")
    assert all((a == b).all() for a, b in zip(s.stages, again.stages, strict=True))
    assert (s.piece == again.piece).all()


def test_crack_stays_in_its_x_range_and_the_piece_is_right_of_it() -> None:
    s = block_sprite("floe")
    lo, hi = c.SPRITE_CRACK_X_RANGE
    xs = np.nonzero(s.stages[-1].any(axis=0))[0]
    half = max(2.0, s.w * c.SPRITE_CRACK_BAND)
    assert xs.min() >= lo * s.w - half - 1 and xs.max() <= hi * s.w + half + 1
    assert s.piece[:, -1].all() and not s.piece[:, 0].any()
    assert s.piece_x0 == float(np.argmax(s.piece.any(axis=0)))
    assert s.pivot_x == float(np.argmax(s.piece[-1]))


# Mips --------------------------------------------------------------------------------------------

def test_mip_chain_halves_to_the_minimum_with_a_clear_border() -> None:
    colour = np.full((100, 70, 3), 200, np.float32)
    chain = sprites.mip_chain(colour, np.ones((100, 70), np.float32))
    sizes = [(m.shape[0] - 2, m.shape[1] - 2) for m in chain]
    assert sizes[0] == (100, 70)
    for (h0, w0), (h1, w1) in zip(sizes, sizes[1:], strict=False):
        assert (h1, w1) == (h0 // 2, w0 // 2)
    assert min(sizes[-1]) <= c.SPRITE_MIP_MIN_PX < min(sizes[-2])
    for m in chain:
        assert m.dtype == np.float32 and m.shape[2] == 4
        assert not m[0].any() and not m[-1].any() and not m[:, 0].any() and not m[:, -1].any()
    assert chain[0][1, 1].tolist() == [200.0, 200.0, 200.0, 255.0]


def test_mip_chain_is_premultiplied() -> None:
    chain = sprites.mip_chain(np.full((40, 40, 3), 100, np.float32), np.full((40, 40), 0.5, np.float32))
    assert chain[0][5, 5].tolist() == [50.0, 50.0, 50.0, 127.5]


@pytest.mark.parametrize(("tone", "fill_key", "ink_key", "opacity"), [
    ("plain", "fill", "line", 1.0),
    ("accent", "accent", "line", 1.0),
    ("ghost", "fill", "ghost", c.SPRITE_GHOST_ALPHA),
])
def test_tones_colour_the_fill_and_ink(tone: str, fill_key: str, ink_key: str, opacity: float) -> None:
    s = block_sprite()
    level0 = s.mips(tone)[0]
    a = 255 * opacity
    fill_px, ink_px = level0[1 + 100, 1 + 60], level0[1 + 21, 1 + 60]
    assert fill_px[3] == pytest.approx(a)
    assert fill_px[:3] == pytest.approx(sprites.rgb(c.TOON_RGB[fill_key]) * opacity, abs=1e-3)
    assert ink_px[:3] == pytest.approx(sprites.rgb(c.TOON_RGB[ink_key]) * opacity, abs=1e-3)


def test_parts_split_at_the_crack_and_variants_are_cached() -> None:
    s = block_sprite()
    whole, main, piece = (s.mips("plain", part)[0][1:-1, 1:-1, 3] for part in sprites.PARTS)
    assert main + piece == pytest.approx(whole)
    assert (piece[s.piece] == whole[s.piece]).all() and not piece[~s.piece].any()
    assert s.mips("accent", "main", 3) is s.mips("accent", "main", 3)


def test_crack_stages_add_ink() -> None:
    s = block_sprite()
    ink = sprites.rgb(c.TOON_RGB["line"])
    cracked = s.mips("plain", crack=c.SPRITE_CRACK_STEPS + 5)[0][1:-1, 1:-1, :3]
    full = s.stages[-1] & (s.alpha > 0.5)
    assert np.abs(cracked[full] - ink).max() < 1e-3


@pytest.mark.parametrize(("tone", "part"), [("orange", "whole"), ("plain", "half")])
def test_unknown_tone_or_part_is_refused(tone: str, part: str) -> None:
    with pytest.raises(ValueError):
        block_sprite().mips(tone, part)


def test_shadow_is_a_soft_ellipse_in_the_shadow_colour() -> None:
    level0 = sprites.shadow_chain()[0][1:-1, 1:-1]
    w, h = c.SPRITE_SHADOW_SIZE
    assert level0.shape[:2] == (h, w)
    peak = level0[:, :, 3].max()
    assert peak == pytest.approx(255 * c.SPRITE_SHADOW_ALPHA, rel=0.02)
    assert level0[0, 0, 3] == 0 and level0[h // 2, 0, 3] < 0.05 * peak
    centre = level0[h // 2, w // 2]
    assert centre[:3] / (centre[3] / 255) == pytest.approx(sprites.rgb(c.TOON_RGB["shadow"]), abs=0.5)


# Drawing -----------------------------------------------------------------------------------------

def square_chain(side: int = 64, value: float = 200.0) -> list[np.ndarray]:
    return sprites.mip_chain(np.full((side, side, 3), value, np.float32), np.ones((side, side), np.float32))


def test_identity_draw_copies_the_sprite_exactly() -> None:
    layer = np.zeros((100, 100, 4), np.float32)
    sprites.draw(layer, square_chain(), np.array([[1.0, 0, 10], [0, 1.0, 20]]))
    assert (layer[20:84, 10:74] == [200, 200, 200, 255]).all()
    assert not layer[:20].any() and not layer[:, :10].any()
    assert layer[84:, :, 3].max() < 1 and layer[:, 74:, 3].max() < 1  # at most a faint sampling fringe
    assert not layer[86:].any() and not layer[:, 76:].any()


def test_draw_composites_over_what_is_there() -> None:
    layer = np.zeros((100, 100, 4), np.float32)
    layer[...] = [0, 0, 100, 255]
    chain = sprites.mip_chain(np.full((64, 64, 3), 200, np.float32), np.full((64, 64), 0.5, np.float32))
    sprites.draw(layer, chain, np.array([[1.0, 0, 0], [0, 1.0, 0]]))
    assert layer[30, 30].tolist() == pytest.approx([100, 100, 150, 255])


def test_half_scale_draw_keeps_the_area() -> None:
    layer = np.zeros((100, 100, 4), np.float32)
    sprites.draw(layer, square_chain(), np.array([[0.5, 0, 10], [0, 0.5, 10]]))
    assert layer[:, :, 3].sum() / 255 == pytest.approx(32 * 32, rel=0.03)
    assert (layer[12:40, 12:40, 3] == 255).all()


def test_rotated_draw_keeps_the_area() -> None:
    layer = np.zeros((200, 200, 4), np.float32)
    r = np.deg2rad(30)
    rot = np.array([[np.cos(r), -np.sin(r)], [np.sin(r), np.cos(r)]])
    sprites.draw(layer, square_chain(), np.hstack([rot, [[100], [40]]]))
    assert layer[:, :, 3].sum() / 255 == pytest.approx(64 * 64, rel=0.03)


def test_draw_off_the_layer_changes_nothing() -> None:
    layer = np.zeros((100, 100, 4), np.float32)
    sprites.draw(layer, square_chain(), np.array([[1.0, 0, 500], [0, 1.0, -300]]))
    assert not layer.any()


def test_draw_cut_by_the_layer_edge_draws_the_rest() -> None:
    layer = np.zeros((100, 100, 4), np.float32)
    sprites.draw(layer, square_chain(), np.array([[1.0, 0, -32], [0, 1.0, 70]]))
    assert (layer[70:100, 0:32] == [200, 200, 200, 255]).all()
    assert layer[:, 32:, 3].max() < 1 and not layer[:, 34:].any()


# Load --------------------------------------------------------------------------------------------

def test_acceptance(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """A clean Flux-like JPEG loads, keys and draws at half size as its subject; a thin one is refused."""
    jpeg = tmp_path / "rock.jpg"
    jpeg.write_bytes(b"jpeg")
    monkeypatch.setattr(sprites, "decode", lambda path: cases()["lime"][0])
    sprite, _ = sprites.load(jpeg, "rock")
    layer = np.zeros((400, 400, 4), np.float32)
    sprites.draw(layer, sprite.mips("accent"), np.array([[0.5, 0, 50], [0, 0.5, 50]]))
    inside, _ = subject()
    assert layer[:, :, 3].sum() / 255 == pytest.approx(inside.sum() / 4, rel=0.05)
    monkeypatch.setattr(sprites, "decode", lambda path: cases()["touching_edge"][0])
    with pytest.raises(ToonError, match="border"):
        sprites.load(jpeg, "rock")


def test_load_keys_and_crops(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    jpeg = tmp_path / "rock.jpg"
    jpeg.write_bytes(b"jpeg")
    monkeypatch.setattr(sprites, "decode", lambda path: cases()["lime"][0])
    sprite, report = sprites.load(jpeg, "rock")
    assert report.ok
    assert abs(sprite.h - (420 + 2 * c.SPRITE_CROP_PAD)) <= 4
    assert abs(sprite.w - (300 + 2 * c.SPRITE_CROP_PAD)) <= 4


def test_load_refuses_a_failed_key(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    jpeg = tmp_path / "sun-rays.jpg"
    jpeg.write_bytes(b"jpeg")
    monkeypatch.setattr(sprites, "decode", lambda path: cases()["thin_subject"][0])
    with pytest.raises(ToonError, match=r"sun-rays.*opaque_share"):
        sprites.load(jpeg, "sun-rays")


def test_load_refuses_a_missing_file(tmp_path: Path) -> None:
    with pytest.raises(ToonError, match="hydrophone"):
        sprites.load(tmp_path / "hydrophone.jpg", "hydrophone")


@pytest.mark.heavy
def test_decode_reads_a_real_jpeg(tmp_path: Path) -> None:
    assert shutil.which("ffmpeg")
    inside, ink = ellipse(420, 300, 120)  # 660 x 540: both sides inside FLUX_IMAGE_SIDE_PX
    img = soften(paint(inside, ink, LIME)).astype(np.uint8)
    h, w = img.shape[:2]
    jpeg = tmp_path / "rock.jpg"
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{w}x{h}", "-i", "-", "-q:v", "2", str(jpeg)],
        input=img.tobytes(), check=True, timeout=60)
    got = sprites.decode(jpeg)
    assert got.shape == (h, w, 3) and got.dtype == np.float32
    assert np.abs(got - img).mean() < 4
    sprite, report = sprites.load(jpeg, "rock")
    assert report.ok and sprite.h > 400


@pytest.mark.heavy
def test_decode_refuses_a_file_that_is_not_an_image(tmp_path: Path) -> None:
    bad = tmp_path / "bad.jpg"
    bad.write_bytes(b"not a jpeg")
    with pytest.raises(ToonError):
        sprites.decode(bad)


# moved by p3i-retire-tests from visuals/shots/test_polish.py


def test_decode_reads_one_frame_no_bigger_than_the_header_says(monkeypatch: pytest.MonkeyPatch,
                                                               tmp_path: Path) -> None:
    """A JPEG file can hold more frames, or a bigger one, than its first header; FFmpeg must stop there,
    since its output is kept in memory. FFmpeg's own side of this is the heavy tests of test_sprites.py."""
    w, h = 660, 512
    sof = bytes([0xFF, 0xD8, 0xFF, 0xC0, 0, 17, 8, *h.to_bytes(2, "big"), *w.to_bytes(2, "big"), 3])
    jpeg = tmp_path / "rock.jpg"
    jpeg.write_bytes(sof + bytes(20))
    calls: list[list[str]] = []

    def fake_run(args: Any, **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        assert not kwargs.get("shell") and kwargs["timeout"] == c.SPRITE_DECODE_TIMEOUT_S
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, bytes(w * h * 3), b"")

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert sprites.decode(jpeg).shape == (h, w, 3)
    (args,) = calls
    source = args.index("-i")
    cap = int(args[args.index("-max_pixels", 0, source) + 1])  # an input option
    assert 704 * h <= cap < (w + 64) * h, "FFmpeg compares it with the width rounded up to 64"
    assert args[args.index("-frames:v", source) + 1] == "1", "an output option"

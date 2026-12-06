"""Throwaway p3d-toon round 2b: local check of sprites.key on synthetic backgrounds, plus a report on
real Flux JPEGs when their paths are given (decoded by Pillow locally; CI decodes with FFmpeg, which can
differ by a few levels).

Usage: python -m spike.toon.key_check [JPEG ...]
"""

import sys
from pathlib import Path

import numpy as np

from spike.toon import sprites

LIME, MID_GREEN, WHITE = (155, 235, 85), (85, 180, 80), (250, 250, 250)


def blur(img: np.ndarray) -> np.ndarray:
    """3x3 box blur: soft edges like an anti-aliased, compressed image."""
    p = np.pad(img, ((1, 1), (1, 1), (0, 0)), mode="edge")
    h, w = img.shape[:2]
    return sum(p[y : y + h, x : x + w] for y in range(3) for x in range(3)) / 9


def cases() -> dict[str, tuple[np.ndarray, bool]]:
    base = sprites.glyph_image(sprites.glyph_for("rock"))
    subject = np.any(base != (20, 235, 30), axis=-1)
    h, w = subject.shape

    def on(bg: np.ndarray) -> np.ndarray:
        return np.where(subject[..., None], base, bg)

    yy, xx = np.mgrid[0:h, 0:w]
    inset = np.minimum.reduce([yy, xx, h - 1 - yy, w - 1 - xx]).astype(np.float32)
    framed = np.where((inset < 0.05 * min(h, w))[..., None], WHITE, MID_GREEN)
    fade = np.clip((inset - 0.04 * min(h, w)) / 40, 0, 1)[..., None]  # white frame fading into a lime card
    vignette = np.array(WHITE) * (1 - fade) + np.array(LIME) * fade
    card = np.where((inset > 0.03 * min(h, w))[..., None], WHITE, MID_GREEN)  # not keyed: must fall back
    flat = np.ones((h, w, 3), np.float32)
    out = {
        "lime": on(flat * LIME),
        "mid_green": on(flat * MID_GREEN),
        "framed_card": on(framed),
        "vignette_card": on(vignette),
        "white_card_on_green": on(card),
        "white": on(flat * WHITE),
    }
    rng = np.random.default_rng(0)
    res = {
        k: (np.clip(blur(v) + rng.normal(0, 4, v.shape), 0, 255).astype(np.float32), True)
        for k, v in out.items()
    }
    res["blob_touching_edge"] = (res["lime"][0][int(h * 0.6) :], False)
    res["white_card_on_green"] = (res["white_card_on_green"][0], False)
    box = sprites.glyph_image(sprites.glyph_for("camera"))  # an outlined box: a real subject, must pass
    res["box_subject"] = (np.clip(blur(box) + rng.normal(0, 4, box.shape), 0, 255).astype(np.float32), True)
    key = np.array((20, 235, 30), np.float32)  # glyph_image's key
    inner = sprites.erode(subject, 12)
    iy, ix = (np.median(v) for v in np.nonzero(inner))
    # round 6: a 4:2:0 JPEG decoded with nearest chroma upsampling (FFmpeg in CI) smears the key 1 to 2 px
    # into every edge; that fringe must pass, while a key-tinted pocket inside the subject must not
    for name, region, want_ok in (
        ("edge_fringe", subject & ~sprites.erode(subject, 2), True),
        ("tinted_pocket", inner & (np.hypot(yy - iy, xx - ix) <= 20), False),
    ):
        img = base.copy()
        img[region] = 0.7 * img[region] + 0.3 * key
        res[name] = (img, want_ok)
    return res


def iou(a: np.ndarray, b: np.ndarray) -> float:
    return float((a & b).sum() / max(1, (a | b).sum()))


def main(argv: list[str]) -> int:
    ref, _, _ = sprites.key(sprites.glyph_image(sprites.glyph_for("rock")))
    for name, (img, want_ok) in cases().items():
        alpha, _, rep = sprites.key(img)
        score = iou(alpha > 0.5, ref > 0.5) if want_ok and name != "box_subject" else 1.0
        print(name, rep, f"iou {score:.3f}")
        assert rep["ok"] == want_ok, name
        assert not want_ok or score > 0.95, name
    for path in argv:
        from PIL import Image  # local only: CI keys real sprites after an FFmpeg decode

        img = np.asarray(Image.open(Path(path)).convert("RGB"), np.float32)
        alpha, line, rep = sprites.key(img)
        print(Path(path).name, rep)
        view = np.where(line & (alpha > 0.5), 0, np.where(alpha > 0.5, 255, 128)).astype(np.uint8)
        Path("out").mkdir(exist_ok=True)
        Image.fromarray(view).save(Path("out") / f"key_{Path(path).stem}.png")  # grey is keyed out
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

"""Rough local preview of round 2 frames, half size, no FFmpeg: the background, under.ass drawings
(even-odd fills, 1 px edges), the real sprite layer, then over.ass drawings. No text, captions or clip;
libass is the truth. Fake word timings (render.FAKE_WORD_S), so times are not the CI video's times.

Usage: python -m spike.toon.preview SPEC_NAME OUT_PNG [--keyed DIR] [--drop ID] T [T ...]
--keyed DIR: sprites keyed in CI (the artifact's keyed/ folder); missing ones use the round 1 glyphs.
--drop ID: render as if cast member ID's sprite failed: dropped with its beats.
"""

import sys
from pathlib import Path

import numpy as np

from spike.toon import render, sprites
from spike.toon.render import ART_TOP, FPS, PAL, secs, write_png

S = 2  # downscale


def colour(tag: str, block: str) -> np.ndarray:
    i = block.index(tag + "&H") + len(tag) + 2
    bgr = block[i : i + 6]
    return np.array([int(bgr[4:6], 16), int(bgr[2:4], 16), int(bgr[0:2], 16)], np.float32)


def paint(img: np.ndarray, events: list[str], t: float) -> None:
    live = [e for e in events if "\\p1" in e and secs(e.split(",")[1]) <= t < secs(e.split(",")[2])]
    for e in sorted(live, key=lambda e: int(e.split(",")[0].split()[1])):
        block, path = e.split("\\p1}", 1)
        polys = [p / S for p in sprites.bezier_subpaths(path.split("{")[0])]
        clear = int(block.split("\\1a&H", 1)[1][:2], 16) / 255
        if clear < 1:
            mask = sprites.fill_mask(img.shape[:2], polys)
            img[mask] = img[mask] * clear + colour("\\1c", block) * (1 - clear)
        if "\\3c" in block and "\\bord0" not in block:
            for p in polys:
                q = np.vstack([p, p[:1]])
                for (x0, y0), (x1, y1) in zip(q, q[1:], strict=False):
                    n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
                    xs, ys = np.linspace(x0, x1, n).astype(int), np.linspace(y0, y1, n).astype(int)
                    ok = (xs >= 0) & (xs < img.shape[1]) & (ys >= 0) & (ys < img.shape[0])
                    img[ys[ok], xs[ok]] = colour("\\3c", block)


def main(argv: list[str]) -> None:
    keyed = Path(argv[argv.index("--keyed") + 1]) if "--keyed" in argv else None
    gone = {argv[i + 1] for i, a in enumerate(argv) if a == "--drop"}
    flags = ("--keyed", "--drop")
    args = [a for i, a in enumerate(argv) if a not in flags and (i == 0 or argv[i - 1] not in flags)]
    spec, script = render.load_spec(args[0])
    timings, voice_s = render.voice_for(script, Path("."), True)
    starts = render.scene_starts(script, timings)
    windows = list(zip(starts, [*starts[1:], voice_s], strict=True))
    fallback = render.sprite_loader(spec["cast"], None, None, [])

    def sprite_of(cast_id: str) -> sprites.Sprite:
        return (sprites.load_keyed(keyed, cast_id) if keyed else None) or fallback(cast_id)

    scenes, under, over, _ = render.build(spec, script, timings, windows, sprite_of, gone)
    u_ev = [ln for ln in under.splitlines() if ln.startswith("Dialogue:")]
    o_ev = [ln for ln in over.splitlines() if ln.startswith("Dialogue:")]
    frames = []
    for t in map(float, args[2:]):
        k = round(t * FPS)
        img = np.zeros((1920 // S, 1080 // S, 3), np.float32)
        img[:] = sprites.rgb(PAL["bg"])
        paint(img, u_ev, k / FPS)
        layer = np.zeros((1920 - ART_TOP, 1080, 4), np.float32)
        sc = next((s for s in scenes if k in s.cams), None)
        if sc is not None:
            sc.draw_layer(layer, k)
        small = layer[::S, ::S]
        top = ART_TOP // S
        img[top:] = small[..., :3] + img[top:] * (1 - small[..., 3:] / 255)
        paint(img, o_ev, k / FPS)
        frames.append(np.clip(img, 0, 255).astype(np.uint8))
    write_png(Path(args[1]), np.concatenate(frames, 1))


if __name__ == "__main__":
    main(sys.argv[1:])

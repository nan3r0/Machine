"""Rough local preview of round 4 frames, half size, no FFmpeg: the background, under.ass drawings
(even-odd fills, 1 px edges), the real sprite layer, over.ass drawings, then the captions. Text is
a solid box of its measured size in its colour, to show where it lands; no blur or clip; libass is the
truth. Fake word timings (render.FAKE_WORD_S), so times are not the CI video's times.

Usage: python -m spike.toon.preview SPEC_NAME OUT_PNG [--keyed DIR] [--drop ID] [--palette X] T [T ...]
--keyed DIR: sprites keyed in CI (the artifact's keyed/ folder); missing ones use the round 1 glyphs.
--drop ID: render as if cast member ID's sprite failed: dropped with its beats.
--palette X: a sprites.PALETTES key; default the spec's palette, else A.
"""

import re
import sys
from pathlib import Path

import numpy as np

from pipeline.constants import CAPTION_FONT_SIZE
from pipeline.render.captions_ass import build_ass
from pipeline.visuals import diagram
from spike.toon import render, sprites
from spike.toon.render import ART_BOTTOM, ART_TOP, FPS, LAYER_H, PAL, secs, write_png

S = 2  # downscale


def colour(tag: str, block: str) -> np.ndarray:
    i = block.index(tag + "&H") + len(tag) + 2
    bgr = block[i : i + 6]
    return np.array([int(bgr[4:6], 16), int(bgr[2:4], 16), int(bgr[0:2], 16)], np.float32)


def live(events: list[str], t: float) -> list[str]:
    shown = [e for e in events if secs(e.split(",")[1]) <= t < secs(e.split(",")[2])]
    return sorted(shown, key=lambda e: int(e.split(",")[0].split()[1]))


def text_boxes(img: np.ndarray, events: list[str], t: float) -> None:
    """Each shown text event as a box of its measured width and font size, centred on its position."""
    for e in live(events, t):
        text = e.split(",", 9)[9]
        pos = re.search(r"\\(?:pos|move)\(([\d.]+),([\d.]+)", text)
        if "\\p1" in text or pos is None:
            continue
        size = int(m.group(1)) if (m := re.search(r"\\fs(\d+)", text)) else CAPTION_FONT_SIZE
        w = diagram._px(re.sub(r"\{[^}]*\}", "", text), size)
        x, y = float(pos.group(1)), float(pos.group(2))
        x0, x1 = int((x - w / 2) / S), int((x + w / 2) / S)
        y0, y1 = int((y - size / 2) / S), int((y + size / 2) / S)
        rgb = colour("\\1c", text) if "\\1c&H" in text else sprites.rgb(PAL["text"])
        img[max(0, y0) : y1, max(0, x0) : x1] = rgb


def paint(img: np.ndarray, events: list[str], t: float) -> None:
    for e in [e for e in live(events, t) if "\\p1" in e]:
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
    flags = ("--keyed", "--drop", "--palette")
    args = [a for i, a in enumerate(argv) if a not in flags and (i == 0 or argv[i - 1] not in flags)]
    spec, script = render.load_spec(args[0])
    sprites.use_palette(
        argv[argv.index("--palette") + 1] if "--palette" in argv else spec.get("palette", "A")
    )
    timings, voice_s = render.voice_for(script, Path("."), True)
    starts = render.scene_starts(script, timings)
    windows = list(zip(starts, [*starts[1:], voice_s], strict=True))
    fallback = render.sprite_loader(spec["cast"], None, None, [])

    def sprite_of(cast_id: str) -> sprites.Sprite:
        return (sprites.load_keyed(keyed, cast_id) if keyed else None) or fallback(cast_id)

    scenes, under, over, _ = render.build(spec, script, timings, windows, sprite_of, gone)
    u_ev = [ln for ln in under.splitlines() if ln.startswith("Dialogue:")]
    o_ev = [ln for ln in over.splitlines() if ln.startswith("Dialogue:")]
    captions = render.band_captions(build_ass(timings))
    c_ev = [ln for ln in captions.splitlines() if ln.startswith("Dialogue:")]
    frames = []
    for t in map(float, args[2:]):
        k = round(t * FPS)
        img = np.zeros((1920 // S, 1080 // S, 3), np.float32)
        img[:] = sprites.rgb(PAL["bg"])
        paint(img, u_ev, k / FPS)
        layer = np.zeros((LAYER_H, 1080, 4), np.float32)
        sc = next((s for s in scenes if k in s.cams), None)
        if sc is not None:
            sc.draw_layer(layer, k)
        small = layer[::S, ::S]
        top, bottom = ART_TOP // S, ART_BOTTOM // S
        img[top:bottom] = small[..., :3] + img[top:bottom] * (1 - small[..., 3:] / 255)
        paint(img, o_ev, k / FPS)
        text_boxes(img, o_ev + c_ev, k / FPS)
        frames.append(np.clip(img, 0, 255).astype(np.uint8))
    write_png(Path(args[1]), np.concatenate(frames, 1))


if __name__ == "__main__":
    main(sys.argv[1:])

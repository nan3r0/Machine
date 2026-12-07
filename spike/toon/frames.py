"""Real (libass) still frames of a spec without the voice: dry word timings (render.FAKE_WORD_S), the
CI-keyed sprites, and one FFmpeg call per frame. Times are dry times, not the CI video's.

Usage: python -m spike.toon.frames TAG KEYED_DIR OUT_DIR T [T ...]   (TAG: PA or B, render.VIDEOS)
"""

import subprocess
import sys
from pathlib import Path

import numpy as np

from pipeline import constants
from pipeline.constants import FONTS_DIR, FPS, HEIGHT, WIDTH
from pipeline.render import compose
from pipeline.render.captions_ass import build_ass
from spike.toon import render, sprites


def layer_at(scenes: list[render.Scene], k: int) -> np.ndarray:
    """The sprite layer of frame `k` alone."""
    layer = np.zeros((HEIGHT // render.LAYER_DIV, WIDTH // render.LAYER_DIV, 4), np.float32)
    sc = next((s for s in scenes if k in s.cams), None)
    if sc is not None:
        sc.draw_layer(layer, k)
    return layer


def main(argv: list[str]) -> int:
    tag, keyed, out, times = argv[0], Path(argv[1]), Path(argv[2]), [float(t) for t in argv[3:]]
    _, spec_name, div, palette = next(v for v in render.VIDEOS if v[0] == tag)
    render.LAYER_DIV = div
    spec, script = render.load_spec(spec_name)
    sprites.use_palette(palette or spec.get("palette", "A"))
    out.mkdir(parents=True, exist_ok=True)
    timings, voice_s = render.voice_for(script, out, True)
    starts = render.scene_starts(script, timings)
    windows = list(zip(starts, [*starts[1:], voice_s], strict=True))
    glyphs = render.sprite_loader(spec["cast"], None, None, [])

    def sprite_of(cast_id: str) -> sprites.Sprite:  # as preview.py: the CI-keyed sprite, else its glyph
        return sprites.load_keyed(keyed, cast_id) or glyphs(cast_id)

    scenes, under, over, _ = render.build(spec, script, timings, windows, sprite_of, set())
    files = {"under": out / "under.ass", "over": out / "over.ass", "captions": out / "captions.ass"}
    files["under"].write_text(under, encoding="utf-8")
    files["over"].write_text(over, encoding="utf-8")
    files["captions"].write_text(render.plain_captions(build_ass(timings)), encoding="utf-8")
    fonts = f":fontsdir={compose.subtitles_filter_value(render.ROOT / FONTS_DIR)}"
    subs = {k: f"subtitles=filename={compose.subtitles_filter_value(p)}{fonts}" for k, p in files.items()}
    raw = out / "layer.rgba"
    for t in times:
        k = round(t * FPS)
        raw.write_bytes(render.straight_bytes(layer_at(scenes, k)))
        shift = f"setpts=PTS+{k / FPS:.4f}/TB"  # the subtitles filter reads each frame's time
        graph = (
            f"[0:v]{shift},{subs['under']}[u];[1:v]scale={WIDTH}:{HEIGHT},format=rgba,{shift}[s];"
            f"[u][s]overlay=0:0[o];[o]{subs['over']},{subs['captions']}[v]"
        )
        png = out / f"{tag}_{t:06.2f}.png"
        args = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i"]
        args += [f"color=c=0x{render.PAL['bg']}:s={WIDTH}x{HEIGHT}:r={FPS}:d={1 / FPS:.4f}"]
        args += [
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgba",
            "-s",
            f"{WIDTH // div}x{HEIGHT // div}",
            "-i",
            str(raw),
        ]
        args += ["-filter_complex", graph, "-map", "[v]", "-frames:v", "1", str(png)]
        subprocess.run(args, check=True, timeout=constants.COMPOSE_TIMEOUT_S)
        sc = next((s for s in scenes if k in s.cams), None)
        print(png, f"zoom {sc.cams[k].z:.2f} {sc.shot_at(k).kind}" if sc else "")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

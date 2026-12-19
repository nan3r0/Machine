"""Local preview: `python -m spike.shots <out dir>` writes a 4 s mp4 and a still per shot into the
(gitignored) out dir, prints ms per frame, and refreshes spike/shots/frames/ with the small JPEGs the
director spike's critic probe reads. FFmpeg runs with argument lists and no shell."""

import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

from pipeline import constants as c
from pipeline.visuals.toon import sprites as toon_sprites
from spike.shots import shots

CLIP_S = 4.0
FRAMES_DIR = Path(__file__).parent / "frames"
FRAME_W, FRAME_JPEG_Q, FRAME_MAX_BYTES = 540, 6, 150_000
CAST = {
    "bronze-gear": "antikythera-mechanism",
    "rock-lump": "antikythera-mechanism",
    "red-algae": "blood-falls",
    "glacier-cliff": "blood-falls",
}
# name, kind, params, still time, the narration line the still illustrates
SHOT_LIST = [
    (
        "hero-gears",
        "hero",
        {"subject": "bronze-gear", "mark": "none"},
        2.0,
        "Beneath the grime, thirty surviving bronze gears appeared.",
    ),
    (
        "hero-question",
        "hero",
        {"subject": "glacier-cliff", "mark": "question", "tint": "ice"},
        2.0,
        "What could survive under miles of crushing ice to turn water red?",
    ),
    ("hero-check", "hero", {"subject": "red-algae", "mark": "check"}, 2.0, ""),
    (
        "hero-cross",
        "hero",
        {"subject": "red-algae", "mark": "cross"},
        2.0,
        "At first, they blamed red algae. They were wrong.",
    ),
    (
        "xray",
        "xray",
        {"shell": "rock-lump", "inner": "bronze-gear"},
        3.0,
        "Advanced X-ray tomography and deep scanning finally pierced the corroded shell.",
    ),
    (
        "locate-greece",
        "locate",
        {"place": "Greece"},
        3.5,
        "In 1901, divers searched sunken wreckage off the Greek island of Antikythera.",
    ),
    (
        "locate-antarctica",
        "locate",
        {"place": "Antarctica"},
        3.5,
        "In the arid Taylor Valley, silence rules the dry valleys of East Antarctica.",
    ),
]


def ffmpeg(*args: str, data: bytes | None = None) -> None:
    run = subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], input=data, check=False
    )
    if run.returncode:
        sys.exit("ffmpeg failed")


def write_jpeg(img: np.ndarray, path: Path) -> None:
    raw = ["-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{c.WIDTH}x{c.HEIGHT}", "-i", "-"]
    ffmpeg(
        *raw,
        "-vf",
        f"scale={FRAME_W}:-1",
        "-q:v",
        str(FRAME_JPEG_Q),
        "-frames:v",
        "1",
        str(path),
        data=img.tobytes(),
    )
    if path.stat().st_size > FRAME_MAX_BYTES:
        sys.exit(f"{path.name} is over {FRAME_MAX_BYTES} bytes")


def write_png(img: np.ndarray, path: Path) -> None:
    raw = ["-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{c.WIDTH}x{c.HEIGHT}", "-i", "-"]
    ffmpeg(*raw, "-frames:v", "1", str(path), data=img.tobytes())


def write_mp4(kind: str, params: dict[str, str], sprites: dict, path: Path) -> float:
    """Render CLIP_S seconds to `path`; returns ms per frame."""
    count = round(CLIP_S * c.FPS)
    args = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24"]
    args += ["-s", f"{c.WIDTH}x{c.HEIGHT}", "-r", str(c.FPS), "-i", "-", "-c:v", "libx264", "-preset", "fast"]
    args += ["-crf", "20", "-pix_fmt", "yuv420p", str(path)]
    start = time.perf_counter()
    with subprocess.Popen(args, stdin=subprocess.PIPE) as proc:
        assert proc.stdin is not None
        for n in range(count):
            proc.stdin.write(shots.frame(kind, n / c.FPS, sprites, params).tobytes())
        proc.stdin.close()
        if proc.wait():
            sys.exit("ffmpeg failed")
    return (time.perf_counter() - start) * 1000 / count


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    FRAMES_DIR.mkdir(exist_ok=True)
    root = Path("queue/images")
    sprites = {
        cast: toon_sprites.load(root / folder / f"{cast}.jpg", cast)[0] for cast, folder in CAST.items()
    }
    index = []
    for name, kind, params, still_t, sentence in SHOT_LIST:
        img = shots.frame(kind, still_t, sprites, params)
        write_png(img, out / f"{name}.png")
        if sentence:
            write_jpeg(img, FRAMES_DIR / f"{name}.jpg")
            index.append({"file": f"{name}.jpg", "sentence": sentence})
        ms = write_mp4(kind, params, sprites, out / f"{name}.mp4")
        print(f"{name}: {ms:.0f} ms per frame, 65 s = {ms * 65 * c.FPS / 1000:.0f} s")
    (FRAMES_DIR / "frames.json").write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))

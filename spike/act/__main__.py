"""Preview: `python -m spike.act <out dir>` writes a 10 s mp4 per outfit plus the director's three stills.

Timings are `toon.dry_timings` of a queued script. FFmpeg runs from here only, with argument lists.
"""

import json
import subprocess
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from pipeline import constants as c
from pipeline.schema import Script
from pipeline.visuals.toon import dry_timings
from spike.act.act import frame
from spike.act.worker import init_worker, render_at

SCRIPT = Path("queue/approved/antikythera-mechanism.json")
CLIP_S = 10
WORKERS = 6  # each worker holds about 400 MB of float frames
STILL_MAX_BYTES = 150_000
RAW_IN = ["-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{c.WIDTH}x{c.HEIGHT}"]
# Each clip uses its own cues; together they use all six poses.
CLIPS = {
    "doctor": ("street", [(0, "walk"), (6, "point"), (14, "react")]),
    "sailor": ("lab", [(0, "run"), (8, "sit"), (17, "point")]),
    "detective": ("street", [(0, "carry"), (8, "walk"), (19, "react")]),
}
STILL_AT_S = {"doctor": 3.0, "sailor": 6.8, "detective": 8.8}  # mid-action
# What each still's outfit and pose can plausibly show: the historian, the seafarer, the sleuth.
STILL_SENTENCES = {
    "doctor": (
        "Decades passed in silence. Then, in 1951, science historian Derek de Solla Price"
        " began to suspect it was not a simple relic."
    ),
    "sailor": "Among the ruins lay a crusted lump of rock and bronze.",
    "detective": "What was hiding inside this calcified rock?",
}


def _ffmpeg(args: list[str]) -> subprocess.Popen:
    return subprocess.Popen(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], stdin=subprocess.PIPE
    )


def write_still(img: np.ndarray, path: Path) -> None:
    for q in (4, 8, 12, 18):
        proc = _ffmpeg(
            [*RAW_IN, "-i", "-", "-vf", "scale=540:-1", "-frames:v", "1", "-q:v", str(q), str(path)]
        )
        proc.communicate(img.tobytes())
        if proc.returncode or path.stat().st_size <= STILL_MAX_BYTES:
            break
    if proc.returncode:
        sys.exit("ffmpeg failed")


def main(out: Path) -> None:
    script = Script.model_validate_json(SCRIPT.read_text(encoding="utf-8"))
    timings, _ = dry_timings(script)
    out.mkdir(parents=True, exist_ok=True)
    (out / "frames").mkdir(exist_ok=True)
    listing = []
    for outfit, (stage, cues) in CLIPS.items():
        enc = _ffmpeg(
            [
                *RAW_IN,
                "-r",
                str(c.FPS),
                "-i",
                "-",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-crf",
                "23",
                str(out / f"{outfit}_{stage}.mp4"),
            ]
        )
        times = [i / c.FPS for i in range(CLIP_S * c.FPS)]
        with Pool(WORKERS, initializer=init_worker, initargs=(outfit, stage, cues, timings)) as pool:
            for img in pool.imap(render_at, times, chunksize=4):
                enc.stdin.write(img.tobytes())
        enc.stdin.close()
        if enc.wait():
            sys.exit("ffmpeg failed")
        still = frame(outfit, stage, cues, timings, STILL_AT_S[outfit])
        name = f"{outfit}_{stage}.jpg"
        write_still(still, out / "frames" / name)
        listing.append({"file": name, "sentence": STILL_SENTENCES[outfit]})
    (out / "frames" / "frames.json").write_text(json.dumps(listing, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m spike.act <out dir>")
    main(Path(sys.argv[1]))

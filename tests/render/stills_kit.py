"""Helpers for the painted compose tests: synthetic paintings and pixel reads (FFmpeg, heavy only)."""

import subprocess
from pathlib import Path

from pipeline import constants as c

SIDE = 1024  # Flux returns 1024 x 1024
# F1 crops the square to 9:16 (576 x 1024) and scales it to 1080 x 1920.
CROP_SCALE = c.HEIGHT / SIDE


def make_painting(path: Path, rgb: str, square: int = 0, grid: bool = False) -> Path:
    """A SIDE x SIDE JPEG of colour `rgb`, with a white centred square of side `square` if given,
    or a white grid (texture, so a displacement shows)."""
    source = f"color=c=0x{rgb}:s={SIDE}x{SIDE}"
    if grid:
        source += ",drawgrid=w=24:h=24:t=3:c=white"
    if square:
        corner = (SIDE - square) // 2
        source += f",drawbox=x={corner}:y={corner}:w={square}:h={square}:color=white:t=fill"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", source,
                    "-frames:v", "1", "-q:v", "2", str(path)], check=True)
    return path


def row(video: Path, at: float, y: int, height: int = 1) -> bytes:
    """RGB24 bytes of `height` pixel rows from row `y` of the frame at `at` seconds."""
    # On yuv420p, crop rounds h and y down to even, so h=1 becomes an invalid 0; convert first.
    return subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", f"{at:.3f}", "-i", str(video),
         "-frames:v", "1", "-vf", f"format=rgb24,crop={c.WIDTH}:{height}:0:{y}",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        capture_output=True, check=True,
    ).stdout


def pixel(video: Path, at: float, x: int, y: int) -> tuple[int, int, int]:
    line = row(video, at, y)
    return line[3 * x], line[3 * x + 1], line[3 * x + 2]


def white_run(video: Path, at: float, y: int = c.HEIGHT // 2) -> tuple[int, int]:
    """(first, last) x of the near-white pixels on row `y`, the synthetic square's edges."""
    line = row(video, at, y)
    white = [x for x in range(c.WIDTH) if min(line[3 * x:3 * x + 3]) > 200]
    assert white, f"no white square on row {y} at {at} s"
    return white[0], white[-1]


def frame_count(video: Path) -> int:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
         "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", str(video)],
        capture_output=True, text=True, check=True,
    ).stdout
    return int(out.strip())


def near(rgb: tuple[int, int, int], hex_rgb: str, tolerance: int = 40) -> bool:
    want = bytes.fromhex(hex_rgb)
    return all(abs(a - b) <= tolerance for a, b in zip(rgb, want, strict=True))

"""Rough local preview of scenes.ass drawings at given times, half size, no FFmpeg: even-odd fills and
1 px edges, no text. For checking geometry before CI only; libass is the truth.

Usage: python -m spike.toon.preview SCENES_ASS OUT_PNG T [T ...]
"""

import re
import sys
from pathlib import Path

import numpy as np

from spike.toon.render import ART, PAL, secs, write_png

S = 2  # downscale


def subpaths(path: str) -> list[np.ndarray]:
    out: list[list[tuple[float, float]]] = []
    toks, i, cmd = path.split(), 0, ""
    while i < len(toks):
        if toks[i] in ("m", "l", "b"):
            cmd, i = toks[i], i + 1
            if cmd == "m":
                out.append([])
            continue
        n = 6 if cmd == "b" else 2
        v = [float(x) for x in toks[i : i + n]]
        i += n
        if cmd == "b":
            (x0, y0), (x1, y1, x2, y2, x3, y3) = out[-1][-1], v
            for u in np.linspace(0.125, 1, 8):
                a, b_, c, d = (1 - u) ** 3, 3 * u * (1 - u) ** 2, 3 * u * u * (1 - u), u**3
                out[-1].append((a * x0 + b_ * x1 + c * x2 + d * x3, a * y0 + b_ * y1 + c * y2 + d * y3))
        else:
            out[-1].append((v[0], v[1]))
    return [np.array(p) / S for p in out if len(p) > 1]


def fill(img: np.ndarray, polys: list[np.ndarray], rgb: np.ndarray) -> None:
    h, w, _ = img.shape
    toggles = np.zeros((h, w + 1), np.int32)
    for p in polys:
        a, b = p, np.roll(p, -1, axis=0)
        for (x0, y0), (x1, y1) in zip(a, b, strict=True):
            if int(np.ceil(min(y0, y1) - 0.5)) >= int(np.ceil(max(y0, y1) - 0.5)):
                continue
            ys = np.arange(int(np.ceil(min(y0, y1) - 0.5)), int(np.ceil(max(y0, y1) - 0.5)))
            ys = ys[(ys >= 0) & (ys < h)]
            xs = x0 + (ys + 0.5 - y0) * (x1 - x0) / (y1 - y0)
            np.add.at(toggles, (ys, np.clip(np.ceil(xs - 0.5).astype(int), 0, w)), 1)
    img[(np.cumsum(toggles, axis=1)[:, :w] % 2).astype(bool)] = rgb


def edges(img: np.ndarray, polys: list[np.ndarray], rgb: np.ndarray) -> None:
    h, w, _ = img.shape
    for p in polys:
        q = np.vstack([p, p[:1]])
        for (x0, y0), (x1, y1) in zip(q, q[1:], strict=False):
            n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
            xs, ys = np.linspace(x0, x1, n).astype(int), np.linspace(y0, y1, n).astype(int)
            ok = (xs >= 0) & (xs < w) & (ys >= 0) & (ys < h)
            img[ys[ok], xs[ok]] = rgb


def colour(tag: str, text: str) -> np.ndarray:
    bgr = re.search(tag + r"&H([0-9A-F]{6})&", text).group(1)  # type: ignore[union-attr]
    return np.array([int(bgr[4:6], 16), int(bgr[2:4], 16), int(bgr[0:2], 16)], np.uint8)


def frame(events: list[str], t: float) -> np.ndarray:
    img = np.zeros((1920 // S, 1080 // S, 3), np.uint8)
    img[:] = [int(PAL["bg"][k : k + 2], 16) for k in (0, 2, 4)]
    live = [e for e in events if "\\p1" in e and secs(e.split(",")[1]) <= t < secs(e.split(",")[2])]
    for e in sorted(live, key=lambda e: int(e.split(",")[0].split()[1])):
        block, path = e.split("\\p1}", 1)
        polys = subpaths(path.split("{")[0])
        if "\\1a&HFF&" not in block:
            fill(img, polys, colour(r"\\1c", block))
        if "\\3c" in block and "\\bord0" not in block:
            edges(img, polys, colour(r"\\3c", block))
    img[: ART[1] // S, :, :] //= 2  # outside the art area, dimmed so the clip shows
    img[ART[3] // S :, :, :] //= 2
    return img


def main(argv: list[str]) -> None:
    events = [
        ln for ln in Path(argv[0]).read_text(encoding="utf-8").splitlines() if ln.startswith("Dialogue:")
    ]
    write_png(
        Path(argv[1]),
        np.concatenate([frame(events, float(t))[ART[1] // S - 40 : ART[3] // S + 60] for t in argv[2:]], 1),
    )


if __name__ == "__main__":
    main(sys.argv[1:])

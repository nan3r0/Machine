"""Throwaway p3d-toon-round2 paint step (never merged): one Flux line-art sprite per cast member.

Runs only in the spike workflow's `paint` job, the one job with the Cloudflare secrets. Stdlib,
pipeline.constants and flux_cf only: it writes the raw JPEG bytes flux_cf returns and decodes no
pixels (threat model 4.12); keying happens in the render job, which holds no secret.

Usage: python -m spike.toon.paint_sprites SPRITE_DIR
Paints the cast of every spike/toon/*.spec.json whose sprite is missing, at most MAX_CALLS calls, and
always writes SPRITE_DIR/paint.json. Exits 0 on any Flux error, so the job stays green and the
sprite cache is saved.
"""

import hashlib
import json
import sys
from pathlib import Path

from pipeline import constants
from pipeline.visuals import flux_cf

HERE = Path(__file__).parent
MAX_CALLS = 16
NEURONS_PER_CALL = 57.6  # 1024x1024 at FLUX_STEPS 4
STYLE_PREFIX = (
    "Clean black ink line art, thick even outlines, flat white fill, no shading, no text. One subject "
    "alone, fully visible with empty space around it, on a flat solid bright green background that fills "
    "the entire image edge to edge. No border, no card, no vignette, no ground shadow. Subject: "
)


def sprite_name(prompt: str) -> str:
    """File name of a cast prompt's sprite: the sha256 of the prompt as sent, so a sprite is painted once."""
    return hashlib.sha256((STYLE_PREFIX + prompt).encode("utf-8")).hexdigest()[:24] + ".jpg"


def cast_prompts() -> list[str]:
    prompts: list[str] = []
    for spec in sorted(HERE.glob("*.spec.json")):
        for member in json.loads(spec.read_text(encoding="utf-8")).get("cast", []):
            if member["prompt"] not in prompts:
                prompts.append(member["prompt"])
    return prompts


def paint(out: Path) -> dict:
    constants.FLUX_STYLE_PREFIX = STYLE_PREFIX  # flux_cf reads it at call time
    out.mkdir(parents=True, exist_ok=True)
    report: dict = {"calls": 0, "painted": [], "cached": [], "flags": [], "quota_stop": False}
    for prompt in cast_prompts():
        name = sprite_name(prompt)
        if (out / name).is_file():
            report["cached"].append(name)
            continue
        if report["quota_stop"] or report["calls"] >= MAX_CALLS:
            report["flags"].append(f"{name}: not painted, {'quota' if report['quota_stop'] else 'call cap'}")
            continue
        report["calls"] += 1
        try:
            (out / name).write_bytes(flux_cf.generate_image(prompt))
            report["painted"].append(name)
        except flux_cf.FluxQuotaError as error:
            report["quota_stop"] = True
            report["flags"].append(f"{name}: {error}")
        except flux_cf.FluxError as error:
            report["flags"].append(f"{name}: {error}")
    report["neurons"] = round(report["calls"] * NEURONS_PER_CALL, 1)
    return report


def main(argv: list[str]) -> int:
    out = Path(argv[0])
    report = paint(out)
    (out / "paint.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(
        json.dumps({k: report[k] for k in ("calls", "neurons", "quota_stop")}), len(report["flags"]), "flags"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

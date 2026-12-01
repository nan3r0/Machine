"""Paint a batch: one Flux call per scene image, for Workflow A's paint job (task p3c-paint).

Usage: python -m pipeline.visuals.paint SCRIPTS_DIR IMAGES_DIR REPORT_MD

Calls go through the module (`flux_cf.generate_image`), never imported by name, so tests can replace
it. The token and the image bytes are never logged or written anywhere but the image file.
"""

from collections.abc import Sequence
from pathlib import Path

from pipeline.schema import Flag, Script


def paint_batch(scripts: Sequence[Script], images_dir: Path) -> list[Flag]:
    """Paint every scene `image` prompt of `scripts`, in order, and return flags for the PR body.

    Each painting goes to images_dir/<script id>/<n>.jpg, n the 1-based scene number, written only
    after flux_cf.generate_image returned (it checks the image). At most FLUX_MAX_IMAGES_PER_BATCH
    calls. FluxQuotaError stops the batch at once; any other FluxError skips that one image. Every
    prompt that got no painting (an error, the quota or the cap) gets a Flag naming its script and
    scene (Flag.scene is the 0-based scene index, as in batch.py). A script with no prompts makes no
    call and gets no flag.
    """
    raise NotImplementedError("p3c-paint")


def main(argv: list[str] | None = None) -> int:
    """CLI: paint every *.json script in SCRIPTS_DIR into IMAGES_DIR and write REPORT_MD, one
    markdown list line per flag. Returns 0 when it ran (flags or not) and 2 for a missing folder or
    a script that does not parse, with the error on stderr."""
    raise NotImplementedError("p3c-paint")

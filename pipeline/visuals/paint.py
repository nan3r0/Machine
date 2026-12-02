"""Paint a batch: one Flux call per scene image, for Workflow A's paint job (task p3c-paint).

Usage: python -m pipeline.visuals.paint SCRIPTS_DIR IMAGES_DIR REPORT_MD

Calls go through the module (`flux_cf.generate_image`), never imported by name, so tests can replace
it. The token and the image bytes are never logged or written anywhere but the image file.
"""

import re
import sys
from collections.abc import Sequence
from pathlib import Path

from pipeline import constants
from pipeline.schema import Flag, Script
from pipeline.visuals import flux_cf


def paint_batch(scripts: Sequence[Script], images_dir: Path) -> list[Flag]:
    """Paint every scene `image` prompt of `scripts`, in order, and return flags for the PR body.

    Each painting goes to images_dir/<script id>/<n>.jpg, n the 1-based scene number, written only
    after flux_cf.generate_image returned (it checks the image). At most FLUX_MAX_IMAGES_PER_BATCH
    calls. FluxQuotaError stops the batch at once; any other FluxError skips that one image. Every
    prompt that got no painting (an error, the quota or the cap) gets a Flag naming its script and
    scene (Flag.scene is the 0-based scene index, as in batch.py). A script with no prompts makes no
    call and gets no flag.
    """
    flags: list[Flag] = []
    calls = 0
    stopped = ""
    for script in scripts:
        for index, scene in enumerate(script.scenes):
            prompt = scene.visual.data.get("image")
            if not isinstance(prompt, str):
                continue
            if not stopped and calls >= constants.FLUX_MAX_IMAGES_PER_BATCH:
                stopped = "batch image cap reached, not painted"
            if stopped:
                flags.append(Flag(script_id=script.id, scene=index, reason=stopped))
                continue
            calls += 1
            try:
                image = flux_cf.generate_image(prompt)
            except flux_cf.FluxQuotaError as error:
                stopped = "Flux daily quota used up, not painted"
                flags.append(Flag(script_id=script.id, scene=index, reason=f"{stopped}: {error}"))
            except flux_cf.FluxError as error:
                flags.append(Flag(script_id=script.id, scene=index, reason=f"painting failed: {error}"))
            else:
                folder = images_dir / script.id
                folder.mkdir(parents=True, exist_ok=True)
                (folder / f"{index + 1}.jpg").write_bytes(image)
    return flags


def main(argv: list[str] | None = None) -> int:
    """CLI: paint every *.json script in SCRIPTS_DIR into IMAGES_DIR and write REPORT_MD, one
    markdown list line per flag. Returns 0 when it ran (flags or not) and 2 for a missing folder or
    a script that does not parse, with the error on stderr."""
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 3:
        print("usage: python -m pipeline.visuals.paint SCRIPTS_DIR IMAGES_DIR REPORT_MD", file=sys.stderr)
        return 2
    scripts_dir, images_dir, report = Path(args[0]), Path(args[1]), Path(args[2])
    if not scripts_dir.is_dir():
        print(f"scripts folder not found: {scripts_dir}", file=sys.stderr)
        return 2
    try:
        scripts = [
            Script.model_validate_json(path.read_text(encoding="utf-8"))
            for path in sorted(scripts_dir.glob("*.json"))
        ]
    except (OSError, ValueError) as error:
        print(f"cannot read scripts: {error}", file=sys.stderr)
        return 2
    flags = paint_batch(scripts, images_dir)
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text("".join(_flag_line(f) for f in flags), encoding="utf-8")
    return 0


def _flag_line(flag: Flag) -> str:
    """One report line, scene 1-based like the file names. The reason can quote a Cloudflare error
    body and the report goes into a public PR, so it is flattened, clipped and shown as a code span
    whose backtick run is longer than any run inside it (the padding keeps edge backticks inert)."""
    flat = " ".join(flag.reason.split())[: constants.REASON_MAX_CHARS]
    longest = max((len(run) for run in re.findall(r"`+", flat)), default=0)
    ticks = "`" * (longest + 1)
    where = flag.script_id if flag.scene is None else f"{flag.script_id}, scene {flag.scene + 1}"
    return f"- {where}: {ticks} {flat} {ticks}\n"


if __name__ == "__main__":
    sys.exit(main())

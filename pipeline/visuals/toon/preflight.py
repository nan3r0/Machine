"""Workflow A's key check: key every cast sprite of a batch and report the failures for the scripts
PR (task p3g-key-check; owner T2 2026-12-08: a sprite that fails its key check rejects its script,
flagged in the PR, with no glyph fallback).

Usage: python -m pipeline.visuals.toon.preflight SCRIPTS_DIR IMAGES_DIR REPORT_MD

It runs in the `key-check` job of weekly_scripts.yml, which holds no secret (threat model 4.12), after
paint. p3g-wire later adds the dry build to this module, so that job is its only home. Sprites are
decoded and keyed through the `sprites` module (`sprites.decode`, `sprites.key`), never imported by
name, so tests can replace them.
"""

import sys
from collections.abc import Sequence
from pathlib import Path

from pipeline import constants as c
from pipeline.schema import Flag, Script
from pipeline.visuals.toon import sprites
from pipeline.visuals.toon.types import ToonError


def key_flags(scripts: Sequence[Script], images_dir: Path) -> list[Flag]:
    """One Flag (scene None) per cast sprite that cannot be used, scripts and cast in order. For each
    member of each script's cast, images_dir/<script id>/<cast id>.jpg is decoded and keyed. The
    reason starts with "rejected, sprite <cast id>: " and goes on with "not painted" when the file is
    missing, the ToonError text when decode fails, or "key check failed (" + the report's failures
    joined by ", " + ")" when the key report fails; the reason is clipped to REASON_MAX_CHARS. A
    script without a cast gives no flag."""
    flags = []
    for script in scripts:
        for member in script.cast:
            problem = _problem(images_dir / script.id / f"{member.id}.jpg")
            if problem:
                # flattened because the report holds one line per flag
                reason = " ".join(f"rejected, sprite {member.id}: {problem}".split())
                flags.append(Flag(script_id=script.id, scene=None, reason=reason[: c.REASON_MAX_CHARS]))
    return flags


def _problem(jpeg: Path) -> str:
    """Why this sprite cannot be used, or "" when it keys."""
    if not jpeg.is_file():
        return "not painted"
    try:
        report = sprites.key(sprites.decode(jpeg))[2]
    except ToonError as error:
        return str(error)
    return "" if report.ok else f"key check failed ({', '.join(report.failures)})"


def dry_flags(scripts: Sequence[Script], images_dir: Path) -> list[Flag]:
    """The dry build (contract; p3g-wire implements it and adds it to `main`): for each script with a
    cast, scripts in order, `toon.load_sprites(script, images_dir/<script id>)`, `toon.dry_timings`,
    `scene.build` over `toon.windows` ending at the dry voice length, `captions_ass.build_toon_ass` of
    the dry timings and `checks.check`, every step called through its module. A ToonError from any
    step gives one Flag (scene None) with the reason "rejected, dry build: " + its text, clipped to
    REASON_MAX_CHARS, and the next script goes on. A script without a cast gives no flag. Once wired,
    `main` calls it on the scripts that got no key flag and writes its flags after the key flags."""
    raise NotImplementedError("p3g-wire")


def main(argv: list[str] | None = None) -> int:
    """CLI: key the sprites of every *.json script in SCRIPTS_DIR and write REPORT_MD, one markdown
    line "- <script id>: <reason>" per flag (also printed to stdout); an empty file when every sprite
    keys. Returns 0 when it ran (flags or not) and 2 for a wrong argument count, a missing folder or a
    script that does not parse, with the error on stderr."""
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 3:
        usage = "usage: python -m pipeline.visuals.toon.preflight SCRIPTS_DIR IMAGES_DIR REPORT_MD"
        print(usage, file=sys.stderr)
        return 2
    scripts_dir, images_dir, report = Path(args[0]), Path(args[1]), Path(args[2])
    for folder in (scripts_dir, images_dir):
        if not folder.is_dir():
            print(f"folder not found: {folder}", file=sys.stderr)
            return 2
    try:
        scripts = [
            Script.model_validate_json(path.read_text(encoding="utf-8"))
            for path in sorted(scripts_dir.glob("*.json"))
        ]
    except (OSError, ValueError) as error:
        print(f"cannot read scripts: {error}", file=sys.stderr)
        return 2
    text = "".join(f"- {flag.script_id}: {flag.reason}\n" for flag in key_flags(scripts, images_dir))
    print(text, end="")
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

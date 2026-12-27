"""Workflow A's key check: key every cast sprite of a batch and report the failures for the scripts PR
(owner T2 2026-12-08: a sprite that fails its key check rejects its script, flagged in the PR, with no
glyph fallback).

Usage: python -m pipeline.visuals.toon.preflight SCRIPTS_DIR IMAGES_DIR REPORT_MD
       python -m pipeline.visuals.toon.preflight --list SCRIPTS_DIR IMAGES_DIR TARGETS_TXT

It runs in the `key-check` job of weekly_scripts.yml, which holds no secret (threat model 4.12), after
paint. `sprites.decode` is called through its module, never imported by name, so tests can replace it.
"""

import sys
from collections.abc import Iterator, Sequence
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
    return [_flag(script, f"rejected, sprite {cast_id}: {problem}")
            for script, cast_id, problem in _failures(scripts, images_dir)]


def failing_sprites(scripts: Sequence[Script], images_dir: Path) -> list[tuple[str, str]]:
    """(script id, cast id) of every cast sprite that is missing, fails to decode or fails its key
    check, scripts and cast in order: the pairs `key_flags` flags (task p3h-repaint). `main --list`
    writes them one "<script id>/<cast id>" line each for the repaint dispatch."""
    return [(script.id, cast_id) for script, cast_id, _ in _failures(scripts, images_dir)]


def _failures(scripts: Sequence[Script], images_dir: Path) -> Iterator[tuple[Script, str, str]]:
    """(script, cast id, problem) of every cast sprite that cannot be used, scripts and cast in order."""
    for script in scripts:
        for member in script.cast:
            problem = _problem(images_dir / script.id / f"{member.id}.jpg")
            if problem:
                yield script, member.id, problem


def _problem(jpeg: Path) -> str:
    """Why this sprite cannot be used, or "" when it keys."""
    if not jpeg.is_file():
        return "not painted"
    try:
        report = sprites.key(sprites.decode(jpeg))[2]
    except ToonError as error:
        return str(error)
    return "" if report.ok else f"key check failed ({', '.join(report.failures)})"


def _flag(script: Script, reason: str) -> Flag:
    # flattened because the report holds one line per flag
    return Flag(script_id=script.id, scene=None, reason=" ".join(reason.split())[: c.REASON_MAX_CHARS])


def main(argv: list[str] | None = None) -> int:
    """CLI: key the sprites of every *.json script in SCRIPTS_DIR and write REPORT_MD, one markdown line
    "- <script id>: <reason>" per flag (also printed to stdout); an empty file when nothing is flagged.
    With --list first, write the `failing_sprites` to the last path instead, one
    "<script id>/<cast id>" line each. Returns
    0 when it ran (flags or not) and 2 for a wrong argument count, a missing folder or a script that
    does not parse, with the error on stderr."""
    args = sys.argv[1:] if argv is None else argv
    listing = args[:1] == ["--list"]
    if listing:
        args = args[1:]
    if len(args) != 3:
        usage = "usage: python -m pipeline.visuals.toon.preflight [--list] SCRIPTS_DIR IMAGES_DIR OUT_FILE"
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
    if listing:
        text = "".join(f"{sid}/{cast_id}\n" for sid, cast_id in failing_sprites(scripts, images_dir))
    else:
        text = "".join(f"- {flag.script_id}: {flag.reason}\n" for flag in key_flags(scripts, images_dir))
    print(text, end="")
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

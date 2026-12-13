"""Workflow A's key check: key every cast sprite of a batch and report the failures for the scripts
PR (task p3g-key-check; owner T2 2026-12-08: a sprite that fails its key check rejects its script,
flagged in the PR, with no glyph fallback).

Usage: python -m pipeline.visuals.toon.preflight SCRIPTS_DIR IMAGES_DIR REPORT_MD

It runs in the `key-check` job of weekly_scripts.yml, which holds no secret (threat model 4.12), after
paint. p3g-wire later adds the dry build to this module, so that job is its only home. Sprites are
decoded and keyed through the `sprites` module (`sprites.decode`, `sprites.key`), never imported by
name, so tests can replace them.
"""

from collections.abc import Sequence
from pathlib import Path

from pipeline.schema import Flag, Script


def key_flags(scripts: Sequence[Script], images_dir: Path) -> list[Flag]:
    """One Flag (scene None) per cast sprite that cannot be used, scripts and cast in order. For each
    member of each script's cast, images_dir/<script id>/<cast id>.jpg is decoded and keyed. The
    reason starts with "rejected, sprite <cast id>: " and goes on with "not painted" when the file is
    missing, the ToonError text when decode fails, or "key check failed (" + the report's failures
    joined by ", " + ")" when the key report fails; the reason is clipped to REASON_MAX_CHARS. A
    script without a cast gives no flag."""
    raise NotImplementedError("p3g-key-check")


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
    raise NotImplementedError("p3g-key-check")

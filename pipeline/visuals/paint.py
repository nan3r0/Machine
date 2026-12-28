"""Paint a batch: one Flux call per cast sprite, for Workflow A's paint job
(tasks p3c-paint, p3g-paint-sprites).

Usage: python -m pipeline.visuals.paint [--only TARGETS_TXT] SCRIPTS_DIR IMAGES_DIR REPORT_MD

Calls go through the module (`flux_cf.generate_image`), never imported by name, so tests can replace
it. The token and the image bytes are never logged or written anywhere but the image file.
"""

import re
import sys
from collections.abc import Iterable, Iterator, Sequence
from pathlib import Path
from typing import NamedTuple

from pydantic import TypeAdapter

from pipeline import constants
from pipeline.schema import CastId, Flag, Script, ScriptId
from pipeline.visuals import flux_cf

_TARGET = TypeAdapter(tuple[ScriptId, CastId])


class _Image(NamedTuple):
    script_id: str
    cast_id: str
    prompt: str
    over_cap: bool = False  # past CAST_MAX, flagged without a call

    def flag(self, reason: str) -> Flag:
        # The cast id goes first, so clipping the report line cannot drop it.
        return Flag(script_id=self.script_id, scene=None, reason=f"sprite {self.cast_id}: {reason}")


def paint_batch(scripts: Sequence[Script], images_dir: Path) -> list[Flag]:
    """Paint the cast sprites of `scripts`, in order, and return flags for the PR body.

    Each cast member gets one sprite, with SPRITE_STYLE_PREFIX, at images_dir/<script id>/<cast id>.jpg,
    at most CAST_MAX a script. Scenes' visual.data is never read (old `image` prompts get no call).
    A file is written only after flux_cf.generate_image returned (it checks the image). At most
    FLUX_MAX_IMAGES_PER_BATCH calls. FluxQuotaError stops the batch at once; any other FluxError skips
    that one image. Every prompt that got no image (an error, the quota or a cap) gets a Flag naming
    its script and the cast id.
    """
    return _paint((image for script in scripts for image in _images(script)), images_dir)


def _paint(images: Iterable[_Image], images_dir: Path) -> list[Flag]:
    flags: list[Flag] = []
    calls = 0
    stopped = ""
    for image in images:
        if not stopped and calls >= constants.FLUX_MAX_IMAGES_PER_BATCH:
            stopped = "batch image cap reached, not painted"
        if stopped or image.over_cap:
            flags.append(image.flag(stopped or "over the cast cap, not painted"))
            continue
        calls += 1
        try:
            data = _generate(image)
        except flux_cf.FluxQuotaError as error:
            stopped = "Flux daily quota used up, not painted"
            flags.append(image.flag(f"{stopped}: {error}"))
        except flux_cf.FluxError as error:
            flags.append(image.flag(f"painting failed: {error}"))
        else:
            folder = images_dir / image.script_id
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"{image.cast_id}.jpg").write_bytes(data)
    return flags


def repaint(scripts: Sequence[Script], images_dir: Path, targets: Sequence[tuple[str, str]]) -> list[Flag]:
    """Paint again only the cast sprites named in `targets` ((script id, cast id) pairs, task
    p3h-repaint), with SPRITE_STYLE_PREFIX, overwriting images_dir/<script id>/<cast id>.jpg only
    after flux_cf.generate_image returned. Same caps, quota stop and flags as `paint_batch`. A target
    whose script or cast id is not in `scripts` gets a Flag and no call. `main --only TARGETS_TXT`
    reads the targets, one "<script id>/<cast id>" line each; a line that does not match the ScriptId
    and CastId patterns stops the run with exit 2 before any call."""
    sprites = _sprites(scripts)
    wanted = list(dict.fromkeys(targets))  # a repeated target would spend a second call
    unknown = [Flag(script_id=target[0], scene=None, reason=f"sprite {target[1]}: unknown, not painted")
               for target in wanted if target not in sprites]
    # Unknown targets go last, so a bad list cannot push real failures out of the capped report.
    return _paint((sprites[target] for target in wanted if target in sprites), images_dir) + unknown


def _sprites(scripts: Sequence[Script]) -> dict[tuple[str, str], _Image]:
    return {(image.script_id, image.cast_id): image for script in scripts for image in _images(script)}


def _read_targets(path: Path, scripts: Sequence[Script]) -> list[tuple[str, str]]:
    """The "<script id>/<cast id>" lines of `path`. The file is untrusted, so it must be a regular file
    no longer than a list of every sprite in `scripts`, and a ValueError names the line by number only
    and never quotes it into the log of the job that holds the token."""
    if path.is_symlink() or not path.is_file():
        raise ValueError("not a regular file")
    sprites = _sprites(scripts)
    if path.stat().st_size > sum(len(f"{script_id}/{cast_id}\r\n") for script_id, cast_id in sprites):
        raise ValueError("longer than a list of every sprite")
    lines = path.read_text(encoding="utf-8").splitlines()
    if len(lines) > len(sprites):
        raise ValueError("more lines than there are sprites")
    targets = []
    for number, line in enumerate(lines, start=1):
        try:
            targets.append(_TARGET.validate_python(tuple(line.split("/"))))
        except ValueError:
            raise ValueError(f"line {number} is not <script id>/<cast id>") from None
    return targets


def _images(script: Script) -> Iterator[_Image]:
    for index, member in enumerate(script.cast):
        yield _Image(script.id, member.id, member.prompt, index >= constants.CAST_MAX)


def _generate(image: _Image) -> bytes:
    return flux_cf.generate_image(image.prompt, style_prefix=constants.SPRITE_STYLE_PREFIX)


def main(argv: list[str] | None = None) -> int:
    """CLI: paint every *.json script in SCRIPTS_DIR into IMAGES_DIR and write REPORT_MD, one
    markdown list line per flag, up to PAINT_REPORT_MAX_CHARS (every line also goes to stdout).
    With --only TARGETS_TXT first, `repaint` only the sprites it lists.
    Returns 0 when it ran (flags or not) and 2 for a missing folder, a script that does not parse or
    a bad target list, with the error on stderr."""
    args = sys.argv[1:] if argv is None else argv
    targets_file = Path(args[1]) if args[:1] == ["--only"] and len(args) > 1 else None
    if targets_file:
        args = args[2:]
    if len(args) != 3:
        usage = "python -m pipeline.visuals.paint [--only TARGETS_TXT] SCRIPTS_DIR IMAGES_DIR REPORT_MD"
        print(f"usage: {usage}", file=sys.stderr)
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
    if targets_file:
        try:
            targets = _read_targets(targets_file, scripts)
        except (OSError, ValueError) as error:
            print(f"cannot read targets: {error}", file=sys.stderr)
            return 2
        flags = repaint(scripts, images_dir, targets)
    else:
        flags = paint_batch(scripts, images_dir)
    lines = [_flag_line(f) for f in flags]
    print("".join(lines), end="")
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(_report(lines), encoding="utf-8")
    return 0


def _report(lines: list[str]) -> str:
    """The flag lines, or as many whole ones as fit PAINT_REPORT_MAX_CHARS plus a count of the rest."""
    if sum(map(len, lines)) <= constants.PAINT_REPORT_MAX_CHARS:
        return "".join(lines)
    room = constants.PAINT_REPORT_MAX_CHARS - len(_left_out(len(lines)))
    kept: list[str] = []
    for line in lines:
        room -= len(line)
        if room < 0:
            break
        kept.append(line)
    return "".join(kept) + _left_out(len(lines) - len(kept))


def _left_out(count: int) -> str:
    return f"- {count} more flags are in the paint job log\n"


def _flag_line(flag: Flag) -> str:
    """One report line. The reason can quote a Cloudflare error
    body and the report goes into a public PR, so it is flattened, clipped and shown as a code span
    whose backtick run is longer than any run inside it (the padding keeps edge backticks inert)."""
    flat = " ".join(flag.reason.split())[: constants.REASON_MAX_CHARS]
    longest = max((len(run) for run in re.findall(r"`+", flat)), default=0)
    ticks = "`" * (longest + 1)
    return f"- {flag.script_id}: {ticks} {flat} {ticks}\n"


if __name__ == "__main__":
    sys.exit(main())

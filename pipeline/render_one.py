"""Render one script JSON to final.mp4 (task p1-render-cli).

Usage: python -m pipeline.render_one SCRIPT_JSON OUT_DIR [--cache-dir DIR]

Wiring only. Steps are called through their modules (`kokoro.synthesize`, `align.align_words`,
`board.render`, `qa.run_qa`), never imported by name, so tests can replace them with fakes. Every script
is rendered by `board.render`. The cast sprites are read from IMAGES_DIR/<script id>, relative to the
working directory like FONTS_DIR. `--cache-dir` (default DEFAULT_CACHE_DIR) holds the model weights
for both voice and alignment; the Actions workflow caches it between runs.
"""

import argparse
import sys
import traceback
from pathlib import Path

from pipeline.constants import FONTS_DIR, IMAGES_DIR
from pipeline.render import qa
from pipeline.schema import QAReport, Script
from pipeline.script import validate
from pipeline.visuals import board
from pipeline.voice import align, kokoro

DEFAULT_CACHE_DIR = Path(".cache/models")


class ScriptRejected(Exception):
    """The script parses but may not be voiced or published; carries one message per problem."""


def render(script_path: Path, out_dir: Path, cache_dir: Path) -> QAReport:
    """Validate the script, then voice, align, render and QA.

    Every script is rendered by `board.render`.
    Writes voice.wav, final.mp4 and qa.json to `out_dir` (created if missing), the renderer's own files
    beside them, and FFmpeg's log to `out_dir/logs/compose.log`.
    qa.json is written whether QA passes or fails. Raises pydantic.ValidationError for an invalid
    script and ScriptRejected for validate.problems, then ScriptRejected("no whiteboard plan (board)")
    for a script with no `board` (p3i-render), all before any step runs; lets step errors (VoiceError,
    AlignError, ToonError, ComposeError) propagate.
    """
    script = Script.model_validate_json(script_path.read_text(encoding="utf-8"))
    found = validate.problems(script)
    if found:
        raise ScriptRejected(found)
    if script.board is None:
        raise ScriptRejected(["no whiteboard plan (board)"])
    out_dir.mkdir(parents=True, exist_ok=True)
    voice_path = out_dir / "voice.wav"
    images = Path(IMAGES_DIR) / script.id

    kokoro.synthesize(script.narration_text(), voice_path, cache_dir)
    timings = align.align_words(voice_path, script.narration_text(), cache_dir)
    video_path = board.render(script, timings, voice_path, images, out_dir, Path(FONTS_DIR))
    report = qa.run_qa(video_path, voice_path, timings, script.narration_words())
    (out_dir / "qa.json").write_text(report.model_dump_json(indent=2), encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    """CLI entry point. Returns the exit code: 0 when QA passes, 1 when QA fails (each failed
    check printed), 2 for an invalid script or a failed step (the error printed to stderr).
    Never lets an exception escape."""
    parser = argparse.ArgumentParser(prog="pipeline.render_one")
    parser.add_argument("script", type=Path)
    parser.add_argument("out_dir", type=Path)
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR)
    args = parser.parse_args(argv)
    try:
        report = render(args.script, args.out_dir, args.cache_dir)
    except ScriptRejected as rejected:
        print("script rejected:", *rejected.args[0], sep="\n", file=sys.stderr)
        return 2
    # The only real boundary of the CLI. Exit 1 must mean a real QA failure, so any other
    # exception (bad script encoding, a step bug) exits 2 with the full traceback printed.
    except Exception:
        print(f"render failed:\n{traceback.format_exc()}", file=sys.stderr)
        return 2
    for failure in report.failures:
        print(f"QA failed: {failure.check}: {failure.reason}")
    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())

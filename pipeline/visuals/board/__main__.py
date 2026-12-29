"""python -m pipeline.visuals.board SCRIPT_JSON OUT_DIR [--dry] (p3i-render): renders SCRIPT_JSON, a
Script with a `board`, to OUT_DIR/final.mp4 through board.render, with its images from
IMAGES_DIR/<script id> and fonts from FONTS_DIR. With --dry no model loads: the timings are
toon.dry_timings and the voice is OUT_DIR/voice.wav, silence of the dry length at VOICE_SAMPLE_RATE."""

import argparse
import sys
import wave
from pathlib import Path

from pydantic import ValidationError

from pipeline import constants as c
from pipeline.render.compose import ComposeError
from pipeline.schema import Script
from pipeline.visuals import board, toon
from pipeline.visuals.toon.types import ToonError
from pipeline.voice import align, kokoro

CACHE_DIR = Path(".cache/models")


def _write_silence(path: Path, seconds: float) -> None:
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(c.VOICE_SAMPLE_RATE)
        wav.writeframes(bytes(2 * round(seconds * c.VOICE_SAMPLE_RATE)))


def _render(script: Script, out_dir: Path, dry: bool) -> None:
    voice = out_dir / "voice.wav"
    if dry:
        timings, seconds = toon.dry_timings(script)
        _write_silence(voice, seconds)
    else:
        kokoro.synthesize(script.narration_text(), voice, CACHE_DIR)
        timings = align.align_words(voice, script.narration_text(), CACHE_DIR)
    board.render(script, timings, voice, Path(c.IMAGES_DIR) / script.id, out_dir, Path(c.FONTS_DIR))


def main(argv: list[str] | None = None) -> int:
    """Exit 0 when rendered. Exit 2 with one line on stderr for a script that does not parse, has no
    board ("no whiteboard plan (board)", before any voice is made or written), or fails to render
    (ToonError, ComposeError). Without --dry it voices with kokoro and aligns
    with align, as render_one does, but skips validate and QA."""
    parser = argparse.ArgumentParser(prog="pipeline.visuals.board")
    parser.add_argument("script", type=Path)
    parser.add_argument("out_dir", type=Path)
    parser.add_argument("--dry", action="store_true")
    args = parser.parse_args(argv)
    try:
        script = Script.model_validate_json(args.script.read_text(encoding="utf-8"))
        if script.board is None:
            raise ToonError("no whiteboard plan (board)")
        args.out_dir.mkdir(parents=True, exist_ok=True)
        _render(script, args.out_dir, args.dry)
    except (OSError, ValidationError, ToonError, ComposeError) as error:
        # One line: the message can hold untrusted text, and a line of its own could be a workflow command.
        print(f"render failed: {' '.join(str(error).split())}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

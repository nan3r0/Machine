"""python -m pipeline.visuals.board SCRIPT_JSON OUT_DIR [--dry] (p3i-render): renders SCRIPT_JSON, a
Script with a `board`, to OUT_DIR/final.mp4 through board.render, with its images from
IMAGES_DIR/<script id> and fonts from FONTS_DIR. With --dry no model loads: the timings are
toon.dry_timings and the voice is OUT_DIR/voice.wav, silence of the dry length at VOICE_SAMPLE_RATE."""


def main(argv: list[str] | None = None) -> int:
    """Exit 0 when rendered. Exit 2 with one line on stderr for a script that does not parse, has no
    board ("no whiteboard plan (board)", before any voice is made or written), or fails to render
    (ToonError, ComposeError). Without --dry it voices with kokoro and aligns
    with align, as render_one does, but skips validate and QA."""
    raise NotImplementedError("p3i-render")


if __name__ == "__main__":
    raise SystemExit(main())

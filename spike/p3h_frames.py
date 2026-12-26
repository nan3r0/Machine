"""Throwaway: start, middle and end frame of every beat, for review."""

import sys
from pathlib import Path

sys.path.insert(0, ".")

from pipeline.schema import Script, WordTiming  # noqa: E402
from pipeline.visuals import shots  # noqa: E402
from pipeline.render import compose  # noqa: E402
from tests import media  # noqa: E402

script = Script.model_validate_json(Path(sys.argv[1]).read_text(encoding="utf-8"))
out = Path("out/render")
raw = __import__("json").loads((out / "timings.json").read_text(encoding="utf-8"))
timings = [WordTiming.model_validate(t) for t in raw]
wins = shots.windows(script, timings, compose._wav_seconds(out / "voice.wav"))
for i, (start, end, shot) in enumerate(wins):
    times = tuple(round(start + share * (end - start), 2) for share in (0.05, 0.5, 0.95))
    media.extract_frames(out / "final.mp4", f"beat{i:02d}-{shot.kind}", times)
    print(i, shot.kind, times)

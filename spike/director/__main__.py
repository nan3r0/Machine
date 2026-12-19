"""`python -m spike.director <out dir>`: director dry run on clever-hans, then the critic probe.

At most 6 HTTP requests. The model's text goes to the artifact, never raw to the log: the log gets
counts, statuses and capped one-line json.dumps excerpts.
"""

import json
import logging
import sys
from pathlib import Path
from typing import Any

from pipeline.schema import Script
from pipeline.script import gemini
from spike.director import critic, director
from spike.director.beats import split

SCRIPT = Path("queue/approved/clever-hans.json")
MAX_REQUESTS = 6
LOG_EXCERPT_CHARS = 200


class _Attempts(logging.Handler):
    """Collects gemini's own per-attempt lines (model, outcome, time, size, tokens): no key, no text."""

    def __init__(self) -> None:
        super().__init__()
        self.lines: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.lines.append(record.getMessage())


def say(label: str, value: Any) -> None:
    print(f"{label}: {json.dumps(value)[:LOG_EXCERPT_CHARS]}")


def attempt(report: dict[str, Any], name: str, run: Any) -> None:
    """Runs one stage; a GeminiError is recorded (status and a short body excerpt), not raised."""
    before = gemini.requests_sent
    try:
        report[name] = run()
    except gemini.GeminiError as error:
        report[name] = {"error": str(error)[:LOG_EXCERPT_CHARS]}
        say(f"{name} failed", type(error).__name__)
    report[f"{name}_requests"] = gemini.requests_sent - before


def main(out_dir: Path) -> None:
    attempts = _Attempts()
    logging.getLogger("pipeline.script.gemini").addHandler(attempts)
    logging.getLogger("pipeline.script.gemini").setLevel(logging.INFO)
    script = Script.model_validate_json(SCRIPT.read_text(encoding="utf-8"))
    beats = split(script.narration_text())
    report: dict[str, Any] = {"beats": beats}
    attempt(report, "director", lambda: director.direct(script, beats))
    frames = critic.load_frames()
    sent = [*frames, *critic.swapped_pair(frames)]  # the last two verdicts must fail
    report["critic_frames"] = [f["file"] for f in sent]
    attempt(report, "critic", lambda: critic.capped(critic.judge(sent)))
    report["attempts"] = attempts.lines
    report["requests_sent"] = gemini.requests_sent
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    say("beats", len(beats))
    say("requests", gemini.requests_sent)
    say("attempts", attempts.lines)


if __name__ == "__main__":
    main(Path(sys.argv[1]))

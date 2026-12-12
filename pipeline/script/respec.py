"""Give approved scripts without a cast a toon spec (task p3g-respec), a Workflow A dispatch mode.

Usage: python -m pipeline.script.respec SOURCES_DIR QUEUE_DIR OUT_DIR

Logs counts, script ids and the clipped reason a script was left as it was; never prompts, fact
text or the key.
"""

import argparse
import logging
from collections.abc import Mapping
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from pipeline import constants
from pipeline.schema import Flag, Script, SourceFile
from pipeline.script import batch, gemini, generate, sources, validate

log = logging.getLogger(__name__)

PUBLISHED = frozenset({"sample-65s"})  # already published, and a locked fixture


def run(sources_dir: Path, queue_dir: Path, out_dir: Path, now: datetime) -> int:
    """Respec up to `SCRIPTS_PER_BATCH` approved scripts that have no cast, in name order: one
    `generate.write_spec` call each, written back in place, plus `out_dir/pr_body.md`.

    A script with no matching source, or whose result is refused or fails, is left as it was and
    listed in the body. A GeminiQuotaError stops the run; scripts already done are kept. Returns 0
    when at least one script was respecced, else 1 with no body.

    `now` is a timezone-aware UTC datetime. Returns 1 with no call at all when `now` minus either of
    `constants.GEMINI_QUOTA_LAG_HOURS` falls on a weekday in `constants.RESPEC_BLOCKED_WEEKDAYS`:
    Gemini's quota day is the Pacific date, so the respec never shares one with a writer run.
    """
    if any((now - timedelta(hours=lag)).weekday() in constants.RESPEC_BLOCKED_WEEKDAYS
           for lag in constants.GEMINI_QUOTA_LAG_HOURS):
        log.error("this Pacific quota day belongs to the writer, dispatch on another Pacific day")
        return 1
    loaded = sources.load_sources(sources_dir)
    done: list[tuple[Script, SourceFile]] = []
    flags: list[Flag] = []
    left: list[Flag] = []
    stopped: str | None = None
    for path, script in _candidates(queue_dir):
        try:
            source = _source(script, loaded)
            result = _respec(script, source)
        except (generate.GenerateError, gemini.GeminiError) as error:
            left.append(batch._flag(script.id, None, str(error)))
            log.warning("script %s left as it was: %s", script.id, left[-1].reason)
            if isinstance(error, gemini.GeminiQuotaError):
                stopped = "Gemini daily quota used up"
                break
            continue
        result, misses = batch._check_toon(result, source)
        flags += [batch._flag(script.id, scene, reason) for scene, reason in misses]
        done.append((result, source))
        # Written as it is done, so a later failure cannot lose a paid call.
        path.write_text(result.model_dump_json(indent=2) + "\n", encoding="utf-8")
    log.info("%d scripts respecced, %d left as they were, %d flags", len(done), len(left), len(flags))
    if not done:
        return 1
    out_dir.mkdir(parents=True, exist_ok=True)
    body = batch.pr_body(done, flags, left, exhausted=False, stopped=stopped)
    (out_dir / "pr_body.md").write_text(body, encoding="utf-8")
    return 0


def _candidates(queue_dir: Path) -> list[tuple[Path, Script]]:
    found = []
    for path in sorted((queue_dir / "approved").glob("*.json"), key=lambda p: p.name):
        script = Script.model_validate_json(path.read_text(encoding="utf-8"))
        if not script.cast and script.id not in PUBLISHED:
            found.append((path, script))
    return found[: constants.SCRIPTS_PER_BATCH]


def _source(script: Script, loaded: Mapping[str, SourceFile]) -> SourceFile:
    """The source of the script's topic holding every fact it cites, else GenerateError."""
    cited = {i for scene in script.scenes for i in scene.source_fact_ids}
    for source in loaded.values():
        if source.topic == script.topic and cited <= {fact.id for fact in source.facts}:
            return source
    raise generate.GenerateError("no source with this topic and the cited facts")


def _respec(script: Script, source: SourceFile) -> Script:
    """`generate.write_spec`, refused unless only the cast and visual data changed and it validates."""
    result = generate.write_spec(script, source)
    if not result.cast or _fixed_fields(result) != _fixed_fields(script):
        raise generate.GenerateError("the spec has no cast or changes more than the visuals")
    if found := validate.problems(result):
        raise generate.GenerateError("spec rejected: " + "; ".join(found))
    return result


def _fixed_fields(script: Script) -> dict[str, Any]:
    """Everything a respec must not change."""
    data = script.model_dump()
    del data["cast"]
    for scene in data["scenes"]:
        del scene["visual"]["data"]
    return data


def main(argv: list[str] | None = None) -> int:
    """CLI entry point: parses SOURCES_DIR QUEUE_DIR OUT_DIR and calls `run` with
    `datetime.now(timezone.utc)`."""
    parser = argparse.ArgumentParser(prog="pipeline.script.respec")
    parser.add_argument("sources_dir", type=Path)
    parser.add_argument("queue_dir", type=Path)
    parser.add_argument("out_dir", type=Path)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO)
    return run(args.sources_dir, args.queue_dir, args.out_dir, datetime.now(timezone.utc))


if __name__ == "__main__":
    raise SystemExit(main())

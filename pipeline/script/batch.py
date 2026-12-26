"""Weekly batch, the entry point of Workflow A (task p2-batch, PLAN.md sections 5 and 7).

Usage: python -m pipeline.script.batch SOURCES_DIR QUEUE_DIR OUT_DIR

Steps are called through their modules (`sources.load_sources`, `generate.write_script`,
`exact.unsupported`, `semantic.check_script`, ...), never imported by name, so tests can fake them.
Logs counts, script ids and the clipped reason a writer answer was rejected or a script was left
out (the latter is what the PR body shows; either can quote up to REASON_MAX_CHARS of model
output); never prompts, fact text or the key.
"""

import argparse
import logging
import re
from collections.abc import Sequence
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from pipeline import constants
from pipeline.factcheck import exact, normalise, semantic
from pipeline.schema import Flag, LineVerdict, Scene, Script, SourceFile
from pipeline.script import gemini, generate, sources, validate
from pipeline.script.hashtags import hashtag_line

log = logging.getLogger(__name__)


class _Budget:
    """Gemini calls made so far, and how many a rewrite may still spend."""

    def __init__(self) -> None:
        self.writes = 0
        self.checks = 0

    def spare_writes(self, scripts_left: int) -> int:
        return constants.WRITER_MAX_CALLS_PER_BATCH - self.writes - constants.SCRIPT_ATTEMPTS * scripts_left

    def spare_checks(self, scripts_left: int) -> int:
        return constants.CHECKER_MAX_CALLS_PER_BATCH - self.checks - scripts_left


def run(sources_dir: Path, queue_dir: Path, out_dir: Path, run_date: date) -> int:
    """Write up to `constants.SCRIPTS_PER_BATCH` scripts and the PR body; return the exit code.

    1. The first SCRIPTS_PER_BATCH unused sources (`sources.unused_sources`), in slug order. The
       script id is the source slug. publish_after is one day each, in order, starting
       `PUBLISH_LEAD_DAYS` days after `run_date`.
    2. Each script: `generate.write_script` (one writer call; on GenerateError asked again with that
       reason as `problem`, up to `SCRIPT_ATTEMPTS` calls in all); then each scene through
       `exact.unsupported` against its linked fact texts, and the script once through
       `semantic.check_script`. A scene that fails
       either layer (exact tokens, UNSUPPORTED or PARTIAL) is rewritten once (`generate.rewrite_line`)
       and re-checked (exact for that scene, the meaning check again once for the script). Still
       failing, or a rewrite that raises GenerateError: the script stays and gets a Flag for that
       scene with the reason. Then the hook and the loop line go through `exact.unsupported`
       against the union of the facts the scenes cite; a failure is a Flag with scene None
       ("hook: not in the cited facts: ..."), never rewritten, no Gemini call. A hook over
       `HOOK_MAX_WORDS` spoken words (`validate.hook_problem`) is one more Flag with scene None,
       also never rewritten. A fact-check result never stops the run.
    3. Budgets: never more than `WRITER_MAX_CALLS_PER_BATCH` writer calls (each write_script and
       rewrite_line is one) or `CHECKER_MAX_CALLS_PER_BATCH` checker calls (one per check_script),
       counted as they are made. Rewrites never spend what the scripts still to be written need
       (SCRIPT_ATTEMPTS writer calls and one checker call each), so every script in the batch gets written and
       checked before any line is flagged for lack of budget. With too little left, flag instead
       of rewriting.
    4. GeminiError or GenerateError while writing or checking a script: the script is left out and
       listed in the PR body with the reason (a Flag with scene None). The same clipped reason is
       logged as a warning; when every script fails there is no PR body, so the log is then the
       only copy. The loop stops, with no further Gemini call, on a GeminiQuotaError from any
       call (also from a rewrite: it may have landed unchecked, so the script is left out) and
       after `GEMINI_MAX_CONSECUTIVE_ERRORS` scripts in a row left out by a GeminiError. A written
       script or one left out by a GenerateError (Gemini answered) restarts that count; a failed
       rewrite does not add to it. A stop is logged as a warning and shown in the PR body as a
       fixed-text line (`pr_body`, `stopped`); scripts already written still go in the PR.
    5. Writes each script to `queue_dir/approved/<id>.json` and the body to `out_dir/pr_body.md`.
       Flag reasons are clipped to `REASON_MAX_CHARS`.

    The number of Gemini requests this run sent (`gemini.requests_sent`, retries included) is logged
    once, in the summary line, on every path that made a call.

    Returns 0 when at least one script was written. With no unused source, or no script written,
    returns 1 and writes no PR body (the workflow run fails and opens no PR).
    """
    unused = sources.unused_sources(sources.load_sources(sources_dir), queue_dir)
    picked = list(unused.items())[: constants.SCRIPTS_PER_BATCH]
    if not picked:
        log.error("no unused source")
        return 1
    first_day = run_date + timedelta(days=constants.PUBLISH_LEAD_DAYS)
    budget = _Budget()
    requests_before = gemini.requests_sent
    streak = 0
    stopped: str | None = None
    written: list[tuple[Script, SourceFile]] = []
    flags: list[Flag] = []
    left_out: list[Flag] = []
    for number, (slug, source) in enumerate(picked):
        scripts_left = len(picked) - number - 1
        try:
            script = _write(source, slug, first_day + timedelta(days=number), budget)
            script, failures = _check_and_repair(script, source, scripts_left, budget)
        except (generate.GenerateError, gemini.GeminiError) as error:
            flag = _flag(slug, None, str(error))
            left_out.append(flag)
            log.warning("script %s left out: %s", slug, flag.reason)
            streak = streak + 1 if isinstance(error, gemini.GeminiError) else 0
            if isinstance(error, gemini.GeminiQuotaError):
                stopped = "Gemini daily quota used up"
            elif streak >= constants.GEMINI_MAX_CONSECUTIVE_ERRORS:
                stopped = f"{streak} Gemini errors in a row"
            if stopped:
                log.warning("batch stopped early: %s", stopped)
                break
            continue
        streak = 0
        script, visual_flags = _check_visuals(script, source)
        written.append((script, source))
        flags += [_flag(slug, index, reason) for index, reason in failures.items()]
        flags += [_flag(slug, None, reason) for reason in _check_spoken_extras(script, source)]
        if hook_problem := validate.hook_problem(script):
            flags.append(_flag(slug, None, hook_problem))
        flags += [_flag(slug, scene, reason) for scene, reason in visual_flags]
    log.info("%d of %d scripts written, %d flags, %d Gemini requests", len(written), len(picked),
             len(flags), gemini.requests_sent - requests_before)
    if not written:
        return 1
    body = pr_body(written, flags, left_out, exhausted=len(picked) < constants.SCRIPTS_PER_BATCH,
                   stopped=stopped)
    approved = queue_dir / "approved"
    approved.mkdir(parents=True, exist_ok=True)
    for script, _ in written:
        (approved / f"{script.id}.json").write_text(script.model_dump_json(indent=2) + "\n", encoding="utf-8")
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "pr_body.md").write_text(body, encoding="utf-8")
    return 0


def _flag(script_id: str, scene: int | None, reason: str) -> Flag:
    clipped = " ".join(reason.split())[: constants.REASON_MAX_CHARS].strip()
    return Flag(script_id=script_id, scene=scene, reason=clipped or "no reason given")


def _write(source: SourceFile, script_id: str, publish_after: date, budget: _Budget) -> Script:
    """One writer call, asked once more, with the reason, if the answer was rejected.
    GenerateError after the last."""
    retry: dict[str, str] = {}
    for _ in range(constants.SCRIPT_ATTEMPTS - 1):
        budget.writes += 1
        try:
            return generate.write_script(source, script_id, publish_after, **retry)
        except generate.GenerateError as error:
            retry = {"problem": str(error)}
            reason = _flag(script_id, None, str(error)).reason
            log.info("writer answer rejected for %s: %s, asking again", script_id, reason)
    budget.writes += 1
    return generate.write_script(source, script_id, publish_after, **retry)


def _check(script: Script, source: SourceFile, budget: _Budget) -> dict[int, str]:
    """The failing scenes of `script` (index to reason) after the exact and the meaning layer."""
    budget.checks += 1
    verdicts: list[LineVerdict] = semantic.check_script(script, source.facts)
    texts = {fact.id: fact.text for fact in source.facts}
    failures: dict[int, str] = {}
    for index, (scene, verdict) in enumerate(zip(script.scenes, verdicts, strict=True)):
        reasons = []
        missing = exact.unsupported(scene.narration, [texts[i] for i in scene.source_fact_ids])
        if missing:
            reasons.append("not in the linked facts: " + ", ".join(missing))
        if verdict.verdict != "SUPPORTED":
            reasons.append(verdict.reason)
        if reasons:
            failures[index] = "; ".join(reasons)
    return failures


def _check_spoken_extras(script: Script, source: SourceFile) -> list[str]:
    """Reasons the hook or loop line holds a number or name that no cited fact backs. They are
    spoken but cite no fact, so the union of the facts the scenes cite stands in. Never rewritten."""
    texts = {fact.id: fact.text for fact in source.facts}
    cited_ids = {i for scene in script.scenes for i in scene.source_fact_ids}
    cited = [texts[i] for i in sorted(cited_ids)]
    reasons = []
    for label, text in (("hook", script.hook), ("loop line", script.loop_line)):
        missing = exact.unsupported(text, cited)
        if missing:
            reasons.append(f"{label}: not in the cited facts: " + ", ".join(missing))
    return reasons


def _misses(texts: Sequence[str], facts: list[str]) -> list[str]:
    """Tokens of the overlay or diagram strings (checked one by one, unchanged) no fact supports."""
    return list(dict.fromkeys(m for text in texts if text for m in exact.unsupported(text, facts)))


def _check_overlay(data: dict[str, Any], facts: list[str]) -> tuple[dict[str, Any], list[str]]:
    overlay = data.get("overlay")
    if not overlay:
        return data, []
    missing = _misses([overlay["label"], overlay["value"]], facts)
    if not missing:
        return data, []
    return {k: v for k, v in data.items() if k != "overlay"}, missing


def _check_diagram(data: dict[str, Any], facts: list[str]) -> tuple[dict[str, Any], list[str]]:
    """A label miss drops the diagram; a value miss on a steps diagram drops only its values."""
    if "diagram" not in data:
        return data, []
    items = data["items"]
    label_miss = _misses([item["label"] for item in items], facts)
    value_miss = _misses([item["value"] for item in items], facts)
    if not label_miss and not value_miss:
        return data, []
    if not label_miss and data["diagram"] == "steps":
        return {**data, "items": [{**item, "value": ""} for item in items]}, value_miss
    return {k: v for k, v in data.items() if k not in ("diagram", "items")}, label_miss + value_miss


def _statement_misses(text: str, facts: list[str]) -> list[str]:
    """Numbers of a drawn on_screen_text no fact holds. Words are not checked: a title-case
    statement would read as names, and the owner reads the text in the PR body."""
    supported = {number for fact in facts for number in normalise.numbers(fact)}
    return [n for n in dict.fromkeys(normalise.numbers(text)) if n not in supported]


def _place_missing(place: str, facts: list[str]) -> bool:
    """True when no single fact holds `place` as whole words. A place is matched as a name here
    because `exact.unsupported` skips a capitalised first word."""
    def spaced(text: str) -> str:
        return " " + re.sub(r"[\W_]+", " ", text.lower()).strip() + " "

    return not any(spaced(place) in spaced(fact) for fact in facts)


def _check_spec(data: dict[str, Any], facts: list[str]) -> tuple[dict[str, Any], list[str]]:
    """Drop the counter, grid or locate of a toon scene that the cited facts do not back."""
    drop: list[str] = []
    missing: list[str] = []
    if data.get("counter_kind", "none") != "none":
        if misses := _misses([data["counter_label"], data["counter_value"]], facts):
            drop += ["counter_value", "counter_label", "counter_cue"]
            missing += misses
    if data.get("grid_fill") is not None:
        if misses := _misses([str(data["grid_fill"])], facts):
            drop += ["grid_rows", "grid_cols", "grid_fill"]
            missing += misses
    if data.get("locate") and _place_missing(data["locate"]["place"], facts):
        drop.append("locate")
        missing.append(data["locate"]["place"])
    kept = {k: v for k, v in data.items() if k not in drop}
    if "counter_value" in drop:
        kept["counter_kind"] = "none"
    return kept, missing


def _check_toon(script: Script, source: SourceFile) -> tuple[Script, list[tuple[int | None, str]]]:
    """Exact-check each toon scene's headline numbers and spec words, one flag per scene. A headline
    miss keeps the text; a counter, grid or locate miss drops that part."""
    texts = {fact.id: fact.text for fact in source.facts}
    scenes: list[Scene] = []
    flags: list[tuple[int | None, str]] = []
    for index, scene in enumerate(script.scenes):
        facts = [texts[i] for i in scene.source_fact_ids]
        data, missing = _check_spec(scene.visual.data, facts)
        # Spec misses first: a clipped flag must still name what was dropped.
        missing += _statement_misses(scene.on_screen_text, facts)
        if missing:
            flags.append((index, "text or spec not in the cited facts: " + ", ".join(dict.fromkeys(missing))))
        scenes.append(scene.model_copy(update={"visual": scene.visual.model_copy(update={"data": data})}))
    return script.model_copy(update={"scenes": scenes}), flags


def _check_visuals(script: Script, source: SourceFile) -> tuple[Script, list[tuple[int | None, str]]]:
    """Exact-check each overlay and diagram against the facts its scene cites, no Gemini call. A miss
    drops it from the returned script. Overlay misses are one flag per scene; all diagram misses of
    the script are one flag (scene None). In a DIAGRAM_TEMPLATES script the numbers of each
    on_screen_text are checked too: a miss keeps the text and joins that one diagram flag. A painted
    script with too few image prompts gets one flag. A script with a cast is checked by
    `_check_toon` instead."""
    if script.cast:
        return _check_toon(script, source)
    texts = {fact.id: fact.text for fact in source.facts}
    drawn = script.template in constants.DIAGRAM_TEMPLATES
    scenes: list[Scene] = []
    flags: list[tuple[int | None, str]] = []
    diagram_misses: list[str] = []
    for index, scene in enumerate(script.scenes):
        facts = [texts[i] for i in scene.source_fact_ids]
        data, missing = _check_overlay(scene.visual.data, facts)
        if missing:
            flags.append((index, "overlay not in the cited facts: " + ", ".join(missing)))
        data, missing = _check_diagram(data, facts)
        if drawn:
            missing = _statement_misses(scene.on_screen_text, facts) + missing
        if missing:
            diagram_misses.append(f"scene {index + 1}: " + ", ".join(missing))
        scenes.append(scene.model_copy(update={"visual": scene.visual.model_copy(update={"data": data})}))
    if diagram_misses:
        flags.append((None, "diagram text not in the cited facts: " + "; ".join(diagram_misses)))
    prompts = sum(1 for scene in scenes if scene.visual.data.get("image"))
    if script.template in constants.PAINTED_TEMPLATES and prompts < constants.IMAGES_PER_VIDEO[0]:
        needed = constants.IMAGES_PER_VIDEO[0]
        flags.append((None, f"paintings: {prompts} image prompts, at least {needed} needed"))
    return script.model_copy(update={"scenes": scenes}), flags


def _check_and_repair(
    script: Script, source: SourceFile, scripts_left: int, budget: _Budget
) -> tuple[Script, dict[int, str]]:
    """Check once, rewrite each failing scene once while the budget allows, check again if any
    rewrite landed. Returns the script and the scenes that still fail."""
    failures = _check(script, source, budget)
    if not failures or budget.spare_checks(scripts_left) < 1:
        return script, failures
    rewritten = False
    for index, reason in failures.items():
        if budget.spare_writes(scripts_left) < 1:
            break
        budget.writes += 1
        try:
            script = generate.rewrite_line(script, index, source, reason)
        except gemini.GeminiQuotaError:
            raise
        except (generate.GenerateError, gemini.GeminiError):
            log.info("rewrite of %s scene %d failed", script.id, index + 1)
        else:
            rewritten = True
    if rewritten:
        failures = _check(script, source, budget)
    return script, failures


def _longest_run(text: str) -> int:
    return max((len(run) for run in re.findall(r"`+", text)), default=0)


def _code(text: str, compact: bool = False) -> str:
    """One line of model text as an inline code span whose ticks outnumber any run in it. Compact
    pads with spaces only where the text touches a tick (the PR body is tight on room)."""
    flat = " ".join(text.split())
    ticks = "`" * (_longest_run(flat) + 1)
    pad = " " if not compact or not flat or flat[0] == "`" or flat[-1] == "`" else ""
    return f"{ticks}{pad}{flat}{pad}{ticks}"


def _fenced(text: str) -> str:
    fence = "`" * max(3, _longest_run(text) + 1)
    return f"{fence}\n{text}\n{fence}"


def _flag_line(flag: Flag) -> str:
    where = flag.script_id if flag.scene is None else f"{flag.script_id}, scene {flag.scene + 1}"
    return f"- {where}: {_code(flag.reason)}"


def _visual_lines(data: dict[str, Any]) -> list[str]:
    """Camera, motion, overlay and diagram of one scene, every model string as a code span."""
    lines = []
    shot = [_code(data[key], True) for key in ("camera", "motion") if key in data]
    if shot:
        lines.append("Shot: " + " ".join(shot))
    if "overlay" in data:
        overlay = data["overlay"]
        lines.append("Overlay: " + " ".join(_code(overlay[key], True) for key in ("kind", "label", "value")))
    if "diagram" in data:
        items = "; ".join(
            " ".join(_code(text, True) for text in (item["label"], item["value"]) if text.strip())
            for item in data["items"])
        lines.append(f"Diagram: {_code(data['diagram'], True)} {items}")
    return lines


def _spec_line(data: dict[str, Any]) -> str:
    """Ground, member ids, beat cues, counter, locate place and grid of one toon scene, one code
    span per part. Camera, motion and member places stay out: the body is tight on room."""
    parts = [data["ground"], "/".join(m["id"] for m in data["members"]),
             " ".join(b["cue"] for b in data["beats"])]
    if data.get("counter_kind", "none") != "none":
        parts.append(" ".join(data[k] for k in ("counter_kind", "counter_value", "counter_label")))
    if data.get("locate"):
        parts.append(data["locate"]["place"])
    if data.get("grid_rows"):
        parts.append(f"{data['grid_rows']}x{data['grid_cols']} {data['grid_fill']}")
    return "Spec: " + " ".join(_code(part, True) for part in parts)


def _script_section(script: Script, source: SourceFile) -> str:
    facts = {fact.id: fact for fact in source.facts}
    shown: set[int] = set()
    drawn = script.template in constants.DIAGRAM_TEMPLATES
    lines = [f"## {script.id}", f"Hook: {_code(script.hook)}"]
    if script.cast:
        lines.append("Cast:")
        lines += [f"- {_code(m.id, True)} {_code(m.prompt, True)}" for m in script.cast]
    for number, scene in enumerate(script.scenes, 1):
        lines.append(f"Scene {number}: {_code(scene.narration)}")
        if (drawn or script.cast) and scene.on_screen_text.strip():
            lines.append(f"Text: {_code(scene.on_screen_text, True)}")
        data = scene.visual.data
        lines += [_spec_line(data)] if script.cast and data else _visual_lines(data)
        for fact_id in scene.source_fact_ids:
            if fact_id not in shown:
                shown.add(fact_id)
                lines.append(f"- {facts[fact_id].text} {facts[fact_id].url}")
    lines.append(f"Loop line: {_code(script.loop_line)}")
    published = "\n".join([f"Title: {script.title}", f"Description: {script.description}",
                           f"Tags: {', '.join(script.tags)}",
                           f"Hashtags: {hashtag_line(script.tags)}"])
    return "\n".join(lines) + "\n\n" + _fenced(published)


def pr_body(
    written: Sequence[tuple[Script, SourceFile]],
    flags: Sequence[Flag],
    left_out: Sequence[Flag],
    exhausted: bool,
    *,
    stopped: str | None = None,
) -> str:
    """The approval PR body in Markdown, readable on a phone (no wide tables).

    Order: when `exhausted` (fewer unused sources than SCRIPTS_PER_BATCH), a line containing
    "N of SCRIPTS_PER_BATCH: sources exhausted" (N scripts written); when `stopped` is
    given, the line "Stopped early: <stopped>" (`run` passes one of two fixed texts, never an error
    or model text, since the line is plain text); every flag (script id,
    scene number, reason); every left-out script with its reason; then per written script a heading
    naming its id, the hook, each scene's narration with the text and url of each fact it cites
    (each fact's text and url at most once per script, as plain text so the links work), the loop
    line, and the title, description, tags and hashtag line verbatim together in one fenced code block.

    Model output never renders as Markdown (security review of p2-batch): every model-derived string
    (reasons, hook, narration, on_screen_text, loop line, title, description, tags) sits inside a
    fenced code block opened at the start of a line, or an inline code span closed on the same
    line, whose fence is longer than any backtick run in the text. So no link, image, HTML tag or
    comment, and no @mention (GitHub notifies on a bare @name), can come from the model. Only fact
    texts and urls (owner-reviewed sources), script ids and fixed labels are plain text. Under each
    narration of a DIAGRAM_TEMPLATES script, a "Text: " line with the scene's on_screen_text as a
    code span (what the video draws; none for a blank one, and none in a painted script, which does
    not draw it). Then the scene's camera and motion, overlay (kind, label, value) and diagram
    (kind, items) as code spans; image prompts are not shown (they are in the queue JSON in the same PR).
    A toon script (with a cast) lists its cast ids and prompts after the hook, shows every scene's
    "Text: " line, and replaces the camera, overlay and diagram lines with one "Spec: " line (none for
    a scene with empty visual.data: the director plans its shots).
    Raises ValueError when the body would exceed `PR_BODY_MAX_CHARS`; never truncates.
    """
    parts = ["# Weekly scripts for approval"]
    if exhausted:
        parts.append(f"{len(written)} of {constants.SCRIPTS_PER_BATCH}: sources exhausted")
    if stopped:
        parts.append(f"Stopped early: {stopped}")
    if flags:
        parts.append("## Flags\n" + "\n".join(_flag_line(flag) for flag in flags))
    if left_out:
        parts.append("## Left out\n" + "\n".join(_flag_line(flag) for flag in left_out))
    parts += [_script_section(script, source) for script, source in written]
    body = "\n\n".join(parts) + "\n"
    if len(body) > constants.PR_BODY_MAX_CHARS:
        raise ValueError(f"PR body is {len(body)} characters, over {constants.PR_BODY_MAX_CHARS}")
    return body


def main(argv: list[str] | None = None) -> int:
    """CLI entry point: parses SOURCES_DIR QUEUE_DIR OUT_DIR and calls `run` with today's UTC date."""
    parser = argparse.ArgumentParser(prog="pipeline.script.batch")
    parser.add_argument("sources_dir", type=Path)
    parser.add_argument("queue_dir", type=Path)
    parser.add_argument("out_dir", type=Path)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO)
    return run(args.sources_dir, args.queue_dir, args.out_dir, datetime.now(timezone.utc).date())


if __name__ == "__main__":
    raise SystemExit(main())

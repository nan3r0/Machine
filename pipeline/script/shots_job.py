"""Workflow A's director and critic steps (Phase 3h, task p3h-workflow-a). Each mode is one job step.

Usage:
  python -m pipeline.script.shots_job direct SCRIPTS_DIR STATE_JSON
  python -m pipeline.script.shots_job critic SCRIPTS_DIR FRAMES_DIR STATE_JSON [--final]
  python -m pipeline.script.shots_job report STATE_JSON REPORT_MD

SCRIPTS_DIR holds this run's scripts (<id>.json). A script that is left out is deleted from
SCRIPTS_DIR, so open-pr never adds it, and gets a Flag in STATE_JSON. STATE_JSON is {"flags": [Flag
as JSON], "kept": {script id: beats passed}, "redo": [script ids that need new frames]}, created when
missing and carried between jobs as an artifact; it holds model text and is treated as data.
A script file only ever gains or changes its `shots` key: every other key and value stays as it was read,
with none added (a pydantic dump would add defaults), because open-pr refuses any other difference.
director and critic are called through their modules, so tests can replace them. Logs counts and
script ids only. Contract: signatures and docstrings are the Architect's.
"""

import argparse
import json
import logging
import re
import stat
import sys
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from pipeline import constants as c
from pipeline.schema import Flag, Script, ShotPlan
from pipeline.script import director, gemini
from pipeline.script.batch import _code
from pipeline.script.validate import beats
from pipeline.visuals import critic as frame_critic

log = logging.getLogger(__name__)

_NO_QUOTA = "daily Gemini quota reached"
_State = dict[str, Any]


def _inert(text: str) -> str:
    """Printable ASCII on one line, clipped, with every "#[" broken so the runner reads no command."""
    return re.sub(r"[^ -~]", "?", text).replace("#[", "# [")[: c.REASON_MAX_CHARS]


def _load(folder: Path) -> list[tuple[Path, Script]]:
    """Every script, parsed before any call is spent. The error names the file only: pydantic's own
    message holds script text."""
    scripts = []
    for path in sorted(folder.glob("*.json")):
        try:
            scripts.append((path, Script.model_validate_json(path.read_text(encoding="utf-8"))))
        except ValueError:
            raise ValueError(f"{path.name} is not a valid script") from None
    return scripts


def _write_plan(path: Path, plan: ShotPlan) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    data["shots"] = plan.model_dump(mode="json")
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _read_state(path: Path) -> _State:
    if not path.exists():
        return {"flags": [], "kept": {}, "redo": []}
    state: _State = json.loads(path.read_text(encoding="utf-8"))
    return state


def _save_state(path: Path, data: _State) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


def _leave_out(data: _State, path: Path, script_id: str, reason: str) -> None:
    path.unlink()
    flag = Flag(script_id=script_id, scene=None, reason=_inert(reason).strip() or "no reason given")
    data["flags"].append(flag.model_dump())
    data["kept"].pop(script_id, None)
    if script_id in data["redo"]:
        data["redo"].remove(script_id)
    log.info("shots: %s left out", script_id)


def direct(scripts_dir: Path, state: Path) -> int:
    """Give every script without shots a plan (director.direct), write it into its file, scripts in
    sorted order. DirectorError or GeminiError leaves the script out with a Flag naming the reason.
    Stops directing once the next script could pass DIRECTOR_MAX_CALLS_PER_BATCH calls (the rest are
    left out with a flag), and at a GeminiQuotaError (the rest too). Returns the number of scripts
    directed."""
    scripts = _load(scripts_dir)
    data = _read_state(state)
    tried = directed = 0
    quota = False
    for path, script in scripts:
        if script.shots is not None:
            continue
        if quota:
            _leave_out(data, path, script.id, _NO_QUOTA)
        elif (tried + 1) * c.DIRECTOR_ATTEMPTS > c.DIRECTOR_MAX_CALLS_PER_BATCH:
            _leave_out(data, path, script.id, "director call limit of this run reached")
        else:
            tried += 1
            try:
                _write_plan(path, director.direct(script))
                directed += 1
            except gemini.GeminiQuotaError:
                quota = True
                _leave_out(data, path, script.id, _NO_QUOTA)
            except (director.DirectorError, gemini.GeminiError) as error:
                _leave_out(data, path, script.id, str(error))
    _save_state(state, data)
    log.info("shots: %d of %d scripts directed", directed, len(scripts))
    return directed


def _frames(folder: Path, count: int) -> list[bytes] | None:
    """The bytes of folder/<i>.jpg, or None when any is missing. They come from a job that decodes
    untrusted images, so links, non-files and oversized files count as missing, unread."""
    frames = []
    try:
        if folder.is_symlink():
            return None
        for i in range(count):
            path = folder / f"{i}.jpg"
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_size > c.CRITIC_FRAME_MAX_BYTES:
                return None
            frames.append(path.read_bytes())
    except OSError:
        return None
    return frames


def critic(scripts_dir: Path, frames_dir: Path, state: Path, final: bool) -> int:
    """Judge every script in SCRIPTS_DIR that has frames to judge (all with shots on the first run;
    with --final only those the state marks as redone): critic.judge(beat texts, frames_dir/<id>/<i>.jpg
    bytes). All beats pass: kept, its verdict recorded. A fail on the first run: director.redo with the
    failed verdicts, the new plan written and the script marked for new frames; a fail with --final,
    a redo that raises, missing frames, CriticError or GeminiError: left out with a Flag (fails
    closed). So is a script without shots. The frames come from a job that decodes untrusted images: a link,
    anything but a regular file and a file over CRITIC_FRAME_MAX_BYTES (checked before it is read) count as
    missing, and so does any OSError. The reason of a script that fails with --final names the first
    failed beat and its verdict's reason. At most CRITIC_MAX_CALLS_PER_BATCH judge calls per run; scripts
    past it are left out, and at a GeminiQuotaError, from judge or redo, so are that script and the rest
    still to judge, without another call. Returns the number kept or redone."""
    scripts = _load(scripts_dir)
    data = _read_state(state)
    marked = set(data["redo"])
    calls = passed = 0
    quota = False
    for path, script in scripts:
        if final and script.id not in marked:
            continue
        if script.shots is None:
            _leave_out(data, path, script.id, "no shots plan")
            continue
        texts = [beat.text for beat in beats(script)]
        frames = _frames(frames_dir / script.id, len(texts))
        if frames is None:
            _leave_out(data, path, script.id, "frames missing")
        elif quota:
            _leave_out(data, path, script.id, _NO_QUOTA)
        elif calls >= c.CRITIC_MAX_CALLS_PER_BATCH:
            _leave_out(data, path, script.id, "critic call limit of this run reached")
        else:
            calls += 1
            try:
                _judge(data, path, script, texts, frames, final)
                passed += 1
            except gemini.GeminiQuotaError:
                quota = True
                _leave_out(data, path, script.id, _NO_QUOTA)
            except (frame_critic.CriticError, director.DirectorError, gemini.GeminiError) as error:
                _leave_out(data, path, script.id, str(error))
            except ValidationError:
                # A reason pydantic refuses (a lone surrogate) escapes judge as this, not CriticError.
                _leave_out(data, path, script.id, "the critic answer was not readable")
    _save_state(state, data)
    log.info("shots: %d of %d scripts kept or redone", passed, len(scripts))
    return passed


def _judge(data: _State, path: Path, script: Script, texts: list[str], frames: list[bytes],
           final: bool) -> None:
    """Keep a passing script or, on the first run, redo its plan; raise what leaves it out."""
    verdicts = frame_critic.judge(texts, frames)
    failed = [v for v in verdicts if not v.passed]
    if failed and final:
        raise frame_critic.CriticError(f"beat {failed[0].beat}: {failed[0].reason}")
    if script.id in data["redo"]:
        data["redo"].remove(script.id)
    if failed:
        _write_plan(path, director.redo(script, failed))
        data["kept"].pop(script.id, None)
        data["redo"].append(script.id)
    else:
        data["kept"][script.id] = len(verdicts)


def report(state: Path) -> str:
    """The "## Shots" PR section body, without the heading; open-pr and the job log show it as it is. One
    line per left-out script (id and its reason), then one per kept script (id, beats passed), each
    starting "- ". Every string from the state (ids too) is clipped to REASON_MAX_CHARS and stands in
    inline code that no backtick can break, on one line, with anything but printable ASCII replaced.
    "##[" never appears: the runner reads it as a command anywhere in a log line. Whole lines while they
    fit SHOTS_REPORT_MAX_CHARS, then one line counting the rest. With no script in the state, one line
    saying so."""
    data = _read_state(state)
    def quoted(value: object) -> str:
        return _code(_inert(str(value)))

    lines = [f"- {quoted(f['script_id'])}: {quoted(f['reason'])}" for f in data["flags"]]
    lines += [f"- {quoted(i)}: {int(n)} beats passed" for i, n in data["kept"].items()]
    if not lines:
        return "- No script in this run."
    shown = len(lines)
    body = "\n".join(lines)
    while len(body) > c.SHOTS_REPORT_MAX_CHARS:
        shown -= 1
        body = "\n".join([*lines[:shown], f"- {len(lines) - shown} more not shown."])
    return body


def main(argv: list[str] | None = None) -> int:
    """CLI (see the module docstring). Creates the folders of STATE_JSON and REPORT_MD. Returns 0 when it
    ran, also when every script was left out, and 2 with one line on stderr for a missing SCRIPTS_DIR or
    FRAMES_DIR or a script that does not parse. One line, since the error can hold untrusted text and a
    line of its own could be a workflow command; for the same reason it holds no "##["."""
    parser = argparse.ArgumentParser(prog="pipeline.script.shots_job")
    modes = parser.add_subparsers(dest="mode", required=True)
    for mode, names in (("direct", ("scripts_dir", "state")),
                        ("critic", ("scripts_dir", "frames_dir", "state")),
                        ("report", ("state", "target"))):
        command = modes.add_parser(mode)
        for name in names:
            command.add_argument(name, type=Path)
        if mode == "critic":
            command.add_argument("--final", action="store_true")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO)
    try:
        for folder in (getattr(args, "scripts_dir", None), getattr(args, "frames_dir", None)):
            if folder is not None and not folder.is_dir():
                raise ValueError(f"no such folder: {folder}")
        if args.mode == "direct":
            direct(args.scripts_dir, args.state)
        elif args.mode == "critic":
            critic(args.scripts_dir, args.frames_dir, args.state, args.final)
        else:
            args.target.parent.mkdir(parents=True, exist_ok=True)
            args.target.write_text(report(args.state) + "\n", encoding="utf-8")
    # Wide on purpose: STATE_JSON is untrusted, and a traceback could print its text, "##[" included.
    except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError) as error:
        print(f"shots_job: {type(error).__name__}: {_inert(str(error))}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

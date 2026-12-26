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

from pathlib import Path


def direct(scripts_dir: Path, state: Path) -> int:
    """Give every script without shots a plan (director.direct), write it into its file, scripts in
    sorted order. DirectorError or GeminiError leaves the script out with a Flag naming the reason.
    Stops directing once the next script could pass DIRECTOR_MAX_CALLS_PER_BATCH calls (the rest are
    left out with a flag), and at a GeminiQuotaError (the rest too). Returns the number of scripts
    directed."""
    raise NotImplementedError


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
    raise NotImplementedError


def report(state: Path) -> str:
    """The "## Shots" PR section body, without the heading; open-pr and the job log show it as it is. One
    line per left-out script (id and its reason), then one per kept script (id, beats passed), each
    starting "- ". Every string from the state (ids too) is clipped to REASON_MAX_CHARS and stands in
    inline code that no backtick can break, on one line, with anything but printable ASCII replaced.
    "##[" never appears: the runner reads it as a command anywhere in a log line. Whole lines while they
    fit SHOTS_REPORT_MAX_CHARS, then one line counting the rest. With no script in the state, one line
    saying so."""
    raise NotImplementedError


def main(argv: list[str] | None = None) -> int:
    """CLI (see the module docstring). Creates the folders of STATE_JSON and REPORT_MD. Returns 0 when it
    ran, also when every script was left out, and 2 with one line on stderr for a missing SCRIPTS_DIR or
    FRAMES_DIR or a script that does not parse. One line, since the error can hold untrusted text and a
    line of its own could be a workflow command; for the same reason it holds no "##["."""
    raise NotImplementedError

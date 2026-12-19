"""Workflow A's director and critic steps (Phase 3h, task p3h-workflow-a). Each mode is one job step.

Usage:
  python -m pipeline.script.shots_job direct SCRIPTS_DIR STATE_JSON
  python -m pipeline.script.shots_job critic SCRIPTS_DIR FRAMES_DIR STATE_JSON [--final]
  python -m pipeline.script.shots_job report STATE_JSON REPORT_MD

SCRIPTS_DIR holds this run's scripts (<id>.json). A script that is left out is deleted from
SCRIPTS_DIR, so open-pr never adds it, and gets a Flag in STATE_JSON. STATE_JSON is {"flags": [Flag
as JSON], "kept": {script id: beats passed}, "redo": [script ids that need new frames]}, created when
missing and carried between jobs as an artifact; it holds model text and is treated as data.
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
    closed). At most CRITIC_MAX_CALLS_PER_BATCH judge calls per run; scripts past it are left out.
    Returns the number kept or redone."""
    raise NotImplementedError


def report(state: Path) -> str:
    """The "## Shots" PR section body: one line per kept script (id, beats passed) and one per left-out
    script (id and its reason), reasons already clipped to REASON_MAX_CHARS, every model text in inline
    code that no backtick can break; whole lines while they fit SHOTS_REPORT_MAX_CHARS, then one line
    counting the rest."""
    raise NotImplementedError


def main(argv: list[str] | None = None) -> int:
    """CLI (see the module docstring). Returns 0 when it ran, 2 for a missing folder or a script that
    does not parse."""
    raise NotImplementedError

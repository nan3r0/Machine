"""Workflow A's modes and the jobs Phase 3h adds (tasks p3h-repaint and p3h-workflow-a; rulings in
.harness/handoffs/p3h-weekly-workflow-tests.md).

`problems` holds for the workflow before, between and after those two tasks. A new job is optional
until its task is built, but once it exists it obeys every rule here. The modes are checked by
working out which jobs run, because an `if:` with a status function such as `!cancelled()` switches
off the default "every needed job succeeded" gate, and a check for a substring cannot see that.
"""

import copy
from collections.abc import Callable
from typing import Any

import pytest

from tests import workflow_rules as rules
from tests.test_weekly_hardening import DOWNLOADS, RUNNER_TEMP, needs
from tests.test_weekly_workflow import BASE_JOBS, NAME, TASK_JOBS, job_run, uses, workflow

NEW_JOBS = frozenset().union(*TASK_JOBS.values())
# The one step of each job that may hold its secrets (names in rules.SECRET_JOBS), by what it runs.
SECRET_STEPS = {
    "generate": "pipeline.script.batch",
    "paint": "pipeline.visuals.paint",
    "direct": "pipeline.script.shots_job direct",
    "critic": "pipeline.script.shots_job critic",
    "critic-final": "pipeline.script.shots_job critic",
}
# Decoding an untrusted image stays out of every job that holds a secret (threat model 4.12).
DECODERS = ("ffmpeg", "pipeline.visuals.toon.preflight", "pipeline.visuals.shots")
SHOT_CHAIN = ("direct", "frames", "critic", "critic-final")

Workflow = dict[str, Any]


def secret_problems(job_id: str, job: dict[str, Any]) -> list[str]:
    """Secrets sit in the env of the one step that needs them, each under its own name."""
    steps = job.get("steps", [])
    outside = {k: v for k, v in job.items() if k != "steps"}
    found = [f"{job_id}: secret outside a step"] if rules.SECRET_REF.search(str(outside)) else []
    keyed = [s for s in steps if rules.SECRET_REF.search(str(s))]
    if job_id not in SECRET_STEPS:
        return found + [f"{job_id}: holds a secret" for _ in keyed]
    if len(keyed) != 1:
        return [*found, f"{job_id}: {len(keyed)} steps hold a secret, not 1"]
    [step] = keyed
    names = rules.SECRET_JOBS[(NAME, job_id)]
    held = {k: v for k, v in step["env"].items() if rules.SECRET_REF.search(str(v))} if "env" in step else {}
    if held != {name: f"${{{{ secrets.{name} }}}}" for name in names}:
        found.append(f"{job_id}: the step env must hold exactly {sorted(names)}")
    if rules.SECRET_REF.search(str({k: v for k, v in step.items() if k != "env"})):
        found.append(f"{job_id}: secret outside the step env")
    run = str(step.get("run", ""))
    if SECRET_STEPS[job_id] not in run:
        found.append(f"{job_id}: the secret is in a step that does not run {SECRET_STEPS[job_id]}")
    if job_id.startswith("critic") and ("--final" in run) != (job_id == "critic-final"):
        found.append(f"{job_id}: --final belongs to critic-final only")
    text = "\n".join(str(s.get("run", "")) for s in steps)
    return found + [f"{job_id}: runs {tool} beside a secret" for tool in DECODERS if tool in text]


def boundary_problems(wf: Workflow, job_id: str) -> list[str]:
    """What every job the two tasks add must state for itself."""
    job = wf["jobs"][job_id]
    found = []
    if job.get("permissions") != rules.READ_ONLY:
        found.append(f"{job_id}: must state permissions contents: read")
    if not job.get("timeout-minutes"):
        found.append(f"{job_id}: no timeout-minutes")
    if rules.TOKEN_REF.search(str(job)) or "GH_TOKEN" in str(job):
        found.append(f"{job_id}: holds a token")
    if any("cache" in (step.get("with") or {}) for step in uses(wf, job_id, "actions/setup-python")):
        found.append(f"{job_id}: restores a pip cache")
    # The keyless frames jobs may re-check the queue, with the pytest pin validate installs.
    checks = job_run(wf, "validate").splitlines()
    pytest_pin = {line.strip() for line in checks if "pip install" in line and "pytest==" in line}
    allowed = pytest_pin if job_id.startswith("frames") else set()
    for line in job_run(wf, job_id).splitlines():
        hashed = "--require-hashes" in line and "-r requirements-generate.txt" in line
        if "pip install" in line and not hashed and line.strip() not in allowed:
            found.append(f"{job_id}: unhashed install: {line.strip()}")
    return found


def artifact_problems(wf: Workflow) -> list[str]:
    """Known names only, each uploaded once, and never over the checkout. Two downloads into one folder
    would merge, so a script the critic dropped could come back from an earlier artifact."""
    found, uploads = [], []
    for job_id in wf["jobs"]:
        for step in uses(wf, job_id, "actions/upload-artifact"):
            given = step.get("with") or {}
            uploads.append(str(given.get("name")))
            if int(given.get("retention-days", 90)) > 3:
                found.append(f"{job_id}: {given.get('name')} is kept over 3 days")
    found += [f"{name}: uploaded twice" for name in set(uploads) if uploads.count(name) > 1]
    found += [f"{name}: unknown artifact" for name in set(uploads) - set(DOWNLOADS)]
    for job_id in wf["jobs"]:
        folders = []
        for step in uses(wf, job_id, "actions/download-artifact"):
            given = step.get("with") or {}
            name = str(given.get("name"))
            folder = RUNNER_TEMP.sub("RT", str(given.get("path", ""))).rstrip("/")
            folders.append(folder)
            if folder != DOWNLOADS.get(name):
                found.append(f"{job_id}: downloads {name} to {folder!r}")
            if name not in uploads:
                found.append(f"{job_id}: nothing uploads {name}")
        if len(folders) != len(set(folders)):
            found.append(f"{job_id}: two artifacts share a folder")
    open_pr = [(s.get("with") or {}).get("name") for s in uses(wf, "open-pr", "actions/download-artifact")]
    if "critic-final" in wf["jobs"] and "weekly-final" not in open_pr:
        found.append("open-pr: must take the scripts the critic passed (weekly-final)")
    return found


def results(wf: Workflow, inputs: dict[str, bool], failing: str = "", skipping: str = "") -> dict[str, str]:
    """Each job's result when only `failing` fails and `skipping` is skipped. A job
    runs when its `if:` holds; without a status function in it, every job it depends on, directly or
    not, must also have succeeded."""
    jobs = wf["jobs"]
    done: dict[str, str] = {}
    above: dict[str, set[str]] = {}
    while len(done) < len(jobs):
        ready = [j for j in jobs if j not in done and set(needs(jobs[j])) <= set(done)]
        assert ready, "the jobs' needs form a cycle or name an unknown job"
        for job_id in ready:
            direct = needs(jobs[job_id])
            above[job_id] = set(direct).union(*(above[n] for n in direct))
            states = [done[n] for n in above[job_id]]
            gate = rules.condition(jobs[job_id].get("if"), {n: done[n] for n in direct}, inputs, states)
            runs = gate and job_id != skipping
            done[job_id] = "skipped" if not runs else "failure" if job_id == failing else "success"
    return done


def mode_problems(wf: Workflow) -> list[str]:
    """Which jobs run in each mode, and what a failure stops. `repaint` wins over `shots`, which wins
    over `respec`."""
    jobs = set(wf["jobs"])
    given = set((wf["on"]["workflow_dispatch"] or {}).get("inputs") or {})
    found: list[str] = []

    def check(label: str, inputs: dict[str, bool], run: set[str], skip: set[str], failing: str = "",
              skipping: str = "") -> None:
        got = results(wf, inputs, failing, skipping)
        found.extend(f"{label}: {j} does not run" for j in sorted(run & jobs) if got[j] == "skipped")
        found.extend(f"{label}: {j} runs" for j in sorted(skip & jobs) if got[j] != "skipped")

    chain, writing = set(SHOT_CHAIN), {"generate", "validate", "paint", "key-check"}
    modes: dict[str, dict[str, bool]] = {"schedule": {}, "dispatch": dict.fromkeys(given, False)}
    if "respec" in given:
        modes["respec"] = {**modes["dispatch"], "respec": True}
    for label, inputs in modes.items():
        check(label, inputs, writing | chain | {"open-pr"}, {"repaint-list"})
        for bad in ("generate", "validate"):
            check(f"{label}, {bad} fails", inputs, set(), {"paint", "key-check", *chain, "open-pr"}, bad)
        # Until the critic exists, the PR still opens without paintings or the key report.
        for bad in () if "critic" in jobs else ("paint", "key-check"):
            check(f"{label}, {bad} fails", inputs, {"open-pr"}, set(), bad)
    if "shots" in given:
        modes["shots"] = {**modes["dispatch"], "shots": True}
        for also in ({}, {"respec": True}):
            inputs = {**modes["shots"], **also}
            check(f"shots {also}", inputs, chain | {"open-pr"}, writing | {"repaint-list"})
        # Fails closed: a script nobody judged never reaches the PR.
        for label, inputs in modes.items():
            check(f"{label}, nothing to redo", inputs, {"critic-final", "open-pr"}, set(), "", "frames-final")
            for bad in ("direct", "critic", "critic-final"):
                check(f"{label}, {bad} fails", inputs, set(), {"open-pr"}, bad)
    if "repaint" in given:
        repaint = {**modes["dispatch"], "repaint": True}
        off = {"generate", "validate", *chain, "frames-final"}
        for inputs in (repaint, dict.fromkeys(given, True)):
            check(f"repaint {inputs}", inputs, {"repaint-list", "paint", "key-check", "open-pr"}, off)
        check("repaint, the list fails", repaint, set(), {"paint", "key-check", "open-pr"}, "repaint-list")
    return found


def problems(wf: Workflow) -> list[str]:
    jobs = wf["jobs"]
    found = rules.safety_problems(wf, NAME) + artifact_problems(wf) + mode_problems(wf)
    found += [f"unknown job {j}" for j in sorted(set(jobs) - BASE_JOBS - NEW_JOBS)]
    for job_id, job in jobs.items():
        found += secret_problems(job_id, job)
        found += boundary_problems(wf, job_id) if job_id in NEW_JOBS else []
    return found


def test_acceptance() -> None:
    assert problems(workflow()) == []


def job_like(wf: Workflow, job_id: str) -> dict[str, Any]:
    """The job if its task is built, else a clean stand-in, so each bad case below is bad for one reason."""
    if job_id not in wf["jobs"]:
        wf["jobs"][job_id] = {"if": "${{ inputs.repaint }}", "runs-on": "ubuntu-latest", "timeout-minutes": 5,
                              "permissions": {"contents": "read"}, "steps": [{"run": "true"}]}
    job: dict[str, Any] = wf["jobs"][job_id]
    return job


def key_in_the_list_job(wf: Workflow) -> None:
    job_like(wf, "repaint-list")["steps"].append(
        {"run": "true", "env": {"CLOUDFLARE_API_TOKEN": "${{ secrets.CLOUDFLARE_API_TOKEN }}"}})


def write_in_the_list_job(wf: Workflow) -> None:
    job_like(wf, "repaint-list")["permissions"] = {"contents": "write"}


def input_in_a_run_line(wf: Workflow) -> None:
    job_like(wf, "repaint-list")["steps"].append({"run": "echo ${{ inputs.repaint }}"})


def unhashed_install(wf: Workflow) -> None:
    job_like(wf, "repaint-list")["steps"].append({"run": "python -m pip install -q pillow"})


def list_over_the_checkout(wf: Workflow) -> None:
    wf["jobs"]["paint"]["steps"].append(
        {"uses": f"actions/download-artifact@{'0' * 40}", "with": {"name": "weekly-images", "path": "."}})


def unknown_job(wf: Workflow) -> None:
    wf["jobs"]["extra"] = {"if": "${{ inputs.repaint }}", "runs-on": "ubuntu-latest", "steps": []}


def key_for_the_whole_job(wf: Workflow) -> None:
    wf["jobs"]["generate"]["env"] = {"GEMINI_API_KEY": "${{ secrets.GEMINI_API_KEY }}"}


def paint_ignores_validate(wf: Workflow) -> None:
    wf["jobs"]["paint"]["if"] = "${{ !cancelled() }}"


def open_pr_ignores_validate(wf: Workflow) -> None:
    old = str(wf["jobs"]["open-pr"]["if"]).removeprefix("${{").removesuffix("}}")
    wf["jobs"]["open-pr"]["if"] = f"${{{{ ({old}) || !cancelled() }}}}"


def paint_decodes(wf: Workflow) -> None:
    wf["jobs"]["paint"]["steps"].append({"run": "sudo apt-get install -y ffmpeg"})


@pytest.mark.parametrize(("spoil", "expected"), [
    (key_in_the_list_job, "repaint-list: holds a secret"),
    (write_in_the_list_job, "repaint-list: must state permissions"),
    (input_in_a_run_line, "expression inside run"),
    (unhashed_install, "repaint-list: unhashed install"),
    (list_over_the_checkout, "paint: downloads weekly-images to '.'"),
    (unknown_job, "unknown job extra"),
    (key_for_the_whole_job, "generate: secret outside a step"),
    (paint_ignores_validate, "validate fails: paint runs"),
    (open_pr_ignores_validate, "validate fails: open-pr runs"),
    (paint_decodes, "paint: runs ffmpeg beside a secret"),
])
def test_a_bad_workflow_is_caught(spoil: Callable[[Workflow], None], expected: str) -> None:
    wf = copy.deepcopy(workflow())
    spoil(wf)
    assert any(expected in problem for problem in problems(wf)), problems(wf)


@pytest.mark.parametrize(("text", "expected"), [
    (None, False), ("${{ !cancelled() }}", True), ("${{ needs.a.result == 'success' }}", False),
    ("${{ !cancelled() && needs.a.result == 'success' }}", True),
    ("${{ !cancelled() && needs.other.result == 'success' }}", False),
    ("always() && (inputs.on || needs.b.result == 'success')", True),
    ("${{ !cancelled() && !inputs.on }}", False), ("${{ !cancelled() && inputs.off != true }}", True),
    # A boolean input never equals the string 'true' on GitHub.
    ("${{ !cancelled() && inputs.on == 'true' }}", False),
])
def test_condition(text: str | None, expected: bool) -> None:
    states = {"a": "success", "b": "skipped"}
    assert rules.condition(text, states, {"on": True}, list(states.values())) is expected


@pytest.mark.parametrize("text", ["contains(needs.a.result, 'x')", "always() &&", "(always()", "github.ref"])
def test_condition_refuses_what_it_cannot_read(text: str) -> None:
    with pytest.raises(ValueError):
        rules.condition(text, {}, {}, [])

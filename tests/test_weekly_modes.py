"""Workflow A's modes and the jobs Phase 3h adds (tasks p3h-repaint and p3h-workflow-a; rulings in
.harness/handoffs/p3h-weekly-workflow-tests.md).

`problems` holds for the workflow before, between and after those two tasks. A new job is optional
until its task is built, but once it exists it obeys every rule here. The modes are checked by
working out which jobs run, because an `if:` with a status function such as `!cancelled()` switches
off the default "every needed job succeeded" gate, and a check for a substring cannot see that.
"""

import copy
import re
from collections.abc import Callable
from typing import Any

import pytest

from tests import workflow_rules as rules
from tests.test_weekly_hardening import DOWNLOADS, RUNNER_TEMP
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

STATUS_CALL = re.compile(r"\b(success|failure|cancelled|always)\s*\(", re.IGNORECASE)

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
        folders, names = [], set()
        for step in uses(wf, job_id, "actions/download-artifact"):
            given = step.get("with") or {}
            try:
                name = rules.downloaded(wf, job_id, step)[1]
            except ValueError as error:
                found.append(str(error))
                continue
            folder = RUNNER_TEMP.sub("RT", str(given.get("path", ""))).rstrip("/")
            folders.append(folder)
            names.add(name)
            if folder != DOWNLOADS.get(name):
                found.append(f"{job_id}: downloads {name} to {folder!r}")
            if name not in uploads:
                found.append(f"{job_id}: nothing uploads {name}")
        if len(folders) != len(set(folders)):
            found.append(f"{job_id}: two artifacts share a folder")
        compared = {"weekly-scripts", "weekly-final"} <= names
        if job_id == "open-pr" and "critic-final" in wf["jobs"] and not compared:
            found.append("open-pr: must compare what the critic passed (weekly-final) with weekly-scripts")
    return found


def binding_problems(wf: Workflow) -> list[str]:
    """Hostile code in a job that decodes images holds the runner's artifact token, so it can replace an
    artifact another job already made. A replaced artifact gets a new id and the old id is gone (README of
    the pinned upload-artifact), so every download names the id its producer put out, and then fails.
    From p3h-workflow-a on, and still after p3i-weekly-text removed the shot jobs. An empty id downloads
    every artifact of the run, and "1,2" two of them, into folders with the artifacts' names. So every
    upload fails when it finds nothing, and `mode_problems` checks that a download only runs after its
    producer succeeded. That is not enough: code in a job that decodes images can set the outputs of that
    job's later steps and still end green. So each job first checks every id it uses, in
    a run step (what it must refuse is in tests/test_weekly_text_only.py)."""
    found = []
    for job_id in wf["jobs"]:
        for step in rules.uploads(wf, job_id):
            if step["with"].get("if-no-files-found") != "error" or "overwrite" in step["with"]:
                found.append(f"{job_id}: {step['with']['name']} must fail when empty and never overwrite")
        steps = wf["jobs"][job_id].get("steps", [])
        downloads = uses(wf, job_id, "actions/download-artifact")
        first = steps.index(downloads[0]) if downloads else 0
        checked = "".join(str(s.get("env")) for s in steps[:first] if "run" in s and "if" not in s)
        for step in downloads:
            ref = rules.OUTPUT_REF.fullmatch(str((step.get("with") or {}).get("artifact-ids")))
            if ref and not re.search(rf"\bneeds\.{ref.group(2)}\.outputs\.{ref.group(3)}\b(?!-)", checked):
                found.append(f"{job_id}: no step before the first download checks {ref.group(0)}")
            if set(step.get("with") or {}) != {"artifact-ids", "path"}:
                found.append(f"{job_id}: downloads by something else than an artifact id: {step.get('with')}")
            if "continue-on-error" in step:
                found.append(f"{job_id}: continue-on-error hides a replaced artifact")
            if STATUS_CALL.search(str(step.get("if", ""))):
                found.append(f"{job_id}: a download runs after a failed id check")
    return found


def unready_downloads(wf: Workflow, inputs: dict[str, bool], results: dict[str, str],
                      output: str) -> list[str]:
    """Download steps that run although their producer did not succeed."""
    found = []
    for job_id, job in wf["jobs"].items():
        states = {name: results[name] for name in rules.needs_of(job)}
        for step in uses(wf, job_id, "actions/download-artifact") if job.get("steps") else []:
            try:
                maker, name = rules.downloaded(wf, job_id, step)
            except ValueError:
                continue  # artifact_problems reports it
            if results[job_id] != "skipped" and results.get(maker) != "success" and rules.condition(
                    step.get("if"), states, inputs, [], output):
                found.append(f"{job_id} downloads {name}, {maker} was {results.get(maker)}")
    return found


def tamper_problems(wf: Workflow, job_id: str) -> list[str]:
    """Ways for one step's data to change what a later step, or a later job, does or hides."""
    job = wf["jobs"][job_id]
    steps = job.get("steps", [])
    found = []
    for step in [job, *steps]:
        name = (step.get("with") or {}).get("name")
        optional = job_id == "open-pr" and step in uses(wf, job_id, "actions/download-artifact")
        if step.get("continue-on-error", False) is not False and not (
                optional and name in ("weekly-images", "weekly-keys")):
            found.append(f"{job_id}: continue-on-error hides a failure ({name or step.get('name')})")
    for step in steps:
        if "if" in step:
            try:
                rules.expression(step["if"])
            except ValueError as error:
                found.append(f"{job_id}: {error}")
        if job_id == "open-pr" and STATUS_CALL.search(str(step.get("if", ""))):
            found.append("open-pr: a step runs after a failed one")
    if job_id in SECRET_STEPS or (NAME, job_id) in rules.WRITE_JOBS:
        found += [f"{job_id}: uses {name}" for name in ("GITHUB_ENV", "GITHUB_PATH", "actions/cache")
                  if name in str(job)]
        cached = any("cache" in (s.get("with") or {}) for s in uses(wf, job_id, "actions/setup-python"))
        if cached:
            found.append(f"{job_id}: restores a pip cache")
    return found


def mode_problems(wf: Workflow) -> list[str]:
    """Which jobs run in each mode, and what a failure or a timeout stops. `repaint` wins over `shots`,
    which wins over `respec`."""
    jobs = set(wf["jobs"])
    given = set((wf["on"]["workflow_dispatch"] or {}).get("inputs") or {})
    found: list[str] = []

    def check(label: str, inputs: dict[str, bool], run: set[str], skip: set[str],
              forced: dict[str, str] | None = None, outputs: tuple[str, ...] = ("true", "")) -> None:
        for output in outputs:
            got = rules.job_results(wf, inputs, forced, output)
            where = f"{label} (outputs {output!r})"
            found.extend(f"{where}: {p}" for p in unready_downloads(wf, inputs, got, output))
            found.extend(f"{where}: {j} does not run" for j in sorted(run & jobs) if got[j] == "skipped")
            found.extend(f"{where}: {j} runs" for j in sorted(skip & jobs) if got[j] != "skipped")

    def check_bad(label: str, inputs: dict[str, bool], bad: str, run: set[str], skip: set[str]) -> None:
        for state in ("failure", "cancelled"):
            check(f"{label}, {bad} {state}", inputs, run, skip, {bad: state})

    # Without the shot jobs (p3i-weekly-text) a weekly run writes and checks scripts and paints nothing.
    painting = {"paint", "key-check"}
    chain, writing = set(SHOT_CHAIN), {"generate", "validate"} | (painting if "direct" in jobs else set())
    judged = {*chain, "frames-final", "open-pr"}
    modes: dict[str, dict[str, bool]] = {"schedule": {}, "dispatch": dict.fromkeys(given, False)}
    if "respec" in given:
        modes["respec"] = {**modes["dispatch"], "respec": True}
    for label, inputs in modes.items():
        check(label, inputs, writing | chain | {"open-pr"}, {"repaint-list"} | (painting - writing))
        for bad in ("generate", "validate"):
            check_bad(label, inputs, bad, set(), {"paint", "key-check", *judged})
        # Until the critic exists the PR opens without paintings or the key report; after that, unchecked
        # sprites reach neither the critic nor the PR.
        for bad in ("paint", "key-check"):
            if "critic" in jobs:
                check_bad(label, inputs, bad, set(), judged)
            else:
                check_bad(label, inputs, bad, {"open-pr"}, set())
    if "shots" in given:
        modes["shots"] = {**modes["dispatch"], "shots": True}
        for also in ({}, {"respec": True}):
            inputs = {**modes["shots"], **also}
            check(f"shots {also}", inputs, chain | {"open-pr"}, writing | {"repaint-list"})
        # Fails closed: a script nobody judged never reaches the PR.
        for label, inputs in modes.items():
            check(f"{label}, nothing to redo", inputs, {"critic-final", "open-pr"}, set(),
                  {"frames-final": "skipped"})
            for bad in ("direct", "frames", "critic", "critic-final"):
                check_bad(label, inputs, bad, set(), {"open-pr"})
            # Lost final frames cost the redone scripts, not the others.
            check_bad(label, inputs, "frames-final", {"critic-final", "open-pr"}, set())
    if "repaint" in given:
        repaint = {**modes["dispatch"], "repaint": True}
        off = {"generate", "validate", *chain, "frames-final"}
        for inputs in (repaint, dict.fromkeys(given, True)):
            # An empty list may stop the run early, so only a non-empty output must reach the PR.
            check(f"repaint {inputs}", inputs, {"repaint-list", "paint", "key-check", "open-pr"}, off,
                  outputs=("true",))
            check(f"repaint {inputs}", inputs, {"repaint-list"}, off)
        check_bad("repaint", repaint, "repaint-list", set(), {"paint", "key-check", "open-pr"})
        for bad in ("paint", "key-check"):  # for the downloads; what open-pr does is in the shell tests
            check_bad("repaint", repaint, bad, set(), off)
    return found


def problems(wf: Workflow) -> list[str]:
    jobs = wf["jobs"]
    found = rules.safety_problems(wf, NAME) + artifact_problems(wf) + mode_problems(wf) + binding_problems(wf)
    found += [f"unknown job {j}" for j in sorted(set(jobs) - BASE_JOBS - NEW_JOBS)]
    for job_id, job in jobs.items():
        found += secret_problems(job_id, job) + tamper_problems(wf, job_id)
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


def hidden_failure(wf: Workflow) -> None:
    wf["jobs"]["validate"]["steps"][-1]["continue-on-error"] = True


def path_file(wf: Workflow) -> None:
    wf["jobs"]["paint"]["steps"].append({"run": 'echo "$RUNNER_TEMP/bin" >> "$GITHUB_PATH"'})


def shared_cache(wf: Workflow) -> None:
    wf["jobs"]["open-pr"]["steps"].append({"uses": f"actions/cache/restore@{'0' * 40}"})


def step_after_a_failure(wf: Workflow) -> None:
    wf["jobs"]["open-pr"]["steps"].append({"run": "true", "if": "${{ !cancelled() }}"})


def newline_after_a_step_condition(wf: Workflow) -> None:
    wf["jobs"]["paint"]["steps"].append({"run": "true", "if": "${{ inputs.repaint }}\n"})


@pytest.mark.parametrize(("spoil", "expected"), [
    (hidden_failure, "validate: continue-on-error"),
    (path_file, "paint: uses GITHUB_PATH"),
    (shared_cache, "open-pr: uses actions/cache"),
    (step_after_a_failure, "open-pr: a step runs after a failed one"),
    (newline_after_a_step_condition, "paint: text around the condition"),
    (key_in_the_list_job, "repaint-list: holds a secret"),
    (write_in_the_list_job, "repaint-list: must state permissions"),
    (input_in_a_run_line, "expression inside run"),
    (unhashed_install, "repaint-list: unhashed install"),
    (list_over_the_checkout, "paint: downloads weekly-images to '.'"),
    (unknown_job, "unknown job extra"),
    (key_for_the_whole_job, "generate: secret outside a step"),
    (paint_ignores_validate, "validate failure (outputs 'true'): paint runs"),
    (open_pr_ignores_validate, "validate cancelled (outputs ''): open-pr runs"),
    (paint_decodes, "paint: runs ffmpeg beside a secret"),
])
def test_a_bad_workflow_is_caught(spoil: Callable[[Workflow], None], expected: str) -> None:
    wf = copy.deepcopy(workflow())
    spoil(wf)
    assert any(expected in problem for problem in problems(wf)), problems(wf)


def bound() -> Workflow:
    """One job uploads, the next downloads by id."""
    up = {"uses": f"actions/upload-artifact@{'0' * 40}", "id": "up",
          "with": {"name": "weekly-scripts", "path": "out/", "if-no-files-found": "error",
                   "retention-days": 3}}
    down = {"uses": f"actions/download-artifact@{'0' * 40}", "with": {
        "artifact-ids": "${{ needs.generate.outputs.scripts }}", "path": "${{ runner.temp }}/artifact"}}
    check = {"run": "true", "env": {"ID": "${{ needs.generate.outputs.scripts }}"}}
    return {"jobs": {
        "generate": {"outputs": {"scripts": "${{ steps.up.outputs.artifact-id }}"}, "steps": [up]},
        "validate": {"needs": "generate", "if": "${{ !cancelled() && needs.generate.result == 'success' }}",
                     "steps": [check, down]}}}


def bound_problems(wf: Workflow) -> list[str]:
    late = unready_downloads(wf, {}, rules.job_results(wf, {}, {"generate": "failure"}), "true")
    return binding_problems(wf) + artifact_problems({"jobs": {**wf["jobs"], "open-pr": {"steps": []}}}) + late


def test_a_bound_artifact_has_no_problem() -> None:
    assert bound_problems(bound()) == []


@pytest.mark.parametrize(("where", "value", "expected"), [
    (("generate", "steps", 0, "with", "if-no-files-found"), "warn", "must fail when empty"),
    (("generate", "steps", 0, "with", "overwrite"), True, "never overwrite"),
    (("generate", "outputs", "scripts"), "${{ steps.other.outputs.artifact-id }}", "is not the artifact-id"),
    (("generate", "outputs", "scripts"), "", "is not the artifact-id"),
    (("validate", "needs"), "other", "not an output of a needed job"),
    (("validate", "steps", 1, "continue-on-error"), True, "continue-on-error hides"),
    (("validate", "steps", 1, "with"), {"name": "weekly-scripts", "path": "x"}, "else than an artifact id"),
    (("validate", "steps", 1, "with", "name"), "weekly-scripts", "not both"),
    (("validate", "steps", 1, "with", "artifact-ids"), "", "not an output of a needed job"),
    (("validate", "steps", 1, "with", "artifact-ids"), "12", "not an output of a needed job"),
    (("validate", "steps", 0, "env"), {}, "no step before the first download checks"),
    (("validate", "steps", 0, "env", "ID"), "${{ needs.generate.outputs.scripts-2 }}", "no step before"),
    (("validate", "steps", 0, "if"), "${{ inputs.shots }}", "no step before the first download checks"),
    (("validate", "steps", 1, "if"), "${{ !cancelled() }}", "a download runs after a failed id check"),
    (("validate", "if"), "${{ !cancelled() }}", "validate downloads weekly-scripts, generate was failure"),
])
def test_a_loose_artifact_is_caught(where: tuple[Any, ...], value: object, expected: str) -> None:
    wf = bound()
    wf["jobs"]["other"] = {"steps": []}
    node: Any = wf["jobs"]
    for key in where[:-1]:
        node = node[key]
    node[where[-1]] = value
    found = bound_problems(wf)
    assert any(expected in problem for problem in found), found


def finished() -> Workflow:
    """The jobs' needs and conditions once both tasks are built, one correct way of many."""
    normal = "needs.generate.result == 'success' && needs.validate.result == 'success'"
    final = "needs.critic-final.result == 'success'"
    keyed = "needs.key-check.result == 'success'"
    return {"on": {"workflow_dispatch": {"inputs": {"respec": {}, "repaint": {}, "shots": {}}}}, "jobs": {
        "generate": {"if": "${{ !inputs.repaint && !inputs.shots }}"},
        "validate": {"needs": "generate"},
        "repaint-list": {"if": "${{ inputs.repaint }}"},
        "paint": {"needs": ["validate", "repaint-list"], "if": "${{ !cancelled() && "
                  "(needs.validate.result == 'success' || needs.repaint-list.result == 'success') }}"},
        "key-check": {"needs": "paint", "if": "${{ !cancelled() && needs.paint.result == 'success' }}"},
        "direct": {"needs": ["validate", "key-check"],
                   "if": f"${{{{ !cancelled() && !inputs.repaint && (inputs.shots || {keyed}) }}}}"},
        "frames": {"needs": "direct", "if": "${{ !cancelled() && needs.direct.result == 'success' }}"},
        "critic": {"needs": "frames", "if": "${{ !cancelled() && needs.frames.result == 'success' }}"},
        "frames-final": {"needs": "critic", "if": "${{ !cancelled() && needs.critic.result == 'success' "
                         "&& needs.critic.outputs.redo == 'true' }}"},
        "critic-final": {"needs": ["critic", "frames-final"],
                         "if": "${{ !cancelled() && needs.critic.result == 'success' }}"},
        "open-pr": {"needs": ["generate", "validate", "repaint-list", "paint", "key-check", "critic",
                              "critic-final"],
                    "if": f"${{{{ !cancelled() && (({normal} && {final}) || (inputs.shots && {final}) || "
                          "(needs.repaint-list.result == 'success' && needs.paint.result == 'success')) }}"},
    }}


def test_the_finished_workflow_has_no_mode_problem() -> None:
    assert mode_problems(finished()) == []


@pytest.mark.parametrize(("job_id", "text", "expected"), [
    # Paint or the key check failed, yet the director runs on unchecked sprites.
    ("direct", "!cancelled() && !inputs.repaint && (inputs.shots || needs.validate.result == 'success')",
     ("schedule, paint failure (outputs 'true'): direct runs",
      "respec, key-check cancelled (outputs ''): open-pr runs")),
    # A timeout is "cancelled", not "failure".
    ("open-pr", "!cancelled() && needs.critic-final.result != 'failure'",
     ("shots, critic-final cancelled (outputs 'true'): open-pr runs",)),
    # An empty output is not proof that nothing was redone.
    ("open-pr",
     "!cancelled() && (needs.critic-final.result == 'success' || needs.critic.outputs.redo != 'true')",
     ("schedule, critic-final failure (outputs ''): open-pr runs",)),
    ("critic-final", None, ("schedule, nothing to redo (outputs 'true'): critic-final does not run",)),
    ("critic-final", "!cancelled() && needs.frames-final.result == 'success'",
     ("shots, nothing to redo (outputs 'true'): open-pr does not run",)),
])
def test_a_bad_condition_in_the_finished_workflow_is_caught(job_id: str, text: str | None,
                                                            expected: tuple[str, ...]) -> None:
    wf = finished()
    wf["jobs"][job_id]["if"] = text
    found = mode_problems(wf)
    assert set(expected) <= set(found), found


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


def test_outputs_in_a_condition() -> None:
    text = "always() && needs.a.outputs.x == 'true'"
    assert rules.condition(text, {"a": "success"}, {}, [])
    assert not rules.condition(text, {"a": "success"}, {}, [], output="")
    assert not rules.condition(text, {"a": "skipped"}, {}, []), "a skipped job has no outputs"


@pytest.mark.parametrize("text", ["contains(needs.a.result, 'x')", "always() &&", "(always()", "github.ref",
                                  "${{ always() }}\n", "always()\n", "x ${{ always() }}",
                                  "${{ inputs.a }} && ${{ inputs.b }}",
                                  "always() && needs.a.outputs.n == '0'"])
def test_condition_refuses_what_it_cannot_read(text: str) -> None:
    with pytest.raises(ValueError):
        rules.condition(text, {}, {}, [])

"""Workflow A without the old look (task p3i-weekly-text; owner, 2026-12-26: the weekly run stays on, writes
and fact-checks scripts, plans no old-look shots and paints nothing for the old look).

Contract:
- A scheduled run, and a dispatch with nothing ticked, runs generate, validate and open-pr, no other job.
  open-pr commits the new scripts and opens the PR with the batch's body.
- The jobs direct, frames, critic, frames-final and critic-final are gone, and so are the `shots` and
  `respec` inputs: both gave approved scripts a plan for the old look. No approved script may change.
- `repaint` stays as it is: dispatched by hand, it paints the sprites main lacks. paint and key-check run
  in that mode only and keep their steps, which p3i-workflow uses again.
- A cast in a new script stays. It names objects the whiteboard may need, painted once a plan asks for them.
Shell tests need bash, git and jq (Linux CI). tests/weekly_chain.py runs open-pr, the only job it runs here.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from tests import workflow_rules as rules
from tests.test_weekly_hardening import bash_and_git, pushed, run_job
from tests.test_weekly_modes import binding_problems, unready_downloads
from tests.test_weekly_respec import PAINTED, SAMPLE, TOON, approved, checkout, needs_jq, text
from tests.test_weekly_shots import (
    HOSTILE_IDS,
    KEPT,
    REDONE,
    a_chain,
    a_script,
    commands,
    committed,
    ids_pass,
    no_pr,
    sprites,
    swap_images,
)
from tests.test_weekly_workflow import TASK_JOBS, job_run, workflow
from tests.weekly_chain import Chain

WRITING = {"generate", "validate", "open-pr"}
REPAINTING = {"repaint-list", "paint", "key-check", "open-pr"}
REPAINT = {"repaint": True}


def running(inputs: dict[str, bool], forced: dict[str, str] | None = None, output: str = "true") -> set[str]:
    results = rules.job_results(workflow(), inputs, forced, output)
    return {job for job, state in results.items() if state != "skipped"}


@pytest.mark.parametrize("inputs", [{}, {"repaint": False}], ids=["schedule", "dispatch"])
@pytest.mark.parametrize("output", ["true", ""])
def test_a_weekly_run_only_writes_checks_and_opens_the_pr(inputs: dict[str, bool], output: str) -> None:
    assert running(inputs, output=output) == WRITING


@pytest.mark.parametrize("state", ["failure", "cancelled"])
@pytest.mark.parametrize("job", ["generate", "validate"])
def test_an_unchecked_script_opens_no_pr(job: str, state: str) -> None:
    assert "open-pr" not in running({}, {job: state})


@pytest.mark.parametrize("inputs", [{}, REPAINT], ids=["schedule", "repaint"])
def test_every_download_is_bound_to_a_job_that_succeeded(inputs: dict[str, bool]) -> None:
    """The rules for downloads by artifact id outlive the shot jobs they were written for."""
    wf = workflow()
    assert binding_problems(wf) == []
    for output in ("true", ""):
        for forced in ({}, *({job: state} for job in wf["jobs"] for state in ("failure", "cancelled"))):
            results = rules.job_results(wf, inputs, forced, output)
            assert unready_downloads(wf, inputs, results, output) == [], forced


def test_repaint_still_runs_its_jobs() -> None:
    assert running(REPAINT) == REPAINTING


def test_nothing_of_the_old_look_is_left() -> None:
    wf = workflow()
    assert set(wf["on"]["workflow_dispatch"]["inputs"]) == {"repaint"}
    assert not set(wf["jobs"]) & TASK_JOBS["p3h-workflow-a"]
    for job in wf["jobs"]:
        for command in ("shots_job", "pipeline.visuals.shots", "script.respec"):
            assert command not in job_run(wf, job), f"{job} runs {command}"
    read = {ref for ref in ("inputs.shots", "inputs.respec", "SHOTS", "RESPEC") if ref in str(wf)}
    assert read == set(), "a mode that is gone is still read"


@bash_and_git
@needs_jq
def test_acceptance(tmp_path: Path) -> None:
    """Two new scripts with a cast and no plan reach the PR as they were checked, without an image, with the
    batch's body and no section for steps that did not run."""
    chain = a_chain(tmp_path)
    del chain.given["weekly-images"], chain.given["weekly-keys"]
    chain.run()
    assert {job for job, state in chain.results.items() if state == "success"} == WRITING
    assert committed(chain) == {approved(name): a_script(name).encode() for name in (KEPT, REDONE)}
    body = chain.body()
    assert "batch body" in body
    assert not [head for head in ("## Shots", "## Paintings", "## Sprite keys") if head in body]


@bash_and_git
@needs_jq
@pytest.mark.parametrize("inputs", [None, {"respec": "true"}, {"shots": "true"}], ids=str)
@pytest.mark.parametrize("change", ["cast", "shots", "title"])
def test_no_mode_changes_an_approved_script(tmp_path: Path, change: str,
                                            inputs: dict[str, str] | None) -> None:
    demo = approved("paint-demo")
    old: dict[str, Any] = json.loads(text(PAINTED if change == "cast" else TOON))
    new = {"cast": text(TOON), "shots": json.dumps({**old, "shots": {"version": 1}}),
           "title": json.dumps({**old, "title": "Another title"})}[change]
    main = {approved("sample-65s"): text(SAMPLE), demo: json.dumps(old)}
    repo, remote, base = checkout(tmp_path, main, {**main, demo: new, approved("new-case"): text(TOON)})
    assert run_job(tmp_path, repo, inputs=inputs) != 0
    assert pushed(remote, base) == {}


def a_repaint(tmp_path: Path) -> Chain:
    chain = a_chain(tmp_path, "shots", [KEPT])
    chain.inputs = REPAINT
    first = sprites([KEPT])[0]
    chain.given = {"repaint-list": {"targets.txt": f"{KEPT}/{Path(first).stem}\n".encode()},
                   "weekly-images": {first: b"\xff\xd8\xff new", "out/paint/report.md": b"- ok\n"},
                   "weekly-keys": {"report.md": b""}}
    return chain


@bash_and_git
@needs_jq
@pytest.mark.parametrize("replaced", [False, True])
def test_replaced_images_stop_a_repaint(tmp_path: Path, replaced: bool) -> None:
    chain = a_repaint(tmp_path)
    chain.after = {"key-check": swap_images} if replaced else {}
    chain.run()
    assert no_pr(chain) if replaced else set(committed(chain)) == {sprites([KEPT])[0]}


@bash_and_git
@pytest.mark.parametrize(("inputs", "forced"), [({}, {}), (REPAINT, {}), (REPAINT, {"key-check": "failure"})],
                         ids=str)
def test_every_job_checks_its_ids_before_the_first_download(tmp_path: Path, inputs: dict[str, bool],
                                                            forced: dict[str, str]) -> None:
    """An id whose producer did not succeed is empty, is not used and does not stop the job."""
    wf = workflow()
    results = rules.job_results(wf, inputs, forced)
    checked = set()
    for job_id, job in wf["jobs"].items():
        states = {n: results[n] for n in rules.needs_of(job)}
        refs = [rules.OUTPUT_REF.fullmatch(s["with"]["artifact-ids"]) for s in job["steps"]
                if "download-artifact@" in str(s.get("uses"))]
        ids = {(r.group(2), r.group(3)): "11" if states[r.group(2)] == "success" else "" for r in refs if r}
        if results[job_id] == "skipped" or not ids:
            continue
        checked.add(job_id)
        assert ids_pass(tmp_path, job_id, inputs, results, ids), f"{job_id} refuses good ids"
        for used in [key for key, value in ids.items() if value and not forced]:
            for value in HOSTILE_IDS:
                bad = {**ids, used: value}
                assert not ids_pass(tmp_path, job_id, inputs, results, bad), f"{job_id}: {used} {value!r}"
    assert checked == (REPAINTING if inputs else WRITING) - {"generate", "repaint-list"}


@bash_and_git
@needs_jq
@pytest.mark.parametrize("name", ["a\n::add-mask::1", "##[add-mask]1", "a\r::error::b",
                                  "a\n##[add-mask]1", "\x01##[add-mask]1"])
@pytest.mark.parametrize("place", ["scripts", "images"])
def test_a_file_name_in_the_log_is_no_command(tmp_path: Path, place: str, name: str) -> None:
    chain = a_chain(tmp_path) if place == "scripts" else a_repaint(tmp_path)
    if place == "scripts":
        chain.given["weekly-scripts"][f"queue/approved/{name}.json"] = b"{}"
    else:
        chain.given["weekly-images"][f"queue/images/{KEPT}/{name}.jpg"] = b"x"
    assert no_pr(chain.run())
    assert commands("".join(chain.logs.values())) == []

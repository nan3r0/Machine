"""Workflow A keys the batch's sprites in a job with no secret and reports failures in the scripts PR
(task p3g-key-check; owner T2: a failed key check rejects its script, flagged in the PR; threat model
4.12: keying stays out of secret-holding jobs).

Layout the tests pin:
- `key-check` needs paint, is read-only with no secret and no token, has a timeout, checks out without
  credentials, installs only hashed packages (requirements-generate.txt) and FFmpeg with apt, downloads
  `weekly-scripts` to `${{ runner.temp }}/artifact` and `weekly-images` to `${{ runner.temp }}/images`,
  brings the scripts in with the shared filtered copy step, runs
  `python -m pipeline.visuals.toon.preflight <dir with only this batch's new scripts> <images dir>
  out/keys/report.md` (one line in the workflow)
  and uploads `out/keys/report.md` as the artifact `weekly-keys`.
- `open-pr` also needs key-check and still runs when it failed. It downloads `weekly-keys` to
  `${{ runner.temp }}/keys` (so the report is `keys/report.md`) without failing when it is missing,
  and appends a non-empty regular-file report under "## Sprite keys" after the paintings;
  it never runs pipeline code.

The shell tests run open-pr's `run:` steps under bash in a scratch git repo (helpers in
tests/test_weekly_hardening.py), so they need bash and git (Linux CI).
"""

import os
import re
from pathlib import Path

import pytest

from tests import workflow_rules as rules
from tests.test_weekly_hardening import (
    RUNNER_TEMP,
    bash_and_git,
    checkout_with_artifact,
    needs,
    run_job,
    run_steps,
    write,
)
from tests.test_weekly_images import pr_body, with_images
from tests.test_weekly_workflow import job_steps, uses, workflow

PREFLIGHT = re.compile(r"python -m pipeline\.visuals\.toon\.preflight (\S+) (\S+) out/keys/report\.md")
DOWNLOADS = {"weekly-scripts": "RT/artifact", "weekly-images": "RT/images"}
# Only a repaint run has it (tests/test_weekly_repaint.py).
OPTIONAL = {"repaint-list": "RT/repaint"}


def keys_of(tmp_path: Path) -> Path:
    """The downloaded report: an artifact of one file keeps no folders, so it lands at keys/report.md."""
    return tmp_path / "runner" / "keys" / "report.md"


def plain(expression: object) -> str:
    return re.sub(r"\s+", "", str(expression)).replace('"', "'")


def test_key_check_job_holds_no_secret() -> None:
    wf = workflow()
    job = wf["jobs"]["key-check"]
    assert "paint" in needs(job), "sprites are keyed after paint"
    assert job.get("permissions") == rules.READ_ONLY
    assert job.get("timeout-minutes"), "a hung decode cannot hold the runner for hours"
    text = str(job)
    assert not rules.SECRET_REF.search(text) and not rules.TOKEN_REF.search(text)
    assert "GH_TOKEN" not in text
    for checkout in uses(wf, "key-check", "actions/checkout"):
        assert checkout["with"]["persist-credentials"] is False
    for step in uses(wf, "key-check", "actions/setup-python"):
        assert "cache" not in (step.get("with") or {})
    lines = [line for run in run_steps("key-check") for line in run.splitlines()]
    pips = [line for line in lines if "pip install" in line]
    assert pips
    assert all("--require-hashes" in line and "-r requirements-generate.txt" in line for line in pips)
    assert any("apt-get install" in line and "ffmpeg" in line for line in lines), "decode needs FFmpeg"
    rules.assert_safe(wf, "weekly_scripts.yml")


def test_key_check_runs_the_preflight_on_the_new_scripts_and_paintings() -> None:
    runs = [run for run in run_steps("key-check") if PREFLIGHT.search(run)]
    assert len(runs) == 1, "one preflight step"
    match = PREFLIGHT.search(runs[0])
    assert match
    scripts_dir, images_dir = match.groups()
    assert "new-scripts" in scripts_dir, "only this batch's new scripts are keyed"
    assert "images" in images_dir and "queue/images" in images_dir
    downloads = uses(workflow(), "key-check", "actions/download-artifact")
    for step in downloads:
        given = step.get("with") or {}
        path = RUNNER_TEMP.sub("RT", str(given.get("path", ""))).rstrip("/")
        name = rules.downloaded(workflow(), "key-check", step)[1]
        assert path == {**DOWNLOADS, **OPTIONAL}.get(name), given
    names = {rules.downloaded(workflow(), "key-check", s)[1] for s in downloads}
    assert names - set(OPTIONAL) == set(DOWNLOADS)


def test_key_check_copies_the_scripts_with_the_open_pr_step() -> None:
    open_pr = run_steps("open-pr")
    assert any(run in open_pr for run in run_steps("key-check")), "the shared filtered copy step"


def test_key_check_uploads_its_report() -> None:
    [upload] = uses(workflow(), "key-check", "actions/upload-artifact")
    given = upload["with"]
    assert given["name"] == "weekly-keys"
    assert str(given["path"]).strip() == "out/keys/report.md"
    assert int(given["retention-days"]) <= 3
    assert upload.get("if") is not None and "cancelled()" in plain(upload["if"])


def test_open_pr_runs_when_the_key_check_fails() -> None:
    job = workflow()["jobs"]["open-pr"]
    assert "key-check" in needs(job)
    condition = plain(job.get("if", ""))
    got = rules.job_results(workflow(), {}, {"key-check": "failure"})
    assert got["open-pr"] == "success" or "critic" in got, "p3h-workflow-a stops a run with unkeyed sprites"
    for need in ("generate", "validate"):
        assert f"needs.{need}.result=='success'" in condition
    downloads = [s for s in uses(workflow(), "open-pr", "actions/download-artifact")
                 if rules.downloaded(workflow(), "open-pr", s)[1] == "weekly-keys"]
    assert len(downloads) == 1
    given = downloads[0]["with"]
    assert RUNNER_TEMP.sub("RT", str(given.get("path", ""))).rstrip("/") == "RT/keys"
    tolerant = downloads[0].get("continue-on-error") is True or "needs.key-check.result" in plain(
        downloads[0].get("if", ""))
    assert tolerant, "a missing keys artifact does not fail open-pr"
    assert not any("pipeline." in step.get("run", "") for step in job_steps(workflow(), "open-pr"))


@bash_and_git
def test_acceptance(tmp_path: Path) -> None:
    """A key flag lands in the PR body under its own heading, after the paintings."""
    repo, _, _ = checkout_with_artifact(tmp_path)
    with_images(tmp_path)
    write(keys_of(tmp_path), "- new-case: rejected, sprite ship: key check failed (border)\n")
    assert run_job(tmp_path, repo) == 0
    body = pr_body(tmp_path)
    assert "## Sprite keys\n\n- new-case: rejected, sprite ship: key check failed (border)\n" in body
    assert body.index("## Paintings") < body.index("## Sprite keys")


@bash_and_git
@pytest.mark.parametrize("case", ["missing", "empty"])
def test_no_key_section_without_flags(tmp_path: Path, case: str) -> None:
    repo, _, _ = checkout_with_artifact(tmp_path)
    if case == "empty":
        write(keys_of(tmp_path), "")
    assert run_job(tmp_path, repo) == 0
    assert "Sprite keys" not in pr_body(tmp_path)


@bash_and_git
def test_a_linked_key_report_is_not_read(tmp_path: Path) -> None:
    repo, _, _ = checkout_with_artifact(tmp_path)
    secret = tmp_path / "elsewhere.md"
    secret.write_text("- not from the artifact\n", encoding="utf-8")
    keys_of(tmp_path).parent.mkdir(parents=True)
    os.symlink(secret, keys_of(tmp_path))
    assert run_job(tmp_path, repo) == 0
    assert "not from the artifact" not in pr_body(tmp_path)

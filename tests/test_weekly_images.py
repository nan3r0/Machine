"""R20.6: Workflow A paints the batch in its own job and commits the paintings to the scripts PR
(task p3c-weekly-images, owner gate G4 option (a), .harness/handoffs/p3c-plan.md "Paintings").

Layout the tests pin:
- `paint` needs validate, is read-only, holds CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID in the
  env of its one paint step and nothing else, downloads `weekly-scripts` to `${{ runner.temp }}/artifact`,
  brings the scripts in with the shared filtered copy step, runs
  `python -m pipeline.visuals.paint <dir with only this batch's new scripts> queue/images out/paint/report.md`
  and uploads `queue/images/` and `out/paint/report.md` as the artifact `weekly-images`.
- `open-pr` also runs when paint failed, never when generate or validate did not succeed. It downloads
  `weekly-images` to `${{ runner.temp }}/images` without failing when it is missing, adds
  queue/images/<id>/<n>.jpg only for a script this PR adds, and appends the paint report to the PR
  body. Anything else under queue/images in that artifact (a bad name, an id with no new script, a
  link or other non-regular file) fails the job before any commit; other files in it are ignored.

The shell tests run the jobs' `run:` steps under bash in a scratch git repo (helpers in
tests/test_weekly_hardening.py), so they need bash and git (Linux CI).
"""

import os
import re
from pathlib import Path

import pytest

from pipeline.constants import IMAGES_DIR
from tests import workflow_rules as rules
from tests.test_weekly_hardening import (
    NEW,
    OLD,
    bash_and_git,
    checkout_with_artifact,
    needs,
    pushed,
    run_job,
    run_steps,
    write,
)
from tests.test_weekly_workflow import job_steps, uses, workflow

SECRETS = {"CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID"}
NEW_ID = Path(NEW).stem
PAINT_STEP = re.compile(r"python -m pipeline\.visuals\.paint (\S+) queue/images out/paint/report\.md")


def images_of(tmp_path: Path) -> Path:
    return tmp_path / "runner" / "images"


def plain(expression: object) -> str:
    return re.sub(r"\s+", "", str(expression)).replace('"', "'")


def test_paint_job_holds_only_the_cloudflare_secrets() -> None:
    wf = workflow()
    job = wf["jobs"]["paint"]
    assert "validate" in needs(job), "only validated scripts are painted"
    assert job.get("permissions", rules.READ_ONLY) == rules.READ_ONLY
    assert job.get("timeout-minutes"), "a hung Flux call cannot hold the runner for hours"
    keyed = [s for s in job_steps(wf, "paint") if set(s.get("env") or {}) & SECRETS]
    assert len(keyed) == 1 and set(keyed[0]["env"]) >= SECRETS, "both secrets in one step's env"
    assert PAINT_STEP.search(str(keyed[0].get("run", ""))), keyed[0].get("run")
    assert not set(job.get("env") or {}) & SECRETS
    text = str(job)
    assert "GEMINI" not in text and "GH_TOKEN" not in text and not rules.TOKEN_REF.search(text)
    for checkout in uses(wf, "paint", "actions/checkout"):
        assert checkout["with"]["persist-credentials"] is False
    installs = [line for run in run_steps("paint") for line in run.splitlines() if "pip install" in line]
    assert installs and all("--require-hashes" in line and "-r requirements-generate.txt" in line
                            for line in installs)
    for step in uses(wf, "paint", "actions/setup-python"):
        assert "cache" not in (step.get("with") or {}), "the job with a secret restores no cache"
    rules.assert_safe(wf, "weekly_scripts.yml")


def test_paint_job_uploads_the_paintings_and_the_report() -> None:
    [upload] = uses(workflow(), "paint", "actions/upload-artifact")
    given = upload["with"]
    assert given["name"] == "weekly-images"
    assert IMAGES_DIR in str(given["path"]) and "out/paint/report.md" in str(given["path"])
    assert int(given["retention-days"]) <= 3


def test_open_pr_runs_when_paint_fails_and_only_after_validation() -> None:
    job = workflow()["jobs"]["open-pr"]
    condition = plain(job.get("if", ""))
    assert "always()" in condition or "!cancelled()" in condition, "paint failing must not skip the PR"
    for need in ("generate", "validate"):
        assert f"needs.{need}.result=='success'" in condition, f"no PR unless {need} succeeded"
    # A repaint run may need paint: it holds nothing but sprites. After p3h-workflow-a a failed paint stops
    # every run (tests/test_weekly_modes.py).
    got = rules.job_results(workflow(), {}, {"paint": "failure"})
    assert got["open-pr"] == "success" or "critic" in got
    downloads = [s for s in uses(workflow(), "open-pr", "actions/download-artifact")
                 if rules.downloaded(workflow(), "open-pr", s)[1] == "weekly-images"]
    assert len(downloads) == 1
    tolerant = downloads[0].get("continue-on-error") is True or "needs.paint.result" in plain(
        downloads[0].get("if", ""))
    assert tolerant, "a missing images artifact (paint failed) does not fail open-pr"


def with_images(tmp_path: Path, *names: str, report: str | None = "- paint flag marker\n") -> None:
    for name in names:
        write(images_of(tmp_path) / IMAGES_DIR / name, "jpeg")
    if report is not None:
        write(images_of(tmp_path) / "out" / "paint" / "report.md", report)


def pr_body(tmp_path: Path) -> str:
    [create] = [line for line in (tmp_path / "gh.log").read_text(encoding="utf-8").splitlines()
                if "pr create" in line]
    return Path(create.split("--body-file ", 1)[1].split()[0]).read_text(encoding="utf-8")


@bash_and_git
def test_paint_job_paints_only_the_new_scripts(tmp_path: Path) -> None:
    repo, _, _ = checkout_with_artifact(tmp_path)
    assert run_job(tmp_path, repo, "paint") == 0
    log = (tmp_path / "python.log").read_text(encoding="utf-8")
    assert "-m pipeline.visuals.paint" in log, "the paint step ran"
    listed = (tmp_path / "paint.list").read_text(encoding="utf-8").split()
    assert listed == [Path(NEW).name], "old approved scripts are never repainted"


@bash_and_git
def test_open_pr_commits_the_new_paintings_and_the_report(tmp_path: Path) -> None:
    repo, remote, base = checkout_with_artifact(tmp_path)
    with_images(tmp_path, f"{NEW_ID}/1.jpg", f"{NEW_ID}/7.jpg")
    assert run_job(tmp_path, repo) == 0
    [files] = pushed(remote, base).values()
    assert files == {NEW, f"{IMAGES_DIR}/{NEW_ID}/1.jpg", f"{IMAGES_DIR}/{NEW_ID}/7.jpg"}
    body = pr_body(tmp_path)
    assert "body" in body and "paint flag marker" in body, "the PR body carries the paint flags"


@bash_and_git
@pytest.mark.parametrize("report", [None, "- paint flag marker\n"], ids=["no artifact", "report only"])
def test_open_pr_without_paintings_still_opens_the_pr(tmp_path: Path, report: str | None) -> None:
    repo, remote, base = checkout_with_artifact(tmp_path)
    if report is not None:
        with_images(tmp_path, report=report)
    assert run_job(tmp_path, repo) == 0
    assert list(pushed(remote, base).values()) == [{NEW}]
    assert "body" in pr_body(tmp_path)


@bash_and_git
@pytest.mark.parametrize("name", [f"{NEW_ID}/0.jpg", f"{NEW_ID}/01.jpg", f"{NEW_ID}/1.png", f"{NEW_ID}/1.JPG",
                                  f"{NEW_ID}/1.jpg.sh", f"{NEW_ID}/a_b.jpg", f"{NEW_ID}/.1.jpg",
                                  f"{NEW_ID}/sub/1.jpg", "Bad_Case/1.jpg", "1.jpg",
                                  f"{Path(OLD).stem}/1.jpg", "other-case/1.jpg"])
def test_open_pr_refuses_an_unexpected_painting(tmp_path: Path, name: str) -> None:
    repo, remote, base = checkout_with_artifact(tmp_path)
    with_images(tmp_path, f"{NEW_ID}/1.jpg", name)
    assert run_job(tmp_path, repo) != 0
    assert pushed(remote, base) == {}


@bash_and_git
@pytest.mark.parametrize("kind", ["symlink", "directory", "fifo"])
def test_open_pr_refuses_a_non_regular_painting(tmp_path: Path, kind: str) -> None:
    repo, remote, base = checkout_with_artifact(tmp_path)
    with_images(tmp_path, f"{NEW_ID}/1.jpg")
    odd = images_of(tmp_path) / IMAGES_DIR / NEW_ID / "2.jpg"
    if kind == "symlink":
        odd.symlink_to(repo / ".git" / "config")
    elif kind == "directory":
        write(odd / "inner.jpg")
    else:
        os.mkfifo(odd)
    assert run_job(tmp_path, repo) != 0
    assert pushed(remote, base) == {}


@bash_and_git
def test_open_pr_ignores_other_files_in_the_images_artifact(tmp_path: Path) -> None:
    repo, remote, base = checkout_with_artifact(tmp_path)
    with_images(tmp_path, f"{NEW_ID}/1.jpg")
    planted = [".git/hooks/pre-commit", "conftest.py", "queue/approved/evil-case.json", "pipeline/x.py"]
    for name in planted:
        write(images_of(tmp_path) / name)
    assert run_job(tmp_path, repo) == 0
    for name in planted:
        assert not (repo / name).exists(), f"{name} reached the checkout"
    assert list(pushed(remote, base).values()) == [{NEW, f"{IMAGES_DIR}/{NEW_ID}/1.jpg"}]


def test_acceptance() -> None:
    """A read-only paint job after validate holds only the Cloudflare secrets, installs hashed
    packages, copies scripts in with the shared filtered step and uploads the paintings; open-pr runs
    when paint fails but never after a failed validation. The shell tests above must pass in CI."""
    test_paint_job_holds_only_the_cloudflare_secrets()
    test_paint_job_uploads_the_paintings_and_the_report()
    test_open_pr_runs_when_paint_fails_and_only_after_validation()

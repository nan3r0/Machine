"""R13.2, R13.3: Workflow A, weekly_scripts.yml (task p2-weekly-workflow, CSO P1-1 and P1-6; the
paint job of p3c-weekly-images, R20.6).

The safety rules come from tests/workflow_rules.py with the file name, so the per-job allowlists
for this file apply and nothing wider (p2-entry-ci).
"""

from typing import Any

from pipeline.constants import IMAGES_DIR
from tests import workflow_rules as rules

NAME = "weekly_scripts.yml"
# Dispatch switches: respec (p3g-respec), repaint (p3h-repaint) and shots (p3h-workflow-a).
MODES = {"respec", "repaint", "shots"}
BASE_JOBS = {"generate", "validate", "paint", "key-check", "open-pr"}
# Jobs that arrive with a Phase 3h task, all of a task's or none. tests/test_weekly_modes.py holds the
# rules for each one that exists.
TASK_JOBS = {
    "p3h-repaint": {"repaint-list"},
    "p3h-workflow-a": {"direct", "frames", "critic", "frames-final", "critic-final"},
}


def workflow() -> dict[str, Any]:
    return rules.load(NAME)


def job_steps(wf: dict[str, Any], job: str) -> list[dict[str, Any]]:
    steps: list[dict[str, Any]] = wf["jobs"][job]["steps"]
    return steps


def job_run(wf: dict[str, Any], job: str) -> str:
    return "\n".join(str(step.get("run", "")) for step in job_steps(wf, job))


def uses(wf: dict[str, Any], job: str, action: str) -> list[dict[str, Any]]:
    return [s for s in job_steps(wf, job) if str(s.get("uses", "")).split("@")[0] == action]


def assert_known_jobs(wf: dict[str, Any]) -> None:
    jobs = set(wf["jobs"])
    assert jobs >= BASE_JOBS, BASE_JOBS - jobs
    assert jobs <= BASE_JOBS.union(*TASK_JOBS.values()), "a job nobody planned"
    for task, added in TASK_JOBS.items():
        assert not jobs & added or added <= jobs, f"{task}: missing {added - jobs}"


def test_triggers() -> None:
    on = workflow()["on"]
    # Owner decision 2026-12-04: two runs of SCRIPTS_PER_BATCH a week, Wednesday and Saturday 06:00
    # UTC, so one run stays under the writer's free daily limit and they never share a UTC day.
    assert on["schedule"] == [{"cron": "0 6 * * 3"}, {"cron": "0 6 * * 6"}]
    assert "workflow_dispatch" in on
    # Vacation-mode counts are deferred (D8). The only inputs are the mode switches, each off by default.
    inputs = (on["workflow_dispatch"] or {}).get("inputs") or {}
    assert set(inputs) <= MODES
    for name, given in inputs.items():
        assert given["type"] == "boolean" and given.get("default") is False, name
    jobs = workflow()["jobs"]
    assert ("repaint" in inputs) == ("repaint-list" in jobs) and ("shots" in inputs) == ("direct" in jobs)
    assert set(on) == {"schedule", "workflow_dispatch"}


def test_safe_with_this_files_allowlist() -> None:
    rules.assert_safe(workflow(), NAME)
    assert rules.directory_problems() == []


def test_jobs_split_secrets_from_write() -> None:
    wf = workflow()
    assert_known_jobs(wf)
    assert wf["permissions"] == {"contents": "read"}
    for job in set(wf["jobs"]) - {"open-pr"}:
        assert wf["jobs"][job].get("permissions", rules.READ_ONLY) == rules.READ_ONLY, job
    assert wf["jobs"]["open-pr"]["permissions"] == {"contents": "write", "pull-requests": "write"}
    needs = wf["jobs"]["open-pr"]["needs"]
    needs = [needs] if isinstance(needs, str) else needs
    assert BASE_JOBS - {"open-pr"} <= set(needs)


def test_generate_job() -> None:
    wf = workflow()
    keyed = [s for s in job_steps(wf, "generate") if "GEMINI_API_KEY" in (s.get("env") or {})]
    assert len(keyed) == 1, "the key is in exactly one step's env"
    assert "python -m pipeline.script.batch sources queue" in str(keyed[0].get("run", ""))
    assert "GEMINI_API_KEY" not in (wf["jobs"]["generate"].get("env") or {})
    for checkout in uses(wf, "generate", "actions/checkout"):
        assert checkout["with"]["persist-credentials"] is False
    run = job_run(wf, "generate")
    assert "requirements-heavy" not in run and "torch" not in run
    [upload] = uses(wf, "generate", "actions/upload-artifact")
    assert int(upload["with"]["retention-days"]) <= 3
    assert "queue/approved" in str(upload["with"]["path"]) and "pr_body.md" in str(upload["with"]["path"])


def test_open_pr_job() -> None:
    wf = workflow()
    job = wf["jobs"]["open-pr"]
    assert "secrets" not in str(job).lower()
    assert uses(wf, "open-pr", "actions/download-artifact")
    run = job_run(wf, "open-pr")
    assert "scripts/" in run
    assert "git push" in run
    assert "gh pr create" in run and "--body-file" in run
    assert "queue/approved" in run and IMAGES_DIR in run, "the PR carries the scripts and their paintings"
    assert "-m pipeline" not in run, "model output never runs where the write token is"
    for name in ("GH_TOKEN", "GITHUB_TOKEN", "github.token"):
        assert name not in run, f"{name} in a run line"


def test_acceptance() -> None:
    """Wednesday and Saturday 06:00 UTC and by hand; the key only in the read-only generate job, the
    Cloudflare secrets only in the read-only paint job; only open-pr writes, with no secret; the file passes
    the p2-entry-ci rules with its own allowlist."""
    test_triggers()
    test_safe_with_this_files_allowlist()
    test_jobs_split_secrets_from_write()
    test_generate_job()
    test_open_pr_job()

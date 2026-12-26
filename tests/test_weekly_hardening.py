"""CSO P2-1, P2-2, P2-4 and P2-6 on Workflow A (task p2-weekly-hardening, docs/threat-model.md section 6).

P2-1: the key-holding job installs only hash-checked packages. P2-2: open-pr pushes only new,
id-named scripts. P2-4: a read-only job re-checks the queue before the PR opens. P2-6: runs never
overlap. The open-pr tests run its `run:` steps under bash in a scratch git repo, with a local bare
remote and a fake `gh`, so they need bash and git (Linux CI).

Review round 1 (security): the artifact is untrusted, so validate and open-pr download it to
`${{ runner.temp }}/artifact`, never over the checkout, and one shared step copies only new, regular,
id-named `queue/approved/*.json` files into the workspace before pytest or any git command.

"""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tests import workflow_rules as rules
from tests.test_weekly_workflow import assert_known_jobs, job_run, job_steps, uses, workflow
from tests.workflow_rules import needs_of as needs

ROOT = Path(__file__).resolve().parent.parent
HASHED = ROOT / "requirements-generate.txt"
# What pydantic 2.14 and soundfile 0.14 pull in on the runner: the full `pip download` resolve of
# requirements.txt for manylinux x86_64, CPython 3.12, on 2026-11-18. Update when either is bumped.
TRANSITIVE = {"pydantic-core", "annotated-types", "typing-extensions", "typing-inspection", "cffi",
              "pycparser"}
REQUIREMENT = re.compile(r"([A-Za-z0-9_.-]+)==(\S+)((?:\s+--hash=sha256:[0-9a-f]{64})+)")
NEW = "queue/approved/new-case.json"
OLD = "queue/approved/old-case.json"


def normalise(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def pins(path: Path, hashed: bool) -> dict[str, str]:
    """name -> version for every requirement line; each line must be pinned (and hashed if asked)."""
    assert path.is_file(), f"{path.name} is missing"
    found = {}
    for line in path.read_text(encoding="utf-8").replace("\\\n", " ").splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        match = REQUIREMENT.fullmatch(line) if hashed else re.fullmatch(r"([A-Za-z0-9_.-]+)==(\S+)", line)
        assert match, f"{path.name}: '{line}' is not pinned" + (" with sha256 hashes" if hashed else "")
        found[normalise(match.group(1))] = match.group(2)
    return found


def test_hashed_requirements_pin_every_package() -> None:
    hashed = pins(HASHED, hashed=True)
    direct = pins(ROOT / "requirements.txt", hashed=False)
    for name, version in direct.items():
        assert hashed.get(name) == version, f"{name}: requirements-generate.txt differs from requirements.txt"
    assert TRANSITIVE <= set(hashed), TRANSITIVE - set(hashed)


def test_key_job_installs_only_hashed_packages() -> None:
    installs = [line for line in job_run(workflow(), "generate").splitlines() if "pip install" in line]
    assert installs, "the generate job installs its packages"
    for line in installs:
        assert "--require-hashes" in line and "-r requirements-generate.txt" in line, line
        assert "requirements.txt" not in line, "the unhashed file never installs where the key is"


def test_validate_job_rechecks_the_queue_without_credentials() -> None:
    wf = workflow()
    assert_known_jobs(wf)
    job = wf["jobs"]["validate"]
    assert needs(job) == ["generate"]
    assert "validate" in needs(wf["jobs"]["open-pr"])
    assert job.get("permissions", rules.READ_ONLY) == rules.READ_ONLY
    assert "secrets" not in str(job).lower()
    assert not rules.TOKEN_REF.search(str(job)) and "GH_TOKEN" not in str(job)
    assert uses(wf, "validate", "actions/checkout") and uses(wf, "validate", "actions/download-artifact")
    for checkout in uses(wf, "validate", "actions/checkout"):
        assert checkout["with"]["persist-credentials"] is False
    run = job_run(wf, "validate")
    assert "--require-hashes" in run and "-r requirements-generate.txt" in run
    assert "pytest" in run and "tests/test_queue_scripts.py" in run
    assert "pipeline.script.batch" not in run


def test_runs_never_overlap() -> None:
    assert workflow().get("concurrency") == {"group": "weekly-scripts", "cancel-in-progress": False}


RUNNER_TEMP = re.compile(r"\$\{\{\s*runner\.temp\s*\}\}")


# Every artifact of the workflow and its folder in the runner's temp folder. p3h-workflow-a's directed and
# judged sets replace weekly-scripts stage by stage with the same layout, so they share its folder; no job
# downloads two of them (tests/test_weekly_modes.py). open-pr compares weekly-final with weekly-scripts,
# so it has its own.
DOWNLOADS = {
    "weekly-scripts": "RT/artifact", "weekly-images": "RT/images", "weekly-keys": "RT/keys",
    "repaint-list": "RT/repaint",
    "weekly-directed": "RT/artifact", "weekly-judged": "RT/artifact", "weekly-final": "RT/final",
    "weekly-frames": "RT/frames", "weekly-frames-final": "RT/frames",
}


@pytest.mark.parametrize("job", ["validate", "paint", "open-pr"])
def test_artifact_never_lands_on_the_checkout(job: str) -> None:
    downloads = uses(workflow(), job, "actions/download-artifact")
    assert downloads, f"{job} downloads the artifact"
    for step in downloads:
        given = step.get("with") or {}
        path = RUNNER_TEMP.sub("RT", str(given.get("path", ""))).rstrip("/")
        assert path == DOWNLOADS.get(rules.downloaded(workflow(), job, step)[1]), f"{job}: {given!r}"


def test_validate_job_is_explicitly_read_only_and_uncached() -> None:
    wf = workflow()
    assert wf["jobs"]["validate"].get("permissions") == rules.READ_ONLY, "state contents: read"
    for step in uses(wf, "validate", "actions/setup-python"):
        assert "cache" not in (step.get("with") or {}), "validate never restores generate's pip cache"


def run_steps(job: str) -> list[str]:
    return [str(step["run"]) for step in job_steps(workflow(), job) if "run" in step]


def test_validate_copies_the_artifact_with_the_open_pr_step() -> None:
    validate, open_pr = run_steps("validate"), run_steps("open-pr")
    shared = [i for i, run in enumerate(validate) if run in open_pr]
    assert shared, "validate reuses open-pr's filtered copy step, text for text"
    pytest_step = next(i for i, run in enumerate(validate) if "pytest" in run and "pip" not in run)
    assert shared[0] < pytest_step, "the copy runs before pytest"
    copy = open_pr.index(validate[shared[0]])
    push = next(i for i, run in enumerate(open_pr) if "git push" in run)
    assert copy < push and "git push" not in open_pr[copy], "open-pr copies before any commit"
    [copy_step] = [s for s in job_steps(workflow(), "open-pr") if s.get("run") == open_pr[copy]]
    assert "GH_TOKEN" not in (copy_step.get("env") or {}), "the copy step never holds the token"
    paint = run_steps("paint")
    assert validate[shared[0]] in paint, "paint brings the scripts in with the same filtered step"
    painting = next(i for i, run in enumerate(paint) if "pipeline.visuals.paint" in run)
    assert paint.index(validate[shared[0]]) < painting, "the copy runs before any pipeline code"


BASH = shutil.which("bash") or "bash"
bash_and_git = pytest.mark.skipif(
    sys.platform == "win32" or not shutil.which("bash") or not shutil.which("git"),
    reason="runs the open-pr shell steps; needs bash and git on Linux (CI)")
HERMETIC = {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_TERMINAL_PROMPT": "0"}


def git(cwd: Path, *args: str) -> str:
    result = subprocess.run(["git", "-c", "user.name=test", "-c", "user.email=test@example.invalid",
                             *args], cwd=cwd, env={**os.environ, **HERMETIC}, check=True,
                            capture_output=True, text=True, timeout=60)
    return result.stdout


def write(path: Path, text: str = "{}\n") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def checkout_with_artifact(tmp_path: Path) -> tuple[Path, Path, str]:
    """A clone of a remote whose main holds one approved script, plus the downloaded artifact in
    `<tmp>/runner/artifact`: the unchanged old script (generate uploads the whole folder), one new
    script and pr_body.md. The checkout itself stays clean. Returns the work tree, the bare remote
    and the base commit."""
    remote, repo = tmp_path / "remote.git", tmp_path / "repo"
    git(tmp_path, "init", "-q", "--bare", str(remote))
    git(tmp_path, "init", "-q", "-b", "main", str(repo))
    shutil.copy(ROOT / ".gitignore", repo / ".gitignore")
    write(repo / OLD)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "base")
    git(repo, "remote", "add", "origin", str(remote))
    artifact = tmp_path / "runner" / "artifact"
    write(artifact / OLD)
    write(artifact / NEW)
    write(artifact / "out" / "batch" / "pr_body.md", "body\n")
    return repo, remote, git(repo, "rev-parse", "HEAD").strip()


def artifact_of(tmp_path: Path) -> Path:
    return tmp_path / "runner" / "artifact"


# Stand-ins on PATH: gh logs its arguments; sudo does nothing; python logs its arguments and, when asked
# to paint, lists the scripts folder it was given (the paint job paints only this batch's new scripts) and
# keeps the target list of a repaint (`--only TARGETS SCRIPTS ...`), or, when asked for the key check,
# keeps a copy of the scripts and images folders it was given.
FAKE_GH = '#!/bin/sh\necho "$@" >> "$GH_LOG"\n'
FAKE_PYTHON = ('#!/bin/sh\necho "$@" >> "$PY_LOG"\n'
               'if [ "$1" = "-m" ] && [ "$2" = "pipeline.visuals.paint" ]; then\n'
               '  if [ "$3" = "--only" ]; then cat "$4" > "$PAINT_TARGETS"; shift 2; fi\n'
               '  ls -A "$3" > "$PAINT_LIST"\nfi\n'
               'if [ "$2" = "pipeline.visuals.toon.preflight" ] && [ "$3" != "--list" ]; then\n'
               '  mkdir "$KEYED" && cp -R "$3" "$KEYED/scripts" && cp -R "$4" "$KEYED/images"\nfi\n')
FAKE_SUDO = "#!/bin/sh\nexit 0\n"


RESULT = re.compile(r"\$\{\{\s*needs\.([a-z-]+)\.result\s*\}\}")
OUTPUT = re.compile(r"\$\{\{\s*needs\.([a-z-]+)\.outputs\.[\w-]+\s*\}\}")
INPUT = re.compile(r"\$\{\{\s*inputs\.([A-Za-z0-9_-]+)\s*\}\}")


def stand_in_final(tmp_path: Path, repo: Path) -> None:
    """open-pr commits only what the final critic passed (p3h-workflow-a). A test of its other steps gives it
    one that passed every script of the batch unchanged. tests/test_weekly_shots.py tests the real one."""
    source, final = artifact_of(tmp_path) / "queue" / "approved", tmp_path / "runner" / "final"
    if final.exists() or not source.is_dir():
        return
    write(final / "out" / "shots" / "report.md", "- every script passed\n")
    for path in source.glob("*.json"):
        old = repo / "queue" / "approved" / path.name
        if path.is_file() and not (old.is_file() and old.read_bytes() == path.read_bytes()):
            try:
                text = json.dumps({**json.loads(path.read_text(encoding="utf-8")), "shots": {}})
            except ValueError:
                text = "not json, so the copy step refuses it first"
            write(final / "queue" / "approved" / path.name, text)


def run_job(tmp_path: Path, repo: Path, job: str = "open-pr", inputs: dict[str, str] | None = None,
            forced: dict[str, str] | None = None) -> int:
    """Runs every `run:` step of `job` in order, as GitHub does (`bash -e`), with the fake gh and
    python first on PATH, RUNNER_TEMP set and `${{ runner.temp }}` in step env resolved to it;
    `${{ inputs.<name> }}` resolves from `inputs` when given (a dispatch with those inputs); any
    other expression becomes a dummy. The other jobs end as rules.job_results says, with `forced` results
    if given, and `${{ needs.<job>.result }}` in step env resolves to that; an output of a job that succeeded
    is "1", which passes for an artifact id. Nothing runs when the job's
    `if:` does not hold, nor a step when its own does not. Returns the first non-zero exit code, else 0."""
    given = inputs or {}
    if job == "open-pr" and "critic-final" in workflow()["jobs"]:
        stand_in_final(tmp_path, repo)
    bin_dir = tmp_path / "bin"
    for name, text in (("gh", FAKE_GH), ("python", FAKE_PYTHON), ("sudo", FAKE_SUDO)):
        write(bin_dir / name, text)
        (bin_dir / name).chmod(0o755)
    runner = str(tmp_path / "runner")
    base_env = {**os.environ, **HERMETIC, "GH_LOG": str(tmp_path / "gh.log"), "RUNNER_TEMP": runner,
                "PY_LOG": str(tmp_path / "python.log"), "PAINT_LIST": str(tmp_path / "paint.list"),
                "PAINT_TARGETS": str(tmp_path / "paint.targets"), "KEYED": str(tmp_path / "keyed"),
                "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}
    switches = {name: value == "true" for name, value in given.items()}
    results = rules.job_results(workflow(), switches, forced)
    if results[job] == "skipped":
        return 0
    states = {name: results[name] for name in needs(workflow()["jobs"][job])}
    for number, step in enumerate(job_steps(workflow(), job)):
        if "run" not in step or not rules.condition(step.get("if"), states, switches, []):
            continue
        script = tmp_path / f"{job}-step{number}.sh"
        script.write_text(str(step["run"]), encoding="utf-8")
        outputs = {k: OUTPUT.sub(lambda m: "1" if states.get(m.group(1)) == "success" else "", str(v))
                   for k, v in (step.get("env") or {}).items()}
        step_env = {k: INPUT.sub(lambda m: given.get(m.group(1), m.group(0)),
                                 RUNNER_TEMP.sub(lambda _: runner,
                                                 RESULT.sub(lambda m: states.get(m.group(1), ""), str(v))))
                    for k, v in outputs.items()}
        env = {**base_env, **{k: "dummy" if "${{" in v else v for k, v in step_env.items()}}
        result = subprocess.run([BASH, "-e", script.as_posix()], cwd=repo, env=env, capture_output=True,
                                text=True, timeout=120)
        if result.returncode:
            return result.returncode
    return 0


def pushed(remote: Path, base: str) -> dict[str, set[str]]:
    """Each branch on the remote with the files it changes against `base`."""
    branches = git(remote, "for-each-ref", "--format=%(refname)", "refs/heads").split()
    return {b: set(filter(None, git(remote, "diff", "--name-only", "-z", base, b).split("\0")))
            for b in branches}


@bash_and_git
def test_open_pr_pushes_only_the_new_script(tmp_path: Path) -> None:
    repo, remote, base = checkout_with_artifact(tmp_path)
    assert run_job(tmp_path, repo) == 0
    [(branch, files)] = pushed(remote, base).items()
    assert branch.startswith("refs/heads/scripts/")
    assert files == {NEW}
    [create] = [line for line in (tmp_path / "gh.log").read_text(encoding="utf-8").splitlines()
                if "pr create" in line]
    body = create.split("--body-file ", 1)[1].split()[0]
    assert body.startswith(f"{tmp_path / 'runner'}/"), "the PR body file is in the temp folder"
    assert "body" in Path(body).read_text(encoding="utf-8"), "the batch's PR body is kept"
    assert not (repo / "out").exists(), "nothing but new scripts and their paintings reach the checkout"


@bash_and_git
def test_open_pr_refuses_an_edited_approved_script(tmp_path: Path) -> None:
    # A script missing from the artifact deletes nothing now (it is never extracted over the
    # checkout), so only an edit is a case.
    repo, remote, base = checkout_with_artifact(tmp_path)
    write(artifact_of(tmp_path) / OLD, '{"edited": true}\n')
    assert run_job(tmp_path, repo) != 0
    assert pushed(remote, base) == {}
    assert not (tmp_path / "gh.log").exists()


@bash_and_git
@pytest.mark.parametrize("name", ["Bad-Case.json", "bad_case.json", "a--b.json", "-x.json",
                                  "case.json.txt", "run.sh", "sub/case.json", "café.json",
                                  ".hidden.json"])
def test_open_pr_never_pushes_a_badly_named_file(tmp_path: Path, name: str) -> None:
    repo, remote, base = checkout_with_artifact(tmp_path)
    write(artifact_of(tmp_path) / "queue" / "approved" / name)
    run_job(tmp_path, repo)
    for files in pushed(remote, base).values():
        assert files == {NEW}


@bash_and_git
@pytest.mark.parametrize("kind", ["symlink", "directory", "fifo"])
def test_open_pr_refuses_a_non_regular_file(tmp_path: Path, kind: str) -> None:
    repo, remote, base = checkout_with_artifact(tmp_path)
    odd = artifact_of(tmp_path) / "queue" / "approved" / "odd-case.json"
    if kind == "symlink":
        odd.symlink_to(repo / ".git" / "config")
    elif kind == "directory":
        write(odd / "inner.json")
    else:
        os.mkfifo(odd)
    assert run_job(tmp_path, repo) != 0
    assert pushed(remote, base) == {}
    assert not (tmp_path / "gh.log").exists()


@bash_and_git
def test_open_pr_ignores_files_outside_queue_approved(tmp_path: Path) -> None:
    repo, remote, base = checkout_with_artifact(tmp_path)
    planted = [".git/hooks/pre-commit", ".git/config", "conftest.py", "pytest.py", "pyproject.toml",
               "tests/test_queue_scripts.py", "queue/inbox/x-case.json"]
    for name in planted:
        write(artifact_of(tmp_path) / name)
    # open-pr may write the checkout's config itself (identity, upstream), so check for the planted
    # one by its marker and by its fsmonitor command, which git would run on status or add.
    marker = tmp_path / "fsmonitor-ran"
    write(artifact_of(tmp_path) / ".git" / "config",
          f"[core]\n\tfsmonitor = touch '{marker}'\n[alias]\n\tpwned = planted-config\n")
    run_job(tmp_path, repo)
    assert "planted-config" not in (repo / ".git" / "config").read_text(encoding="utf-8")
    assert not marker.exists(), "git ran the planted config's fsmonitor command"
    for name in planted[2:] + [".git/hooks/pre-commit"]:
        assert not (repo / name).exists(), f"{name} reached the checkout"
    for files in pushed(remote, base).values():
        assert files == {NEW}


@bash_and_git
def test_open_pr_runs_no_git_hooks(tmp_path: Path) -> None:
    repo, remote, base = checkout_with_artifact(tmp_path)
    marker = tmp_path / "hook-ran"
    for hook in ("pre-commit", "commit-msg", "post-checkout", "post-commit", "pre-push",
                 "reference-transaction"):
        write(repo / ".git" / "hooks" / hook, f"#!/bin/sh\ntouch '{marker}'\nexit 1\n")
        (repo / ".git" / "hooks" / hook).chmod(0o755)
    assert run_job(tmp_path, repo) == 0
    assert not marker.exists(), "git ran a hook in the job that holds the write token"
    assert list(pushed(remote, base).values()) == [{NEW}]


def test_acceptance() -> None:
    """The key job and the validate job install from hashed pins that match requirements.txt; a
    read-only, keyless, uncached validate job runs the queue check before open-pr; runs never
    overlap; no later job extracts an artifact over its checkout, and validate, paint and open-pr
    copy the scripts in with the same step. The open-pr shell tests above must also pass in CI."""
    test_hashed_requirements_pin_every_package()
    test_key_job_installs_only_hashed_packages()
    test_validate_job_rechecks_the_queue_without_credentials()
    test_runs_never_overlap()
    for job in ("validate", "paint", "open-pr"):
        test_artifact_never_lands_on_the_checkout(job)
    test_validate_job_is_explicitly_read_only_and_uncached()
    test_validate_copies_the_artifact_with_the_open_pr_step()

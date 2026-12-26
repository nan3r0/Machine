"""Workflow A's respec mode (task p3g-respec; .harness/handoffs/p3g-toon-port-plan.md, wave 4).

A dispatch input `respec` (boolean, default false) switches the run from writing new scripts to
giving the approved painted scripts a toon spec (pipeline.script.respec). Contract:
- Mode is chosen in shell from a step env variable set to `${{ inputs.respec }}`, never by a step
  `if:`, and respec mode runs only when the value is exactly `true` (a schedule has no input).
- generate: the one keyed step runs `python -m pipeline.script.respec sources queue out/batch` in
  respec mode and the batch command otherwise, never both.
- The shared copy step (text-identical in validate, paint and open-pr) keeps its normal rules when
  not in respec mode. In respec mode it accepts a changed approved script only when the checkout's
  version has no cast (no `cast` key or an empty list) and the two differ in nothing but `cast`
  and each scene's `visual.data`; it refuses any other change, a script that already has a cast,
  invalid JSON and any new script, and needs at least one changed script. The shell tests put a
  fake `python` first on PATH, so the step compares JSON with jq (preinstalled on ubuntu-latest), not python.
- paint paints the scripts the copy changed or added (`git ls-files --others --modified`), so a
  second respec run on top of a merged first paints only what it changes.
- open-pr accepts `<script id>/<cast id>.jpg` for a script the PR adds or changes, refuses
  `<n>.jpg` for a changed script (it would overwrite a tracked painting), and pushes a branch
  starting `respec/` in respec mode, so a same-day normal run cannot clash.
Shell tests need bash, git and jq (Linux CI).
"""

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from pipeline.constants import IMAGES_DIR
from tests.test_weekly_hardening import ROOT, bash_and_git, git, pushed, run_job, write
from tests.test_weekly_images import pr_body, with_images
from tests.test_weekly_workflow import job_steps, workflow

RESPEC = {"respec": "true"}
APPROVED = "queue/approved"
SAMPLE = ROOT / APPROVED / "sample-65s.json"
PAINTED = ROOT / "tests" / "fixtures" / "scripts" / "paint-demo.json"
TOON = ROOT / "tests" / "fixtures" / "toon" / "paint-demo.json"
# Respec never touches sample-65s (owner T4), so the respecced scripts are paint-demo under two names;
# the guard only compares JSON and the sprite paths key on the file name.
DEMOS = ("paint-demo", "paint-demo-two")
needs_jq = pytest.mark.skipif(not shutil.which("jq"), reason="the respec copy step compares JSON with jq")


def text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def approved(name: str) -> str:
    return f"{APPROVED}/{name}.json"


def sprites(name: str) -> list[str]:
    return [f"{name}/{member['id']}.jpg" for member in json.loads(text(TOON))["cast"]]


def without_spec(script: dict[str, Any]) -> dict[str, Any]:
    scenes = [{**scene, "visual": {k: v for k, v in scene["visual"].items() if k != "data"}}
              for scene in script["scenes"]]
    return {**{k: v for k, v in script.items() if k != "cast"}, "scenes": scenes}


def checkout(tmp_path: Path, main: dict[str, str],
             artifact: dict[str, str] | None) -> tuple[Path, Path, str]:
    """A clone whose main holds `main` (path -> text) and the downloaded artifact holding
    `artifact` plus pr_body.md, or no artifact when it is None. Returns the work tree, the
    bare remote and the base commit."""
    tmp_path.mkdir(parents=True, exist_ok=True)
    remote, repo = tmp_path / "remote.git", tmp_path / "repo"
    git(tmp_path, "init", "-q", "--bare", str(remote))
    git(tmp_path, "init", "-q", "-b", "main", str(repo))
    shutil.copy(ROOT / ".gitignore", repo / ".gitignore")
    for name, body in main.items():
        write(repo / name, body)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "base")
    git(repo, "remote", "add", "origin", str(remote))
    runner = tmp_path / "runner" / "artifact"
    if artifact is not None:
        for name, body in {**artifact, "out/batch/pr_body.md": "respec body\n"}.items():
            write(runner / name, body)
    return repo, remote, git(repo, "rev-parse", "HEAD").strip()


def painted_main() -> dict[str, str]:
    """paint-demo has no `cast` key; paint-demo-two has `"cast": []`, as batch writes a script
    before p3g-writer merges. The guard must treat both as no cast."""
    empty_cast = json.dumps({**json.loads(text(PAINTED)), "cast": []}, indent=2) + "\n"
    return {approved("sample-65s"): text(SAMPLE), approved("paint-demo"): text(PAINTED),
            approved("paint-demo-two"): empty_cast}


def respecced() -> dict[str, str]:
    """The artifact of a respec run: both demos respecced, sample-65s byte-identical."""
    return {approved("sample-65s"): text(SAMPLE), **{approved(name): text(TOON) for name in DEMOS}}


def first_run(tmp_path: Path) -> tuple[Path, Path, str]:
    return checkout(tmp_path, painted_main(), respecced())


def second_run(tmp_path: Path) -> tuple[Path, Path, str]:
    """main holds a merged first run of paint-demo (with its sprites) and painted paint-demo-two
    with a committed painting; the artifact changes only paint-demo-two."""
    main = {**painted_main(), approved("paint-demo"): text(TOON),
            **{f"{IMAGES_DIR}/{name}": "jpeg" for name in [*sprites("paint-demo"), "paint-demo-two/1.jpg"]}}
    return checkout(tmp_path, main, respecced())


def test_fixtures_differ_only_in_the_spec() -> None:
    """The shell cases rest on this: the toon fixture is the painted script plus a spec."""
    painted, toon = json.loads(text(PAINTED)), json.loads(text(TOON))
    assert not painted.get("cast") and toon["cast"]
    assert without_spec(painted) == without_spec(toon)


def test_dispatch_input() -> None:
    inputs = (workflow()["on"]["workflow_dispatch"] or {}).get("inputs") or {}
    assert inputs["respec"]["type"] == "boolean"
    assert inputs["respec"].get("default") is False


def test_mode_is_never_a_step_condition() -> None:
    for job in workflow()["jobs"]:
        for step in job_steps(workflow(), job):
            assert "respec" not in str(step.get("if", "")), f"{job}: respec mode is chosen in shell"


@bash_and_git
@pytest.mark.parametrize(("inputs", "runs", "skips"), [
    (RESPEC, "-m pipeline.script.respec sources queue out/batch", "pipeline.script.batch"),
    (None, "-m pipeline.script.batch sources queue out/batch", "pipeline.script.respec"),
    ({"respec": "false"}, "-m pipeline.script.batch sources queue out/batch", "pipeline.script.respec"),
])
def test_generate_runs_one_command(tmp_path: Path, inputs: dict[str, str] | None, runs: str,
                                   skips: str) -> None:
    repo, _, _ = checkout(tmp_path, painted_main(), {})
    assert run_job(tmp_path, repo, "generate", inputs) == 0
    log = text(tmp_path / "python.log")
    assert runs in log and skips not in log


@bash_and_git
@needs_jq
def test_acceptance(tmp_path: Path) -> None:
    """A respec dispatch copies, paints and commits the respecced scripts with their sprites on a
    respec/ branch, with the batch's PR body; the unchanged sample-65s passes and is not committed."""
    repo, _, _ = first_run(tmp_path)
    assert run_job(tmp_path, repo, "validate", RESPEC) == 0
    for name in DEMOS:
        assert text(repo / approved(name)) == text(TOON)
    repo, remote, base = first_run(tmp_path / "pr")
    names = [sprite for name in DEMOS for sprite in sprites(name)]
    with_images(tmp_path / "pr", *names)
    assert run_job(tmp_path / "pr", repo, inputs=RESPEC) == 0
    [(branch, files)] = pushed(remote, base).items()
    assert branch.startswith("refs/heads/respec/")
    assert files == {*(approved(name) for name in DEMOS), *(f"{IMAGES_DIR}/{name}" for name in names)}
    assert "respec body" in pr_body(tmp_path / "pr")


@bash_and_git
@needs_jq
def test_paint_lists_the_respecced_scripts(tmp_path: Path) -> None:
    repo, _, _ = first_run(tmp_path)
    assert run_job(tmp_path, repo, "paint", RESPEC) == 0
    assert sorted(text(tmp_path / "paint.list").split()) == sorted(f"{name}.json" for name in DEMOS)


@bash_and_git
@needs_jq
def test_second_run_on_a_merged_first(tmp_path: Path) -> None:
    repo, _, _ = second_run(tmp_path)
    assert run_job(tmp_path, repo, "paint", RESPEC) == 0
    assert text(tmp_path / "paint.list").split() == ["paint-demo-two.json"]
    repo, remote, base = second_run(tmp_path / "pr")
    new = sprites("paint-demo-two")
    with_images(tmp_path / "pr", *new)
    assert run_job(tmp_path / "pr", repo, inputs=RESPEC) == 0
    [files] = pushed(remote, base).values()
    assert files == {approved("paint-demo-two"), *(f"{IMAGES_DIR}/{name}" for name in new)}


def edited(change: str) -> str:
    script = json.loads(text(TOON))
    if change == "title":
        script["title"] += " again"
    elif change == "narration":
        script["scenes"][0]["narration"] += " Really."
    else:
        script["cast"][0]["prompt"] += " blue"
    return json.dumps(script)


@bash_and_git
@needs_jq
@pytest.mark.parametrize("case", ["title", "narration", "invalid json", "new script", "nothing changed",
                                  "already has a cast"])
def test_respec_copy_refuses(tmp_path: Path, case: str) -> None:
    main, artifact = painted_main(), respecced()
    demo = approved("paint-demo")
    if case in ("title", "narration"):
        artifact[demo] = edited(case)
    elif case == "invalid json":
        artifact[demo] = "{not json\n"
    elif case == "new script":
        artifact[approved("new-case")] = text(TOON)
    elif case == "nothing changed":
        artifact = dict(main)
    else:
        main = {**main, demo: text(TOON)}
        artifact = {**main, demo: edited("cast")}
    repo, remote, base = checkout(tmp_path, main, artifact)
    assert run_job(tmp_path, repo, inputs=RESPEC) != 0
    assert pushed(remote, base) == {}


@bash_and_git
@pytest.mark.parametrize("inputs", [None, {"respec": "false"}, {"respec": "True"}])
def test_normal_mode_still_refuses_a_respecced_script(tmp_path: Path, inputs: dict[str, str] | None) -> None:
    repo, remote, base = first_run(tmp_path)
    assert run_job(tmp_path, repo, inputs=inputs) != 0
    assert pushed(remote, base) == {}


@bash_and_git
@needs_jq
@pytest.mark.parametrize("name", ["paint-demo-two/1.jpg", "paint-demo/ship.jpg", "sample-65s/ship.jpg",
                                  "other-case/ship.jpg"])
def test_open_pr_refuses_a_painting_or_a_foreign_sprite(tmp_path: Path, name: str) -> None:
    """In the second run only paint-demo-two changes: its tracked painting stays, and the other
    scripts' images cannot change."""
    repo, remote, base = second_run(tmp_path)
    with_images(tmp_path, sprites("paint-demo-two")[0], name)
    assert run_job(tmp_path, repo, inputs=RESPEC) != 0
    assert pushed(remote, base) == {}

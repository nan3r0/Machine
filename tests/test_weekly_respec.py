"""Workflow A's respec mode (task p3g-respec; .harness/handoffs/p3g-toon-port-plan.md, wave 4).

A dispatch input `respec` (boolean, default false) switches the run from writing new scripts to
giving the approved painted scripts a toon spec (pipeline.script.respec). Contract:
- Mode is chosen in shell from a step env variable set to `${{ inputs.respec }}`, never by a step
  `if:`, and respec mode runs only when the value is exactly `true` (a schedule has no input).
- generate: the one keyed step runs `python -m pipeline.script.respec sources queue out/batch` in
  respec mode and the batch command otherwise, never both.
- The shared copy step (text-identical in validate, paint and open-pr) keeps its normal rules when
  not in respec mode. In respec mode it accepts a changed approved script only when the checkout's
  version has no cast and the two differ in nothing but `cast` and each scene's `visual.data`; it
  refuses any other change, a script that already has a cast, invalid JSON and any new script, and
  needs at least one changed script. The shell tests put a fake `python` first on PATH, so the step
  compares JSON with jq (preinstalled on ubuntu-latest), not python.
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
PAINTED = {"sample-65s": ROOT / "queue" / "approved" / "sample-65s.json",
           "paint-demo": ROOT / "tests" / "fixtures" / "scripts" / "paint-demo.json"}
TOON = {name: ROOT / "tests" / "fixtures" / "toon" / f"{name}.json" for name in PAINTED}
APPROVED = "queue/approved"
needs_jq = pytest.mark.skipif(not shutil.which("jq"), reason="the respec copy step compares JSON with jq")


def text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def cast_ids(name: str) -> list[str]:
    return [member["id"] for member in json.loads(text(TOON[name]))["cast"]]


def without_spec(script: dict[str, Any]) -> dict[str, Any]:
    scenes = [{**scene, "visual": {k: v for k, v in scene["visual"].items() if k != "data"}}
              for scene in script["scenes"]]
    return {**{k: v for k, v in script.items() if k != "cast"}, "scenes": scenes}


def checkout(tmp_path: Path, main: dict[str, str], artifact: dict[str, str]) -> tuple[Path, Path, str]:
    """A clone whose main holds `main` (path -> text) and the downloaded artifact holding
    `artifact` plus pr_body.md. Returns the work tree, the bare remote and the base commit."""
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
    for name, body in artifact.items():
        write(runner / name, body)
    write(runner / "out" / "batch" / "pr_body.md", "respec body\n")
    return repo, remote, git(repo, "rev-parse", "HEAD").strip()


def scripts(source: dict[str, Path]) -> dict[str, str]:
    return {f"{APPROVED}/{name}.json": text(path) for name, path in source.items()}


def first_run(tmp_path: Path) -> tuple[Path, Path, str]:
    """main holds both painted scripts; the artifact holds both respecced."""
    return checkout(tmp_path, scripts(PAINTED), scripts(TOON))


def second_run(tmp_path: Path) -> tuple[Path, Path, str]:
    """main holds a merged first run (toon sample-65s with its sprites) and painted paint-demo; the
    artifact changes only paint-demo."""
    main = {**scripts({"sample-65s": TOON["sample-65s"], "paint-demo": PAINTED["paint-demo"]}),
            **{f"{IMAGES_DIR}/sample-65s/{cid}.jpg": "jpeg" for cid in cast_ids("sample-65s")}}
    return checkout(tmp_path, main, scripts(TOON))


def test_fixtures_differ_only_in_the_spec() -> None:
    """The shell cases rest on this: each toon fixture is its painted script plus a spec."""
    for name in PAINTED:
        painted, toon = json.loads(text(PAINTED[name])), json.loads(text(TOON[name]))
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
    repo, _, _ = checkout(tmp_path, scripts(PAINTED), {})
    assert run_job(tmp_path, repo, "generate", inputs) == 0
    log = text(tmp_path / "python.log")
    assert runs in log and skips not in log


@bash_and_git
@needs_jq
def test_acceptance(tmp_path: Path) -> None:
    """A respec dispatch copies, paints and commits both respecced scripts with their sprites on a
    respec/ branch, with the batch's PR body."""
    repo, remote, base = first_run(tmp_path)
    assert run_job(tmp_path, repo, "validate", RESPEC) == 0
    for name in TOON:
        assert text(repo / APPROVED / f"{name}.json") == text(TOON[name])
    repo, remote, base = first_run(tmp_path / "pr")
    sprites = [f"{name}/{cid}.jpg" for name in TOON for cid in cast_ids(name)]
    with_images(tmp_path / "pr", *sprites)
    assert run_job(tmp_path / "pr", repo, inputs=RESPEC) == 0
    [(branch, files)] = pushed(remote, base).items()
    assert branch.startswith("refs/heads/respec/")
    assert files == {*scripts(TOON), *(f"{IMAGES_DIR}/{name}" for name in sprites)}
    assert "respec body" in pr_body(tmp_path / "pr")


@bash_and_git
@needs_jq
def test_paint_lists_the_respecced_scripts(tmp_path: Path) -> None:
    repo, _, _ = first_run(tmp_path)
    assert run_job(tmp_path, repo, "paint", RESPEC) == 0
    assert sorted(text(tmp_path / "paint.list").split()) == ["paint-demo.json", "sample-65s.json"]


@bash_and_git
@needs_jq
def test_second_run_on_a_merged_first(tmp_path: Path) -> None:
    repo, _, _ = second_run(tmp_path)
    assert run_job(tmp_path, repo, "paint", RESPEC) == 0
    assert text(tmp_path / "paint.list").split() == ["paint-demo.json"]
    repo, remote, base = second_run(tmp_path / "pr")
    sprites = [f"paint-demo/{cid}.jpg" for cid in cast_ids("paint-demo")]
    with_images(tmp_path / "pr", *sprites)
    assert run_job(tmp_path / "pr", repo, inputs=RESPEC) == 0
    [files] = pushed(remote, base).values()
    assert files == {f"{APPROVED}/paint-demo.json", *(f"{IMAGES_DIR}/{name}" for name in sprites)}


def edited(name: str, change: str) -> str:
    script = json.loads(text(TOON[name]))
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
    main, artifact = scripts(PAINTED), scripts(TOON)
    demo = f"{APPROVED}/paint-demo.json"
    if case in ("title", "narration"):
        artifact[demo] = edited("paint-demo", case)
    elif case == "invalid json":
        artifact[demo] = "{not json\n"
    elif case == "new script":
        artifact[f"{APPROVED}/new-case.json"] = text(TOON["paint-demo"])
    elif case == "nothing changed":
        artifact = dict(main)
    else:
        main = {**main, demo: text(TOON["paint-demo"])}
        artifact = {**main, demo: edited("paint-demo", "cast")}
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
@pytest.mark.parametrize("name", ["paint-demo/1.jpg", "sample-65s/ship.jpg", "other-case/ship.jpg"])
def test_open_pr_refuses_a_painting_or_a_foreign_sprite(tmp_path: Path, name: str) -> None:
    """In the second run sample-65s is unchanged, so its sprites cannot change either."""
    repo, remote, base = second_run(tmp_path)
    with_images(tmp_path, f"paint-demo/{cast_ids('paint-demo')[0]}.jpg", name)
    assert run_job(tmp_path, repo, inputs=RESPEC) != 0
    assert pushed(remote, base) == {}

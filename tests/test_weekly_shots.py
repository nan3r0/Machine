"""Workflow A's shot jobs in the shell (task p3h-workflow-a): which scripts, plans, sprites and code get from
one job to the next, and what open-pr, which holds the write token, commits. The rules on jobs, secrets,
conditions and artifact ids are in tests/test_weekly_modes.py; tests/weekly_chain.py runs the jobs.

Contract, besides those files:
- The shared copy step takes a fourth kind of change, in `shots` mode only: a script on main that has a cast
  and no shots may gain `shots`, and nothing else. In respec mode a respecced script may carry `shots` too.
  "No shots" is a missing key or null, which is how pydantic writes it. shots wins over respec.
- SCRIPTS_DIR holds this run's scripts only. In shots mode those are main's scripts with a cast and no shots.
- frames and frames-final run the queue check on what they render first, from the repo root, with FFmpeg,
  into an empty folder, on the sprites of this run (weekly-images; in shots mode main's).
- A script that is left out is in no later artifact, and its sprites are not committed; the others go on.
- With no script left some job fails, its log has the report, and no PR opens.
- open-pr commits a script from weekly-final when it equals its validated copy in everything but `shots`. The
  validated copy is what the shared copy step brought in, in shots mode main's script. In shots mode it
  commits scripts only and reads no artifact but weekly-final. A weekly-final without scripts or without a
  regular report file fails the job.
- The PR body ends with "## Shots" and the report; its other sections stay.
Shell tests need bash, git and jq (Linux CI).
"""

import json
import os
import re
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pipeline.constants import IMAGES_DIR
from tests import workflow_rules as rules
from tests.test_weekly_hardening import BASH, ROOT, bash_and_git, run_steps, write
from tests.test_weekly_respec import PAINTED, SAMPLE, TOON, approved, needs_jq, text
from tests.test_weekly_workflow import TASK_JOBS, job_steps, workflow
from tests.weekly_chain import Chain, Files

SHOT_JOBS = sorted(TASK_JOBS["p3h-workflow-a"])
MODES: dict[str, dict[str, bool]] = {"normal": {}, "respec": {"respec": True}, "shots": {"shots": True}}
KEPT, REDONE, UNDIRECTED, REJECTED = "a-kept", "b-redone", "c-undirected", "d-rejected"
IDS = [KEPT, REDONE, UNDIRECTED, REJECTED]
PLANTED: Files = {name: b"# planted-marker\n" for name in (
    ".git/config", ".git/hooks/pre-commit", "conftest.py", "pytest.py", "pyproject.toml", "pipeline/x.py",
    "pipeline/constants.py", "tests/test_queue_scripts.py", "queue/inbox/x-case.json")}
CAST = [member["id"] for member in json.loads(text(TOON))["cast"]]


def a_script(name: str, source: Path = TOON, **changes: Any) -> str:
    return json.dumps({**json.loads(text(source)), "id": name, **changes}, indent=2) + "\n"


def sprites(names: list[str]) -> list[str]:
    return [f"{IMAGES_DIR}/{name}/{cast}.jpg" for name in names for cast in CAST]


def a_chain(tmp_path: Path, mode: str = "normal", ids: list[str] | None = None, **settings: Any) -> Chain:
    """A run of `mode` over `ids`, up to key-check."""
    ids = ids or [KEPT, REDONE]
    old = {approved("sample-65s"): text(SAMPLE),
           approved("old-shots"): a_script("old-shots", shots={"version": 0})}
    main = {**old, "assets/fonts/font.ttf": "font", "queue/images/old-shots/rock.jpg": "old",
            "pipeline/constants.py": text(ROOT / "pipeline" / "constants.py")}
    batch = {approved(name): a_script(name) for name in ids}
    given: dict[str, Files] = {}
    if mode == "shots":
        main |= {**batch, **dict.fromkeys(sprites(ids), "sprite")}
        main[approved(ids[0])] = a_script(ids[0], shots=None)
    else:
        if mode == "respec":
            main |= {approved(name): a_script(name, PAINTED) for name in ids}
            main |= {f"{IMAGES_DIR}/{name}/1.jpg": "painting" for name in ids}
        given = {
            "weekly-scripts": {**{k: v.encode() for k, v in {**old, **batch}.items()},
                               "out/batch/pr_body.md": b"batch body\n"},
            "weekly-images": {**dict.fromkeys(sprites(ids), b"sprite"),
                              "out/paint/report.md": b"- paint flag marker\n"},
            "weekly-keys": {"report.md": b"- key flag marker\n"}}
    plan = {"batch": ids, "redo": [REDONE], **settings.pop("plan", {})}
    return Chain(tmp_path, main, given, MODES[mode], plan, **settings)


def committed(chain: Chain) -> Files:
    [files] = chain.pushed().values()
    return files


def scripts_in(chain: Chain, name: str) -> set[str]:
    return {Path(f).stem for f in chain.files(name) if f.endswith(".json") and "queue/approved" in f}


def no_pr(chain: Chain) -> bool:
    return not chain.pushed() and not chain.opened() and "failure" in chain.results.values()


@bash_and_git
@needs_jq
@pytest.mark.parametrize("mode", MODES)
def test_acceptance(tmp_path: Path, mode: str) -> None:
    """Of four scripts one passes, one passes after a redo, one gets no plan and one is rejected twice.
    Every artifact also holds planted code."""
    plan = {"direct": [UNDIRECTED], "redo": [REDONE, REJECTED], "final": [REJECTED]}
    chain = a_chain(tmp_path, mode, IDS, plan=plan, planted=PLANTED).run()
    assert chain.problems() == []
    assert set(chain.results.values()) <= {"success", "skipped"}, chain.results
    files = committed(chain)
    images = set() if mode == "shots" else set(sprites([KEPT, REDONE]))
    assert set(files) == {approved(KEPT), approved(REDONE), *images}
    for name, version in ((KEPT, 1), (REDONE, 2)):
        assert json.loads(files[approved(name)]) == json.loads(a_script(name, shots={"version": version}))
    assert UNDIRECTED not in scripts_in(chain, "weekly-directed") | scripts_in(chain, "weekly-judged")
    assert not {UNDIRECTED, REJECTED} & scripts_in(chain, "weekly-final")
    for job in [*SHOT_JOBS, "open-pr"]:
        for name in PLANTED:
            found = chain.checkout(job) / name
            assert not found.is_file() or "planted-marker" not in text(found), f"{name} reached {job}"
    before, _, section = chain.body().partition("## Shots\n")
    assert all(name in section for name in IDS) and "planted" not in chain.body()
    for marker in ("batch body", "paint flag marker", "key flag marker"):
        assert (marker in before) == (mode != "shots"), marker


@bash_and_git
@needs_jq
@pytest.mark.parametrize("mode", MODES)
def test_the_branch_cannot_clash(tmp_path: Path, mode: str) -> None:
    [branch] = a_chain(tmp_path, mode, [KEPT]).run().pushed()
    shape = {"normal": r"scripts/\d{4}-\d\d-\d\d", "respec": r"respec/.*"}
    for other, pattern in shape.items():
        assert bool(re.fullmatch(pattern, branch)) == (mode == other), branch


@bash_and_git
@needs_jq
@pytest.mark.parametrize("step", ["direct", "frames", "critic", "final_frames", "final"])
def test_one_script_failing_loses_only_itself(tmp_path: Path, step: str) -> None:
    """Each step fails on the redone script only."""
    chain = a_chain(tmp_path, plan={step: [REDONE]}).run()
    assert chain.problems() == []
    assert set(committed(chain)) == {approved(KEPT), *sprites([KEPT])}
    assert REDONE in chain.body().partition("## Shots\n")[2]


@bash_and_git
@needs_jq
@pytest.mark.parametrize("state", ["failure", "cancelled"])
def test_lost_final_frames_cost_only_the_redone_script(tmp_path: Path, state: str) -> None:
    chain = a_chain(tmp_path, forced={"frames-final": state}).run()
    assert chain.problems() == []
    assert set(committed(chain)) == {approved(KEPT), *sprites([KEPT])}


@bash_and_git
@needs_jq
@pytest.mark.parametrize(("mode", "step"), [
    *(("normal", step) for step in ("direct", "frames", "critic", "final_frames", "final")),
    ("shots", "direct"), ("shots", "final")])
def test_no_script_left_opens_no_pr_and_says_why(tmp_path: Path, mode: str, step: str) -> None:
    chain = a_chain(tmp_path, mode, [REDONE], plan={step: [REDONE]}).run()
    assert no_pr(chain)
    failed = "".join(log for job, log in chain.logs.items() if chain.results[job] == "failure")
    assert REDONE in failed, "the job that ends the run shows which script was left out"


@bash_and_git
@needs_jq
def test_nothing_to_direct_opens_no_pr(tmp_path: Path) -> None:
    chain = a_chain(tmp_path, "shots")
    chain.main = {name: body for name, body in chain.main.items() if KEPT not in name and REDONE not in name}
    chain.run()
    assert not chain.pushed() and not chain.opened() and chain.problems() == []


@bash_and_git
@needs_jq
def test_frames_draws_nothing_the_queue_check_refuses(tmp_path: Path) -> None:
    chain = a_chain(tmp_path, plan={"invalid": True}).run()
    assert no_pr(chain)
    assert any(call["args"][:2] == ["-m", "pytest"] for call in chain.calls())
    assert not any("pipeline.visuals.shots" in call["args"] for call in chain.calls())


def change(script: dict[str, Any], what: str) -> None:
    if what == "narration":
        script["scenes"][0]["narration"] += " Really."
    elif what == "visual data":
        script["scenes"][0]["visual"]["data"] = {"ground": "changed"}
    elif what == "cast":
        script["cast"][0]["prompt"] += " blue"
    elif what == "new field":
        script["extra"] = "x"
    else:
        script["title"] += " again"


def rewrite(name: str, what: str, script_id: str = KEPT) -> Callable[[Chain], None]:
    """Replaces artifact `name` by one where `script_id` is changed."""
    def hook(chain: Chain) -> None:
        files = chain.files(name)
        script = json.loads(files[approved(script_id)])
        change(script, what)
        chain.put(name, {**files, approved(script_id): json.dumps(script).encode()})
    return hook


def both(*hooks: Callable[[Chain], None]) -> Callable[[Chain], None]:
    def hook(chain: Chain) -> None:
        for one in hooks:
            one(chain)
    return hook


def in_final(edit: Callable[[Path], object]) -> Callable[[Chain], None]:
    """Edits weekly-final under its own id: the critic job itself went wrong."""
    return lambda chain: edit(chain.folder("weekly-final"))


def edited(what: str) -> Callable[[Path], object]:
    def edit(folder: Path) -> None:
        path = folder / approved(KEPT)
        script = json.loads(text(path))
        change(script, what)
        write(path, json.dumps(script))
    return edit


def linked(name: str) -> Callable[[Path], object]:
    def edit(folder: Path) -> None:
        (folder.parent / "elsewhere").write_text(text(folder / name), encoding="utf-8")
        (folder / name).unlink()
        (folder / name).symlink_to(folder.parent / "elsewhere")
    return edit


def report_of(folder: Path) -> str:
    [path] = (folder / "out" / "shots").glob("*.md")
    return path.relative_to(folder).as_posix()


FINAL_EDITS: dict[str, Callable[[Path], object]] = {
    **{what: edited(what) for what in ("narration", "title", "cast", "visual data", "new field")},
    "no validated copy": lambda f: write(f / approved("evil-case"), a_script("evil-case", shots={"v": 1})),
    "shots for a script of another run": lambda f: write(
        f / approved("old-plain"), a_script("old-plain", shots={"v": 1})),
    "new shots for a script that had some": lambda f: write(
        f / approved("old-shots"), a_script("old-shots", shots={"v": 1})),
    "invalid json": lambda f: write(f / approved(KEPT), "{not json\n"),
    "two documents": lambda f: write(f / approved(KEPT), text(f / approved(KEPT)) * 2),
    "empty script": lambda f: write(f / approved(KEPT), ""),
    "bad name": lambda f: write(f / "queue" / "approved" / "Bad_Case.json", "{}"),
    "linked script": linked(approved(KEPT)),
    "linked report": lambda f: linked(report_of(f))(f),
    "no report": lambda f: (f / report_of(f)).unlink(),
    "no scripts": lambda f: [path.unlink() for path in (f / "queue" / "approved").iterdir()],
}


@bash_and_git
@needs_jq
@pytest.mark.parametrize(("mode", "case"), [
    *(("normal", case) for case in FINAL_EDITS), ("respec", "narration"), ("respec", "cast"),
    ("respec", "no validated copy"), ("shots", "narration"), ("shots", "cast"), ("shots", "visual data"),
    ("shots", "no validated copy"), ("shots", "new shots for a script that had some")])
def test_open_pr_refuses_a_changed_final_set(tmp_path: Path, mode: str, case: str) -> None:
    """P2-4: only `shots` may differ from what validate checked."""
    chain = a_chain(tmp_path, mode, after={"critic-final": in_final(FINAL_EDITS[case])})
    if mode != "shots":
        chain.main[approved("old-plain")] = a_script("old-plain")
        chain.given["weekly-scripts"][approved("old-plain")] = a_script("old-plain").encode()
    chain.run()
    assert chain.results["critic-final"] == "success" and chain.results["open-pr"] == "failure"
    assert no_pr(chain)


@bash_and_git
@needs_jq
@pytest.mark.parametrize(("mode", "job", "hook"), [
    # Hostile code in a job that decodes images changes what the comparison compares with, so the two agree.
    ("normal", "critic-final", both(rewrite("weekly-scripts", "narration"), in_final(edited("narration")))),
    ("normal", "critic-final", rewrite("weekly-final", "narration")),
    ("normal", "critic-final", rewrite("weekly-scripts", "narration")),
    ("normal", "key-check", rewrite("weekly-scripts", "narration")),
    ("respec", "key-check", rewrite("weekly-scripts", "cast")),
    ("normal", "frames",
     both(rewrite("weekly-scripts", "narration"), rewrite("weekly-directed", "narration"))),
    ("normal", "frames-final", rewrite("weekly-judged", "narration")),
    ("shots", "frames", rewrite("weekly-directed", "narration")),
], ids=["scripts and final", "final", "scripts late", "scripts early", "respec", "scripts and directed", "judged",
        "shots"])
def test_a_replaced_script_artifact_stops_the_run(tmp_path: Path, mode: str, job: str,
                                                  hook: Callable[[Chain], None]) -> None:
    assert no_pr(a_chain(tmp_path, mode, after={job: hook}).run())


def swap_images(chain: Chain) -> None:
    chain.put("weekly-images", dict.fromkeys(chain.files("weekly-images"), b"\xff\xd8\xff other"))


@bash_and_git
@needs_jq
@pytest.mark.parametrize("job", ["key-check", "frames", "frames-final"])
def test_replaced_images_stop_the_run(tmp_path: Path, job: str) -> None:
    assert no_pr(a_chain(tmp_path, after={job: swap_images}).run())


@bash_and_git
@needs_jq
@pytest.mark.parametrize("replaced", [False, True])
def test_replaced_images_stop_a_repaint(tmp_path: Path, replaced: bool) -> None:
    chain = a_chain(tmp_path, "shots", [KEPT])
    chain.inputs = {"repaint": True}
    chain.given = {"repaint-list": {"targets.txt": f"{KEPT}/{CAST[0]}\n".encode()},
                   "weekly-images": {sprites([KEPT])[0]: b"\xff\xd8\xff new",
                                     "out/paint/report.md": b"- ok\n"},
                   "weekly-keys": {"report.md": b""}}
    chain.after = {"key-check": swap_images} if replaced else {}
    chain.run()
    assert no_pr(chain) if replaced else set(committed(chain)) == {sprites([KEPT])[0]}


@bash_and_git
@needs_jq
def test_shots_mode_reads_no_artifact_of_a_job_that_did_not_run(tmp_path: Path) -> None:
    """Paint, key-check and generate are skipped, so only hostile code can have made these."""
    planted = a_chain(tmp_path / "other").given
    planted["weekly-scripts"][approved("evil-case")] = a_script("evil-case").encode()
    chain = a_chain(tmp_path, "shots")
    chain.given = planted
    chain.run()
    assert set(committed(chain)) == {approved(KEPT), approved(REDONE)}
    assert "marker" not in chain.body() and "batch body" not in chain.body()


def copy_step(job: str) -> dict[str, Any]:
    """The step that `job` shares with validate, text for text."""
    shared = set(run_steps("validate")) & set(run_steps("open-pr"))
    [step] = [s for s in job_steps(workflow(), job) if s.get("run") in shared]
    return step


@pytest.mark.parametrize("job", SHOT_JOBS)
def test_every_shot_job_brings_scripts_in_with_the_shared_step(job: str) -> None:
    steps = job_steps(workflow(), job)
    code = next(i for i, s in enumerate(steps) if re.search(r"-m (pipeline|pytest)", str(s.get("run", ""))))
    assert steps.index(copy_step(job)) < code, "scripts come in before any pipeline code"


def copied(tmp_path: Path, main: dict[str, str], artifact: dict[str, str], inputs: dict[str, str]) -> bool:
    """Runs the copy step of `frames`. Whether it took the artifact, and then all of it."""
    for folder, files in (("repo", main), ("temp/artifact", artifact)):
        for name, body in files.items():
            write(tmp_path / folder / name, body)
    step = copy_step("frames")
    env = {k: re.sub(r"\$\{\{\s*inputs\.(\w+)\s*\}\}", lambda m: inputs.get(m.group(1), ""), str(v))
           for k, v in step["env"].items()}
    script = tmp_path / "copy.sh"
    script.write_text(step["run"], encoding="utf-8")
    base = {"PATH": os.environ["PATH"], "RUNNER_TEMP": str(tmp_path / "temp")}
    done = subprocess.run([BASH, "-e", str(script)], cwd=tmp_path / "repo", env={**base, **env},
                          capture_output=True, timeout=60)
    expected = {**main, **artifact} if done.returncode == 0 else main
    folder = tmp_path / "repo" / "queue" / "approved"
    found = {f"queue/approved/{p.name}": text(p) for p in folder.iterdir()}
    assert found == expected, "a refused script is not copied"
    return done.returncode == 0


ONE = approved("one-case")
PLAIN, NULL = a_script("one-case"), a_script("one-case", shots=None)
WITH = a_script("one-case", shots={"version": 1})
SHOTS, RESPEC, ALL = {"shots": "true"}, {"respec": "true"}, {"shots": "true", "respec": "true"}


def changed(what: str) -> str:
    script = json.loads(WITH)
    change(script, what)
    return json.dumps(script)


@bash_and_git
@needs_jq
@pytest.mark.parametrize(("main", "new", "inputs", "accepted"), [
    (PLAIN, WITH, SHOTS, True), (NULL, WITH, SHOTS, True), (NULL, WITH, ALL, True),
    (a_script("one-case", shots={"version": 0}), WITH, SHOTS, False),
    (a_script("one-case", cast=[]), a_script("one-case", cast=[], shots={"version": 1}), SHOTS, False),
    *((PLAIN, changed(what), SHOTS, False)
      for what in ("narration", "title", "cast", "visual data", "new field")),
    (PLAIN, "{not json\n", SHOTS, False), (PLAIN, WITH * 2, SHOTS, False), (PLAIN, "", SHOTS, False),
    (PLAIN, a_script("one-case", shots="text"), SHOTS, False), (PLAIN, NULL, SHOTS, False),
    (None, WITH, SHOTS, False), (PLAIN, PLAIN, SHOTS, False),
    (a_script("one-case", PAINTED), WITH, SHOTS, False), (a_script("one-case", PAINTED), WITH, ALL, False),
    (a_script("one-case", PAINTED), WITH, RESPEC, True), (a_script("one-case", PAINTED), PLAIN, RESPEC, True),
    (a_script("one-case", PAINTED), changed("narration"), RESPEC, False), (PLAIN, WITH, RESPEC, False),
    (PLAIN, WITH, {}, False), (PLAIN, WITH, {"shots": "false"}, False),
    (PLAIN, WITH, {"shots": "True"}, False),
    (None, WITH, {}, True),
])
def test_the_copy_rule(tmp_path: Path, main: str | None, new: str, inputs: dict[str, str],
                       accepted: bool) -> None:
    before = {approved("sample-65s"): text(SAMPLE), **({} if main is None else {ONE: main})}
    assert copied(tmp_path, before, {ONE: new}, inputs) is accepted


@pytest.mark.parametrize("job", ["frames", "frames-final"])
def test_a_hung_frames_job_ends_soon(job: str) -> None:
    """4 scripts of about 14 beats at under 5 s a frame are under 5 minutes."""
    assert int(workflow()["jobs"][job]["timeout-minutes"]) <= 15


def test_the_shot_jobs_exist() -> None:
    assert set(SHOT_JOBS) <= set(workflow()["jobs"])
    assert "critic-final" in rules.needs_of(workflow()["jobs"]["open-pr"])

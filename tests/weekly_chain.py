"""Runs the shot jobs of weekly_scripts.yml, direct to open-pr, one after the other in a scratch folder
(helper of tests/test_weekly_shots.py; no tests here).

Every job gets a fresh clone and temp folder. `run:` steps run under bash. Uploads and downloads follow the
pinned actions: an upload is rooted at the common folder of its search paths and leaves out hidden files and
empty folders, a replaced artifact gets a new id, a download by an old id fails, and one with an empty id
fetches every artifact of the run. The jobs before `direct` do not run: `Chain.given` holds what they
uploaded. `python` is tests/weekly_fake_python.py, `sudo apt-get install ... ffmpeg` only leaves a
marker, `gh` logs. Compare JSON in the shell with jq: `python -c` does not run here.
"""

import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from tests import workflow_rules as rules
from tests.test_weekly_hardening import BASH, FAKE_GH, HERMETIC, ROOT, git, write
from tests.test_weekly_workflow import TASK_JOBS, workflow

SHOT_JOBS = TASK_JOBS["p3h-workflow-a"]
FAKE = ROOT / "tests" / "weekly_fake_python.py"
FAKE_SUDO = '#!/bin/sh\ncase "$*" in *install*ffmpeg*) touch "$FFMPEG_MARK";; esac\n'
EXPRESSION = re.compile(r"\$\{\{\s*([^}]*?)\s*\}\}")
Files = dict[str, bytes]
Hook = Callable[["Chain"], None]


@dataclass
class Chain:
    """`plan` steers the fake python (its docstring). `forced` ends a job as failed or cancelled without
    running it. `after` maps a job to what hostile code does to the artifacts once that job ended.
    `planted` is added to every artifact."""

    tmp: Path
    main: dict[str, str]
    given: dict[str, Files]
    inputs: dict[str, bool] = field(default_factory=dict)
    plan: dict[str, Any] = field(default_factory=dict)
    forced: dict[str, str] = field(default_factory=dict)
    after: dict[str, Hook] = field(default_factory=dict)
    planted: Files = field(default_factory=dict)
    results: dict[str, str] = field(default_factory=dict)
    outputs: dict[str, dict[str, str]] = field(default_factory=dict)
    logs: dict[str, str] = field(default_factory=dict)
    latest: dict[str, int] = field(default_factory=dict)
    base: str = ""

    def put(self, name: str, files: Files) -> str:
        """A new artifact, in place of the one with this name. Returns its id."""
        number = 1 + len(list((self.tmp / "store").glob("*")))
        for path, data in {**files, **self.planted}.items():
            target = self.tmp / "store" / str(number) / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        self.latest[name] = number
        return str(number)

    def folder(self, name: str) -> Path:
        return self.tmp / "store" / str(self.latest[name])

    def files(self, name: str) -> Files:
        root = self.folder(name)
        return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}

    def checkout(self, job: str) -> Path:
        return self.tmp / job / "repo"

    def calls(self) -> list[dict[str, Any]]:
        log = self.tmp / "python.jsonl"
        lines = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
        return [json.loads(line) for line in lines]

    def problems(self) -> list[str]:
        return [f"{call['job']}: {problem}" for call in self.calls() for problem in call["problems"]]

    def opened(self) -> bool:
        return (self.tmp / "gh.log").exists()

    def body(self) -> str:
        log = (self.tmp / "gh.log").read_text(encoding="utf-8").splitlines()
        [line] = [x for x in log if "pr create" in x]
        return Path(line.split("--body-file ", 1)[1].split()[0]).read_text(encoding="utf-8")

    def pushed(self) -> dict[str, Files]:
        """branch -> the files it adds or changes; a deleted file is empty."""
        remote = self.tmp / "remote.git"
        branches = git(remote, "for-each-ref", "--format=%(refname:short)", "refs/heads").split()
        found: dict[str, Files] = {}
        for branch in set(branches) - {"main"}:
            names = git(remote, "diff", "--name-only", "-z", self.base, branch).split("\0")
            found[branch] = {}
            for name in filter(None, names):
                kept = git(remote, "ls-tree", "--name-only", branch, name).strip()
                shown = ["git", "show", f"{branch}:{name}"]
                found[branch][name] = subprocess.run(shown, cwd=remote, check=True, capture_output=True,
                                                     timeout=60).stdout if kept else b""
        return found

    def run(self) -> "Chain":
        origin = self.tmp / "origin"
        git(self.tmp, "init", "-q", "--bare", "-b", "main", str(self.tmp / "remote.git"))
        git(self.tmp, "init", "-q", "-b", "main", str(origin))
        shutil.copy(ROOT / ".gitignore", origin / ".gitignore")
        for name, text in self.main.items():
            write(origin / name, text)
        git(origin, "add", "-A")
        git(origin, "commit", "-q", "-m", "base")
        git(origin, "push", "-q", str(self.tmp / "remote.git"), "main")
        self.base = git(origin, "rev-parse", "HEAD").strip()
        real = f'exec "{sys.executable}" -I "{FAKE}" "$@"\n'
        for name, text in (("gh", FAKE_GH), ("sudo", FAKE_SUDO), ("python", f"#!/bin/sh\n{real}"),
                           ("python3", f"#!/bin/sh\n{real}")):
            write(self.tmp / "bin" / name, text)
            (self.tmp / "bin" / name).chmod(0o755)
        for name, files in self.given.items():
            self.put(name, files)
        jobs = workflow()["jobs"]
        above: dict[str, set[str]] = {}
        while len(self.results) < len(jobs):
            for job_id, job in jobs.items():
                direct = rules.needs_of(job)
                if job_id in self.results or not set(direct) <= set(self.results):
                    continue
                above[job_id] = set(direct).union(*(above[n] for n in direct))
                runs = self._condition(job.get("if"), direct, [self.results[n] for n in above[job_id]])
                self.results[job_id] = self._end(job_id, job) if runs else "skipped"
                self.after.get(job_id, lambda chain: None)(self)
        return self

    def _end(self, job_id: str, job: dict[str, Any]) -> str:
        if job_id in self.forced:
            return self.forced[job_id]
        if job_id in SHOT_JOBS or job_id == "open-pr":
            return self._execute(job_id, job)
        uploads = {s.get("id"): s["with"]["name"] for s in rules.uploads(workflow(), job_id)}
        for name, value in (job.get("outputs") or {}).items():
            ref = rules.OUTPUT_REF.fullmatch(str(value))
            made = uploads.get(ref.group(2)) if ref else None
            self.outputs.setdefault(job_id, {})[name] = str(self.latest.get(str(made), "true"))
        return "success"

    def _condition(self, text: object, needs: list[str], above: list[str]) -> bool:
        """rules.condition with the real job outputs: each is put in as the string it holds."""
        source = None if text is None else rules.expression(text)
        if source:
            source = re.sub(r"\bneeds\.([\w-]+)\.outputs\.([\w-]+)",
                            lambda m: f"'{self.outputs.get(m.group(1), {}).get(m.group(2), '')}'", source)
        switches = {"respec": False, "repaint": False, "shots": False, **self.inputs}
        return rules.condition(source, {n: self.results[n] for n in needs}, switches, above)

    def _value(self, text: object, job_id: str, steps: dict[str, dict[str, str]]) -> str:
        def one(match: re.Match[str]) -> str:
            context, *rest = match.group(1).split(".")
            needed = context == "needs" and rest[0] in rules.needs_of(workflow()["jobs"][job_id])
            if match.group(1) == "runner.temp":
                return str(self.tmp / job_id / "temp")
            if context == "inputs":
                return str(self.inputs[rest[0]]).lower() if rest[0] in self.inputs else ""
            if needed and rest[1:] == ["result"]:
                return self.results[rest[0]]
            if needed and rest[1] == "outputs":
                return self.outputs.get(rest[0], {}).get(rest[2], "")
            if context == "steps":
                return steps.get(rest[0], {}).get(rest[2], "")
            return "dummy" if context in ("secrets", "github") else ""
        return EXPRESSION.sub(one, str(text))

    def _execute(self, job_id: str, job: dict[str, Any]) -> str:
        temp, repo = self.tmp / job_id / "temp", self.checkout(job_id)
        temp.mkdir(parents=True)
        git(self.tmp, "clone", "-q", str(self.tmp / "remote.git"), str(repo))
        steps: dict[str, dict[str, str]] = {}
        state, log = "success", ""
        for number, step in enumerate(job["steps"]):
            if not self._condition(step.get("if"), rules.needs_of(job), [state]):
                continue
            action = str(step.get("uses", "")).split("@")[0]
            given = {k: self._value(v, job_id, steps) for k, v in (step.get("with") or {}).items()}
            done, text, out = True, "", {}
            if "run" in step:
                assert "working-directory" not in step and "shell" not in step, "not modelled here"
                env = {k: self._value(v, job_id, steps)
                       for k, v in {**(job.get("env") or {}), **(step.get("env") or {})}.items()}
                done, text, out = self._shell(job_id, number, str(step["run"]), env)
            elif action == "actions/upload-artifact":
                done, text, out = self._upload(repo, given)
            elif action == "actions/download-artifact":
                done, text = self._download(given)
            if step.get("id"):
                steps[step["id"]] = out
            log += text
            if not done and not step.get("continue-on-error"):
                state = "failure"
        named = (job.get("outputs") or {}).items()
        self.outputs[job_id] = {k: self._value(v, job_id, steps) for k, v in named}
        self.logs[job_id] = log
        return state

    def _shell(self, job_id: str, number: int, run: str, given: dict[str, str]
               ) -> tuple[bool, str, dict[str, str]]:
        folder = self.tmp / job_id
        script, output = folder / f"step{number}.sh", folder / f"output{number}"
        script.write_text(run, encoding="utf-8")
        output.write_text("", encoding="utf-8")
        write(self.tmp / "plan.json", json.dumps(self.plan))
        env = {**os.environ, **HERMETIC, "PATH": f"{self.tmp / 'bin'}{os.pathsep}{os.environ['PATH']}",
               "RUNNER_TEMP": str(folder / "temp"), "GITHUB_OUTPUT": str(output), "GITHUB_RUN_ID": "77",
               "GITHUB_WORKSPACE": str(folder / "repo"), "GITHUB_STEP_SUMMARY": str(folder / "summary"),
               "GH_LOG": str(self.tmp / "gh.log"), "FAKE_LOG": str(self.tmp / "python.jsonl"),
               "FAKE_PLAN": str(self.tmp / "plan.json"), "FAKE_JOB": job_id,
               "FFMPEG_MARK": str(folder / "ffmpeg"), **given}
        done = subprocess.run([BASH, "-e", str(script)], cwd=folder / "repo", env=env, text=True, timeout=120,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        lines = output.read_text(encoding="utf-8").splitlines()
        return done.returncode == 0, done.stdout, dict(line.split("=", 1) for line in lines if "=" in line)

    def _upload(self, repo: Path, given: dict[str, str]) -> tuple[bool, str, dict[str, str]]:
        paths = [repo / line.strip() for line in given["path"].splitlines() if line.strip()]
        assert not re.search(r"[*?!\[]", given["path"]), "patterns are not modelled here"
        one = paths[0] if paths[0].is_dir() or not paths[0].suffix else paths[0].parent
        root = Path(os.path.commonpath(paths)) if len(paths) > 1 else one
        found = [f for p in paths for f in ([p] if p.is_file() else p.rglob("*")) if f.is_file()]
        names = {f.relative_to(root).as_posix(): f.read_bytes() for f in found}
        names = {n: data for n, data in names.items() if not re.search(r"(^|/)\.", n)}
        if not names:
            return given.get("if-no-files-found") != "error", f"no files for {given['name']}\n", {}
        if given["name"] in self.latest:
            return False, f"{given['name']} exists already\n", {}
        return True, "", {"artifact-id": self.put(given["name"], names)}

    def _download(self, given: dict[str, str]) -> tuple[bool, str]:
        target = Path(given["path"])
        if given.get("name"):
            wanted = [self.latest[given["name"]]] if given["name"] in self.latest else []
        elif given.get("artifact-ids"):
            ids = [re.match(r"\s*(\d+)", part) for part in given["artifact-ids"].split(",")]
            asked = {int(m.group(1)) for m in ids if m}  # the action reads each part with parseInt
            wanted = [n for n in self.latest.values() if n in asked]
        else:
            wanted = list(self.latest.values())
        if not wanted:
            return False, f"artifact not found: {given}\n"
        for number in wanted:
            name = next(n for n, i in self.latest.items() if i == number)
            shutil.copytree(self.tmp / "store" / str(number), target if len(wanted) == 1 else target / name,
                            symlinks=True, dirs_exist_ok=True)
        return True, ""

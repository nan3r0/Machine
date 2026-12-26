"""Shared structure checks for GitHub Actions workflow files (spec.md section 5)."""

import re
from pathlib import Path
from typing import Any

import yaml

WORKFLOWS = Path(__file__).resolve().parent.parent / ".github" / "workflows"
PINNED = re.compile(r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$")


def load(name: str, directory: Path = WORKFLOWS) -> dict[str, Any]:
    data: dict[str, Any] = yaml.safe_load((directory / name).read_text(encoding="utf-8"))
    # PyYAML reads the bare key `on` as the boolean True.
    if True in data:
        data["on"] = data.pop(True)
    return data


def steps(workflow: dict[str, Any]) -> list[dict[str, Any]]:
    return [step for job in workflow["jobs"].values() for step in job.get("steps", [])]


def run_text(workflow: dict[str, Any]) -> str:
    return "\n".join(str(step.get("run", "")) for step in steps(workflow))


READ_ONLY = {"contents": "read"}
# The only exceptions to the rules below, keyed by (workflow file, job id). Locked: widening one
# is an Architect decision. A secret never goes to a job that can write (test_workflow_safety.py).
WRITE_JOBS: dict[tuple[str, str], dict[str, str]] = {
    ("weekly_scripts.yml", "open-pr"): {"contents": "write", "pull-requests": "write"},
    ("daily_publish.yml", "claim"): {"contents": "write"},
    ("daily_publish.yml", "record"): {"contents": "write"},
}
SECRET_JOBS: dict[tuple[str, str], set[str]] = {
    ("weekly_scripts.yml", "generate"): {"GEMINI_API_KEY"},
    ("weekly_scripts.yml", "paint"): {"CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID"},  # p3c, G4 (a)
    # p3h-workflow-a: director and critic; the frames jobs that decode sprites hold no secret
    ("weekly_scripts.yml", "direct"): {"GEMINI_API_KEY"},
    ("weekly_scripts.yml", "critic"): {"GEMINI_API_KEY"},
    ("weekly_scripts.yml", "critic-final"): {"GEMINI_API_KEY"},
    ("daily_publish.yml", "upload"): {"YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"},
    # p3h-spike-director: dispatch-only probe, read token, key in one step (retired with the spike)
    ("spike_director.yml", "probe"): {"GEMINI_API_KEY"},
}
# Owner decision O1 option (b): the YouTube secrets are environment secrets behind a main-only
# deployment rule. The job must name exactly this environment (a plain string), and no other job
# may name one.
ENVIRONMENT_JOBS: dict[tuple[str, str], str] = {
    ("daily_publish.yml", "upload"): "youtube",
}
# Expressions are case-insensitive. A bare `secrets` (toJSON(secrets), secrets['X'], `secrets:
# inherit`) has no name group, so it never matches an allowlist entry.
SECRET_REF = re.compile(r"\bsecrets\b(?:\s*\.\s*([A-Za-z_]\w*))?", re.IGNORECASE)
TOKEN_REF = re.compile(r"\bgithub\s*(?:\.\s*token\b|\[\s*['\"]token)", re.IGNORECASE)


def workflow_files(directory: Path = WORKFLOWS) -> list[Path]:
    """Every file GitHub would run from `directory`; both extensions count."""
    return sorted([*directory.glob("*.yml"), *directory.glob("*.yaml")])


def strings(node: Any) -> list[str]:
    """Every key and string value in a parsed YAML tree."""
    if isinstance(node, dict):
        return [s for key, value in node.items() for s in strings(key) + strings(value)]
    if isinstance(node, list):
        return [s for item in node for s in strings(item)]
    return [node] if isinstance(node, str) else []


def reference_problems(where: str, node: Any, secrets: set[str], token: bool) -> list[str]:
    found = []
    for text in strings(node):
        for match in SECRET_REF.finditer(text):
            if (match.group(1) or "").upper() not in secrets:
                found.append(f"{where}: secret reference '{match.group(0)}' is not allowlisted")
        if not token and TOKEN_REF.search(text):
            found.append(f"{where}: github.token is allowed only in an allowlisted write job")
    return found


def job_problems(name: str, job_id: str, job: dict[str, Any]) -> list[str]:
    where, key = f"{name} {job_id}", (name, job_id)
    found = []
    permissions = job.get("permissions", READ_ONLY)
    if permissions not in (READ_ONLY, WRITE_JOBS.get(key, READ_ONLY)):
        found.append(f"{where}: permissions {permissions} are not allowlisted for this job")
    environment, expected = job.get("environment"), ENVIRONMENT_JOBS.get(key)
    if environment != expected:
        found.append(f"{where}: environment {environment!r} must be {expected!r}")
    job_steps = job.get("steps", [])
    for uses in [job.get("uses")] + [step.get("uses") for step in job_steps]:
        if uses and not str(uses).startswith("./") and not PINNED.match(str(uses)):
            found.append(f"{where}: {uses} is not pinned to a full commit SHA")
    for step in job_steps:
        if "${{" in str(step.get("run", "")):
            found.append(f"{where}: expression inside run: {step.get('name')}")
        found += reference_problems(f"{where} run", step.get("run", ""), set(), key in WRITE_JOBS)
        checkout = str(step.get("uses", "")).startswith("actions/checkout@")
        persists = (step.get("with") or {}).get("persist-credentials") is not False
        if checkout and persists and key not in WRITE_JOBS:
            found.append(f"{where}: checkout must set persist-credentials: false")
    secrets = {s.upper() for s in SECRET_JOBS.get(key, set())}
    return found + reference_problems(where, job, secrets, key in WRITE_JOBS)


def safety_problems(workflow: dict[str, Any], name: str) -> list[str]:
    """Read-only token at workflow level, job permissions, secrets and environment only as
    allowlisted for (name, job id), no pull_request_target, third-party actions and reusable
    workflows pinned to a commit SHA, no `${{ }}` inside `run:` (pass values through `env:`), and
    checkouts that keep no credentials except in an allowlisted write job."""
    found = []
    if workflow.get("permissions") != READ_ONLY:
        found.append(f"{name}: workflow permissions must be exactly contents: read")
    if "pull_request_target" in (workflow.get("on") or {}):
        found.append(f"{name}: pull_request_target is not allowed")
    top = {key: value for key, value in workflow.items() if key != "jobs"}
    found += reference_problems(f"{name} workflow", top, set(), False)
    for job_id, job in workflow["jobs"].items():
        found += job_problems(name, job_id, job)
    return found


def directory_problems(directory: Path = WORKFLOWS) -> list[str]:
    files = workflow_files(directory)
    if not files:
        return [f"{directory}: no workflow files found"]
    return [p for path in files for p in safety_problems(load(path.name, directory), path.name)]


def assert_safe(workflow: dict[str, Any], name: str = "") -> None:
    """safety_problems as an assertion. Without `name` no allowlist entry applies."""
    found = safety_problems(workflow, name)
    assert not found, "\n".join(found)


CONDITION_TOKEN = re.compile(r"\s*(&&|\|\||==|!=|!|\(|\)|'[^']*'|[A-Za-z_][\w.-]*(?:\(\))?)")
STATUS_FUNCTIONS = ("success()", "failure()", "cancelled()", "always()")


def _number(value: object) -> float:
    """GitHub compares values of different types as numbers; text that is no number equals nothing."""
    try:
        return float(value or 0)  # type: ignore[arg-type]
    except ValueError:
        return float("nan")


class Output(str):
    """A job output in a condition. It may only be compared with 'true' or '', the values tried."""


def expression(text: object) -> str:
    """The expression of an `if:`. GitHub turns `${{ }}` with anything around it, even the newline that
    `if: |` leaves, into text that always counts as true, so that raises ValueError."""
    source = str(text)
    wrapped = source.startswith("${{") and source.endswith("}}") and source.count("${{") == 1
    if source != source.strip() or ("${{" in source and not wrapped):
        raise ValueError(f"text around the condition makes it always true: {source!r}")
    return source.removeprefix("${{").removesuffix("}}").strip() if wrapped else source


def condition(text: object, needs: dict[str, str], inputs: dict[str, bool], above: list[str],
              output: str = "true") -> bool:
    """Whether a job (or step) with this `if:` runs in a run nobody cancelled. `needs` maps each job it
    names in `needs` to its result, `above` lists the results of every job it depends on, directly or
    not. Every output of a job that ran reads as `output`, of a skipped job as ''. Raises ValueError on
    syntax outside && || ! == != ( ) and strings."""
    source = "success()" if text is None else expression(text)
    tokens: list[str] = []
    while source:
        match = CONDITION_TOKEN.match(source)
        if not match:
            raise ValueError(f"cannot read the condition at: {source}")
        tokens.append(match.group(1))
        source = source[match.end():]
    if not set(tokens) & set(STATUS_FUNCTIONS):
        tokens = ["success()", "&&", "(", *tokens, ")"]
    values: dict[str, object] = {
        "success()": all(state == "success" for state in above), "failure()": "failure" in above,
        "cancelled()": False, "always()": True, "true": True, "false": False}

    def take(expected: str = "") -> str:
        if not tokens or (expected and tokens[0] != expected):
            raise ValueError(f"cannot read the condition: {text}")
        return tokens.pop(0)

    def primary() -> object:
        token = take()
        if token == "!":
            return not primary()
        if token == "(":
            inner = either()
            take(")")
            return inner
        if token.startswith("'"):
            return token[1:-1]
        context, _, rest = token.partition(".")
        if context == "inputs" and rest:
            return inputs.get(rest)
        if context == "needs" and rest.endswith(".result"):
            return needs.get(rest.removesuffix(".result"), "")
        if context == "needs" and ".outputs." in rest:
            state = needs.get(rest.split(".", 1)[0], "")
            return Output(output if state not in ("", "skipped") else "")
        if token not in values:
            raise ValueError(f"unknown value in a condition: {token}")
        return values[token]

    def compared() -> object:
        left = primary()
        while tokens and tokens[0] in ("==", "!="):
            operator, right = take(), primary()
            for one, other in ((left, right), (right, left)):
                if isinstance(one, Output) and other not in ("true", ""):
                    raise ValueError(f"compare a job output with 'true' or '' only: {text}")
            if isinstance(left, str) and isinstance(right, str):
                same = left.lower() == right.lower()
            else:
                same = _number(left) == _number(right)
            left = same == (operator == "==")
        return left

    def both() -> object:
        left = compared()
        while tokens and tokens[0] == "&&":
            take()
            right = compared()
            left = left and right
        return left

    def either() -> object:
        left = both()
        while tokens and tokens[0] == "||":
            take()
            right = both()
            left = left or right
        return left

    answer = either()
    if tokens:
        raise ValueError(f"cannot read the condition: {text}")
    return bool(answer)


OUTPUT_REF = re.compile(r"\$\{\{\s*(needs|steps)\.([\w-]+)\.outputs\.([\w-]+)\s*\}\}")


def uploads(workflow: dict[str, Any], job_id: str) -> list[dict[str, Any]]:
    return [s for s in workflow["jobs"][job_id].get("steps", [])
            if str(s.get("uses", "")).startswith("actions/upload-artifact@")]


def downloaded(workflow: dict[str, Any], job_id: str, step: dict[str, Any]) -> tuple[str, str]:
    """(job that uploads it, artifact name) for a download step of `job_id`, by `name` or by an
    `artifact-ids` that is one `${{ needs.<job>.outputs.<output> }}` holding an upload step's artifact-id.
    Raises ValueError for anything else: with an empty id the action downloads every artifact of the run."""
    given = step.get("with") or {}
    if ("name" in given) == ("artifact-ids" in given):
        raise ValueError(f"{job_id}: a download needs a name or an artifact id, not both: {given}")
    if "name" in given:
        name = str(given["name"])
        makers = [j for j in workflow["jobs"] for s in uploads(workflow, j) if s["with"]["name"] == name]
        return (makers or [""])[0], name
    ref = OUTPUT_REF.fullmatch(str(given["artifact-ids"]))
    if not ref or ref.group(1) != "needs" or ref.group(2) not in needs_of(workflow["jobs"][job_id]):
        raise ValueError(f"{job_id}: not an output of a needed job: {given['artifact-ids']!r}")
    maker = ref.group(2)
    output = OUTPUT_REF.fullmatch(str((workflow["jobs"][maker].get("outputs") or {}).get(ref.group(3))))
    for upload in uploads(workflow, maker):
        if output and output.groups() == ("steps", upload.get("id"), "artifact-id"):
            return maker, str(upload["with"]["name"])
    raise ValueError(f"{job_id}: {maker}.{ref.group(3)} is not the artifact-id of an upload in {maker}")


def needs_of(job: dict[str, Any]) -> list[str]:
    value = job.get("needs", [])
    return [value] if isinstance(value, str) else list(value)


def job_results(workflow: dict[str, Any], inputs: dict[str, bool], forced: dict[str, str] | None = None,
                output: str = "true") -> dict[str, str]:
    """Each job's result in a run with these dispatch inputs. A job whose `if:` holds succeeds, or ends
    as `forced` says ("failure", "cancelled" for a timeout, "skipped"); the others are skipped. Without
    a status function in the `if:`, every job it depends on, directly or not, must have succeeded."""
    jobs = workflow["jobs"]
    done: dict[str, str] = {}
    above: dict[str, set[str]] = {}
    while len(done) < len(jobs):
        ready = [j for j in jobs if j not in done and set(needs_of(jobs[j])) <= set(done)]
        assert ready, "the jobs' needs form a cycle or name an unknown job"
        for job_id in ready:
            direct = needs_of(jobs[job_id])
            above[job_id] = set(direct).union(*(above[n] for n in direct))
            runs = condition(jobs[job_id].get("if"), {n: done[n] for n in direct}, inputs,
                             [done[n] for n in above[job_id]], output)
            done[job_id] = (forced or {}).get(job_id, "success") if runs else "skipped"
    return done


TORCH_INDEX = "--index-url https://download.pytorch.org/whl/cpu"
# The heavy set as a plain pin list, or as the hashed lock the render paths install (p4b-render-lock).
HEAVY_INSTALLS = ("-r requirements-heavy.txt", "-r requirements-render.txt")


def assert_torch_from_cpu_index_first(run: str) -> None:
    """In one `run:` text, torch is installed from the PyTorch CPU index alone, without its
    dependencies, before the heavy requirements. Those, torch's pinned dependencies included, then
    resolve from PyPI only (no extra index, no dependency confusion)."""
    assert "--extra-index-url" not in run
    installs = [line for line in run.replace("\\\n", " ").splitlines() if "pip install" in line]
    torch = [i for i, line in enumerate(installs) if "--no-deps" in line and TORCH_INDEX in line]
    heavy = [i for i, line in enumerate(installs) if any(r in line for r in HEAVY_INSTALLS)]
    assert torch and heavy, "torch and the heavy requirements are installed"
    assert torch[0] < heavy[0]
    assert "--index-url" not in installs[heavy[0]], "the heavy requirements come from PyPI only"


def model_cache_keys(workflow: dict[str, Any]) -> list[str]:
    caches = [s for s in steps(workflow) if str(s.get("uses", "")).startswith("actions/cache@")]
    return [str(s["with"]["key"]) for s in caches]


def assert_model_cache_tracks_pins(workflow: dict[str, Any]) -> None:
    """The model cache key changes whenever the heavy pins or the weight revision change."""
    keys = model_cache_keys(workflow)
    assert keys, "model weights must be cached"
    assert any("requirements-heavy.txt" in k and "pipeline/constants.py" in k for k in keys)

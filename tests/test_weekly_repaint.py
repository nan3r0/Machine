"""Workflow A's repaint mode in the shell (task p3h-repaint): what key-check keys and what open-pr, which
holds the write token, commits. The rules on jobs, secrets and conditions are in tests/test_weekly_modes.py.

A repaint run has no weekly-scripts artifact, only the new sprites, the paint report and the list. Contract:
- paint paints from the downloaded list, with main's scripts, and leaves none of main's images for the upload.
- key-check gives the preflight every script with a listed sprite, and for each of them its whole cast: the
  new sprite where the run painted one, main's file otherwise. Keying nothing would read as "all clean".
- open-pr commits only `queue/images/<script id>/<cast id>.jpg` where main's copy of that script has that
  cast id, a JPEG of at most FLUX_IMAGE_MAX_BYTES. Anything else under queue/images in the artifact
  fails the job before a push. No script is committed, whatever the artifacts hold.
- repaint-list decodes images before paint runs, so hostile code there could upload its own weekly-images and
  weekly-keys first and make the real uploads fail. So open-pr commits nothing unless paint succeeded (it
  does after a quota stop), and says the key check did not finish unless it succeeded, whatever report
  file is there. Either through a job or step `if:`, or through `needs.<job>.result` in a step's env.
- The reports went through jobs that decode images, so the PR body shows them as indented code, each cut at
  PAINT_REPORT_MAX_CHARS.
- Repaint mode is on only when the input is exactly `true`, and it wins over respec.
Shell tests need bash, git and jq (Linux CI).
"""

import json
import os
import re
from pathlib import Path

import pytest

from pipeline.constants import FLUX_IMAGE_MAX_BYTES, IMAGES_DIR, PAINT_REPORT_MAX_CHARS
from tests.test_weekly_hardening import ROOT, bash_and_git, pushed, run_job, write
from tests.test_weekly_images import images_of, pr_body
from tests.test_weekly_keys import keys_of
from tests.test_weekly_respec import DEMOS, SAMPLE, TOON, approved, checkout, needs_jq, sprites, text
from tests.test_weekly_workflow import uses, workflow

REPAINT = {"repaint": "true"}
FIRST, SECOND = (sprites(name) for name in DEMOS)
NEW_JPEG = b"\xff\xd8\xff new"
PAINTED = [FIRST[0], SECOND[1]]


def paint_file(path: Path) -> None:
    """A stand-in for a new sprite: it starts like a JPEG, in case the job checks that."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(NEW_JPEG)


def main_files() -> dict[str, str]:
    """Two scripts with a cast and all their sprites, a numbered painting, one script with no cast, and
    the constants, which a job may read its limits from."""
    return {"pipeline/constants.py": text(ROOT / "pipeline" / "constants.py"),
            approved("sample-65s"): text(SAMPLE), **{approved(name): text(TOON) for name in DEMOS},
            **{f"{IMAGES_DIR}/{name}": f"old {name}" for name in [*FIRST, *SECOND, f"{DEMOS[1]}/1.jpg"]}}


def repaint_run(tmp_path: Path, *names: str) -> tuple[Path, Path, str]:
    """A clone of main and the downloads of a repaint run that painted `names`."""
    for name in names:
        paint_file(images_of(tmp_path) / IMAGES_DIR / name)
    write(images_of(tmp_path) / "out" / "paint" / "report.md", "- paint flag marker\n")
    return checkout(tmp_path, main_files(), None)


@bash_and_git
@needs_jq
@pytest.mark.parametrize("inputs", [REPAINT, {"repaint": "true", "respec": "true"}])
def test_acceptance(tmp_path: Path, inputs: dict[str, str]) -> None:
    """The new sprites, and nothing else, reach a branch of their own with the paint report."""
    repo, remote, base = repaint_run(tmp_path, *PAINTED)
    assert run_job(tmp_path, repo, inputs=inputs) == 0
    [(branch, files)] = pushed(remote, base).items()
    assert not re.fullmatch(r"refs/heads/(scripts/\d{4}-\d\d-\d\d|respec/.*)", branch), "it can clash"
    assert files == {f"{IMAGES_DIR}/{name}" for name in PAINTED}
    assert "paint flag marker" in pr_body(tmp_path)


@bash_and_git
@needs_jq
@pytest.mark.parametrize("name", [
    f"{DEMOS[0]}/kraken.jpg", "other-case/rock.jpg", "sample-65s/rock.jpg", f"{DEMOS[1]}/1.jpg",
    f"{DEMOS[0]}/2.jpg", f"{DEMOS[0]}/Rock.jpg", f"{DEMOS[0]}/rock.png", f"{DEMOS[0]}/rock.jpg.sh",
    f"{DEMOS[0]}/.rock.jpg", f"{DEMOS[0]}/sub/rock.jpg", f"{DEMOS[0]}/ro ck.jpg", "Bad_Case/rock.jpg",
    "rock.jpg",
])
def test_open_pr_refuses_an_unexpected_file(tmp_path: Path, name: str) -> None:
    repo, remote, base = repaint_run(tmp_path, *PAINTED, name)
    assert run_job(tmp_path, repo, inputs=REPAINT) != 0
    assert pushed(remote, base) == {}


@bash_and_git
@needs_jq
@pytest.mark.parametrize("kind", ["symlink", "linked folder", "directory", "fifo"])
def test_open_pr_refuses_a_non_regular_file(tmp_path: Path, kind: str) -> None:
    repo, remote, base = repaint_run(tmp_path, FIRST[0])
    odd = images_of(tmp_path) / IMAGES_DIR / SECOND[1]
    if kind == "linked folder":
        paint_file(tmp_path / "elsewhere" / odd.name)
        odd.parent.symlink_to(tmp_path / "elsewhere")
    else:
        odd.parent.mkdir()
        if kind == "symlink":
            odd.symlink_to(repo / ".git" / "config")
        elif kind == "directory":
            write(odd / "inner.jpg")
        else:
            os.mkfifo(odd)
    assert run_job(tmp_path, repo, inputs=REPAINT) != 0
    assert pushed(remote, base) == {}


@bash_and_git
@needs_jq
@pytest.mark.parametrize("state", ["failure", "cancelled"])
def test_nothing_is_committed_unless_paint_succeeded(tmp_path: Path, state: str) -> None:
    repo, remote, base = repaint_run(tmp_path, *PAINTED)
    write(keys_of(tmp_path), "")
    run_job(tmp_path, repo, inputs=REPAINT, forced={"paint": state})
    assert pushed(remote, base) == {} and not (tmp_path / "gh.log").exists()


@bash_and_git
@needs_jq
@pytest.mark.parametrize("state", ["failure", "cancelled"])
@pytest.mark.parametrize("report", [None, "", "- planted\n"])
def test_an_unfinished_key_check_is_always_reported(tmp_path: Path, state: str, report: str | None) -> None:
    repo, remote, base = repaint_run(tmp_path, *PAINTED)
    if report is not None:
        write(keys_of(tmp_path), report)
    assert run_job(tmp_path, repo, inputs=REPAINT, forced={"key-check": state}) == 0
    assert len(pushed(remote, base)) == 1
    keys = pr_body(tmp_path).split("## Sprite keys", 1)
    assert len(keys) == 2 and re.search("did not finish|unfinished", keys[1])
    assert "planted" not in keys[1]


@bash_and_git
@needs_jq
@pytest.mark.parametrize("report", ["", f"- {DEMOS[0]}: rejected, sprite rock: border\n"])
def test_a_finished_key_check_is_reported_as_it_is(tmp_path: Path, report: str) -> None:
    """One of the listed sprites was painted before the quota stop: the PR still opens."""
    repo, remote, base = repaint_run(tmp_path, FIRST[0])
    write(keys_of(tmp_path), report)
    assert run_job(tmp_path, repo, inputs=REPAINT) == 0
    assert list(pushed(remote, base).values()) == [{f"{IMAGES_DIR}/{FIRST[0]}"}]
    body = pr_body(tmp_path)
    assert report in body and not re.search("did not finish|unfinished", body)


@bash_and_git
@needs_jq
@pytest.mark.parametrize(("data", "accepted"), [
    (NEW_JPEG.ljust(FLUX_IMAGE_MAX_BYTES, b"x"), True),
    (NEW_JPEG.ljust(FLUX_IMAGE_MAX_BYTES + 1, b"x"), False),
    (b"\x89PNG\r\n\x1a\n", False), (b"", False),
], ids=["at the limit", "over the limit", "png", "empty"])
def test_open_pr_takes_only_a_jpeg_within_the_limit(tmp_path: Path, data: bytes, accepted: bool) -> None:
    repo, remote, base = repaint_run(tmp_path, FIRST[0])
    (images_of(tmp_path) / IMAGES_DIR / FIRST[0]).write_bytes(data)
    assert (run_job(tmp_path, repo, inputs=REPAINT) == 0) is accepted
    assert len(pushed(remote, base)) == accepted


def report_paths(tmp_path: Path) -> list[Path]:
    return [images_of(tmp_path) / "out" / "paint" / "report.md", keys_of(tmp_path)]


@bash_and_git
@needs_jq
def test_a_hostile_report_stays_code(tmp_path: Path) -> None:
    """Every line of it is indented four spaces, whatever a reader takes for a line break."""
    repo, _, _ = repaint_run(tmp_path, FIRST[0])
    lines = ["# hostile", "<!-- hostile", "</details> hostile", "```", "``` hostile", "",
             "## Images changed hostile", "a\rhostile", "b\x0bhostile", "c\x0chostile", "d\u2028hostile",
             "e\x85hostile", "\thostile", "\x1b[2Jhostile"]
    for path in report_paths(tmp_path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes("\n".join(lines).encode())
    assert run_job(tmp_path, repo, inputs=REPAINT) == 0
    body = pr_body(tmp_path)
    found = [line for line in body.splitlines() if "hostile" in line or "```" in line]
    assert len(found) >= 2 and all(line.startswith("    ") for line in found), found
    assert "\x1b" not in body
    for heading in ("## Paintings", "## Sprite keys"):
        assert f"\n{heading}\n\n    " in body, "a code block needs a blank line before it"


@bash_and_git
@needs_jq
def test_a_long_report_is_cut_at_the_paint_limit(tmp_path: Path) -> None:
    repo, _, _ = repaint_run(tmp_path, FIRST[0])
    for path, letter in zip(report_paths(tmp_path), "QZ", strict=True):
        write(path, letter * (PAINT_REPORT_MAX_CHARS + 500))
    assert run_job(tmp_path, repo, inputs=REPAINT) == 0
    for letter in "QZ":
        assert len(max(re.findall(f"{letter}+", pr_body(tmp_path)), key=len)) == PAINT_REPORT_MAX_CHARS


def with_kraken() -> str:
    script = json.loads(text(TOON))
    script["cast"].append({**script["cast"][0], "id": "kraken"})
    return json.dumps(script)


@bash_and_git
@needs_jq
@pytest.mark.parametrize("folder", ["artifact", "images", "repaint", "final"])
def test_open_pr_commits_no_planted_script(tmp_path: Path, folder: str) -> None:
    repo, remote, base = repaint_run(tmp_path, *PAINTED)
    for name in (DEMOS[0], "evil-case"):
        write(tmp_path / "runner" / folder / approved(name), with_kraken())
    run_job(tmp_path, repo, inputs=REPAINT)
    for files in pushed(remote, base).values():
        assert files == {f"{IMAGES_DIR}/{name}" for name in PAINTED}


@bash_and_git
@needs_jq
@pytest.mark.parametrize("folder", ["artifact", "images", "repaint"])
def test_a_planted_script_adds_no_cast_id(tmp_path: Path, folder: str) -> None:
    """The cast that counts is main's, not one that travels with the sprites."""
    repo, remote, base = repaint_run(tmp_path, FIRST[0], f"{DEMOS[0]}/kraken.jpg")
    write(tmp_path / "runner" / folder / approved(DEMOS[0]), with_kraken())
    assert run_job(tmp_path, repo, inputs=REPAINT) != 0
    assert pushed(remote, base) == {}


@bash_and_git
@needs_jq
def test_nothing_painted_opens_no_pr(tmp_path: Path) -> None:
    repo, remote, base = repaint_run(tmp_path)
    run_job(tmp_path, repo, inputs=REPAINT)
    assert pushed(remote, base) == {} and not (tmp_path / "gh.log").exists()


@bash_and_git
@needs_jq
@pytest.mark.parametrize("inputs", [None, {"repaint": "false"}, {"repaint": "True"}])
def test_other_modes_keep_the_normal_filter(tmp_path: Path, inputs: dict[str, str] | None) -> None:
    """A new script and its sprite pass; a sprite of an approved script does not."""
    scripts = {name: body for name, body in main_files().items() if name.startswith("queue/approved/")}
    for case, extra in (("clean", []), ("foreign", [FIRST[0]])):
        folder = tmp_path / case
        for name in ("new-case/rock.jpg", *extra):
            paint_file(images_of(folder) / IMAGES_DIR / name)
        repo, remote, base = checkout(folder, main_files(), {**scripts, approved("new-case"): text(TOON)})
        code = run_job(folder, repo, inputs=inputs)
        if extra:
            assert code != 0 and pushed(remote, base) == {}
        else:
            assert code == 0
            assert list(pushed(remote, base).values()) == [
                {approved("new-case"), f"{IMAGES_DIR}/new-case/rock.jpg"}]


def download_list(tmp_path: Path) -> str:
    """Puts the target list, naming PAINTED, where the download lands. Returns its text."""
    [upload] = uses(workflow(), "repaint-list", "actions/upload-artifact")
    listed = Path(str(upload["with"]["path"]).strip()).name  # a one-file artifact keeps no folders
    lines = "".join(f"{name.removesuffix('.jpg')}\n" for name in PAINTED)
    write(tmp_path / "runner" / "repaint" / listed, lines)
    return lines


@bash_and_git
@needs_jq
def test_paint_paints_from_the_list(tmp_path: Path) -> None:
    repo, _, _ = repaint_run(tmp_path)
    lines = download_list(tmp_path)
    assert run_job(tmp_path, repo, "paint", REPAINT) == 0
    [call] = [line for line in text(tmp_path / "python.log").splitlines() if "pipeline.visuals.paint" in line]
    assert "--only" in call and call.endswith(f" {IMAGES_DIR} out/paint/report.md")
    assert text(tmp_path / "paint.targets") == lines
    assert {f"{name}.json" for name in DEMOS} <= set(text(tmp_path / "paint.list").split())
    assert not list((repo / IMAGES_DIR).rglob("*.jpg")), "main's images would travel as new ones"


@bash_and_git
@needs_jq
def test_key_check_keys_the_listed_sprites(tmp_path: Path) -> None:
    """One listed sprite was painted, the other was not (quota): both scripts are keyed, with whole casts."""
    repo, _, _ = repaint_run(tmp_path, FIRST[0])
    download_list(tmp_path)
    assert run_job(tmp_path, repo, "key-check", REPAINT) == 0
    keyed = tmp_path / "keyed"
    assert {f"{name}.json" for name in DEMOS} <= {path.name for path in (keyed / "scripts").iterdir()}
    for name in [*FIRST, *SECOND]:
        expected = NEW_JPEG if name == FIRST[0] else f"old {name}".encode()
        assert (keyed / "images" / name).read_bytes() == expected, name

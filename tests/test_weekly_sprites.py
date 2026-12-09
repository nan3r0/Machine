"""Workflow A's open-pr job takes cast sprites as well as paintings (task p3g-paint-sprites;
.harness/handoffs/p3g-toon-port-plan.md, wave 2).

From p3g-writer on, a new script has a cast and the paint job writes queue/images/<id>/<cast id>.jpg.
open-pr accepts that name (the CastId pattern of pipeline/schema.py: a lower-case letter, then
lower-case letters and digits, single hyphens between parts) beside <n>.jpg, still only for a script
this PR adds; every other rule of tests/test_weekly_images.py stands. Shell tests need bash and git
(Linux CI).
"""

from pathlib import Path

import pytest

from pipeline.constants import IMAGES_DIR
from tests.test_weekly_hardening import NEW, OLD, bash_and_git, checkout_with_artifact, pushed, run_job
from tests.test_weekly_images import pr_body, with_images

NEW_ID = Path(NEW).stem


@bash_and_git
def test_acceptance(tmp_path: Path) -> None:
    """Sprites of a new script are committed with it, paintings beside them still are."""
    repo, remote, base = checkout_with_artifact(tmp_path)
    names = [f"{NEW_ID}/ship.jpg", f"{NEW_ID}/deep-sea-squid.jpg", f"{NEW_ID}/rock2.jpg", f"{NEW_ID}/1.jpg"]
    with_images(tmp_path, *names)
    assert run_job(tmp_path, repo) == 0
    [files] = pushed(remote, base).values()
    assert files == {NEW, *(f"{IMAGES_DIR}/{name}" for name in names)}
    assert "paint flag marker" in pr_body(tmp_path)


@bash_and_git
@pytest.mark.parametrize("name", [
    f"{NEW_ID}/Ship.jpg", f"{NEW_ID}/ship_1.jpg", f"{NEW_ID}/-ship.jpg", f"{NEW_ID}/ship-.jpg",
    f"{NEW_ID}/ship--x.jpg", f"{NEW_ID}/1ship.jpg", f"{NEW_ID}/ship.jpeg", f"{NEW_ID}/ship.JPG",
    f"{NEW_ID}/ship.jpg.sh", f"{NEW_ID}/.ship.jpg", f"{NEW_ID}/sub/ship.jpg", "ship.jpg",
    f"{Path(OLD).stem}/ship.jpg", "other-case/ship.jpg",
])
def test_open_pr_refuses_a_bad_or_foreign_sprite(tmp_path: Path, name: str) -> None:
    repo, remote, base = checkout_with_artifact(tmp_path)
    with_images(tmp_path, f"{NEW_ID}/ship.jpg", name)
    assert run_job(tmp_path, repo) != 0
    assert pushed(remote, base) == {}

"""Two Workflow A runs a week, 4 scripts each (task p4e-batch-split, owner decision 2026-12-04).

One weekly batch of 7 needed 14 to 28 writer requests against the free tier's 20 a day. Two runs
(Wednesday and Saturday 06:00 UTC) of SCRIPTS_PER_BATCH scripts, each due from PUBLISH_LEAD_DAYS
after its run, keep every run under that limit while still covering one video a day.
"""

from pathlib import Path

import pytest

from pipeline import constants as c
from tests import test_weekly_workflow
from tests.script import test_batch


def test_one_run_fits_the_free_daily_limits() -> None:
    """The client retry can turn each logical call into 2 HTTP requests."""
    assert c.SCRIPTS_PER_BATCH == 4
    for cap in (c.WRITER_MAX_CALLS_PER_BATCH, c.CHECKER_MAX_CALLS_PER_BATCH):
        assert cap == c.SCRIPTS_PER_BATCH * c.SCRIPT_ATTEMPTS
        assert 2 * cap <= c.GEMINI_FREE_DAILY_REQUESTS


def test_two_runs_a_week_cover_one_video_a_day() -> None:
    runs_a_week = len(test_weekly_workflow.workflow()["on"]["schedule"])
    assert runs_a_week * c.SCRIPTS_PER_BATCH >= 7


def test_flux_cap_is_one_batch_of_the_most_paintings() -> None:
    assert c.FLUX_MAX_IMAGES_PER_BATCH == c.SCRIPTS_PER_BATCH * c.IMAGES_PER_VIDEO[1]


def test_acceptance(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Both crons, the batch size and caps, and publish dates that cover every day of the week."""
    test_weekly_workflow.test_triggers()
    test_one_run_fits_the_free_daily_limits()
    test_two_runs_a_week_cover_one_video_a_day()
    test_flux_cap_is_one_batch_of_the_most_paintings()
    test_batch.test_wednesday_and_saturday_runs_cover_every_day_of_the_week(tmp_path, monkeypatch)

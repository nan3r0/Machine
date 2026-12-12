"""Respec refuses a Gemini quota day of the writer, read as the Pacific date (task p3g-respec-guard;
plan in .harness/handoffs/p3g-writer-retry-plan.md, "Respec quota guard").

Bug: the 13:40 UTC batch and the 19:48 UTC respec of Friday 2026-12-11 shared one Pacific quota day
(Gemini's daily quota resets at midnight Pacific). A full batch plus a respec of 4 is 24 requests,
over the free 20.

Contract of `pipeline.script.respec`:
- `run(sources_dir, queue_dir, out_dir, now)`, `now` a timezone-aware UTC datetime. `now` minus
  each of `constants.GEMINI_QUOTA_LAG_HOURS` gives a Pacific date; when either date's weekday is in
  `constants.RESPEC_BLOCKED_WEEKDAYS` it returns non-zero before any Gemini call, changes no file
  and writes no PR body. Otherwise it respecs as tests/script/test_respec.py says.
- `main(argv)` calls `run` with `datetime.now(timezone.utc)`, not the UTC date.
Times below are UTC; the Pacific day is named at the lag that decides it.
"""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

from pipeline.script import generate
from tests.script.test_respec import SOURCES, FakeSpec, queue, respec, run, snapshot


def utc(day: int, hour: int, minute: int = 0) -> datetime:
    """A UTC time in the week of Sunday 2026-12-06 (day 6 is Saturday 2026-12-12)."""
    return datetime(2026, 12, 6 + day, hour, minute, tzinfo=timezone.utc)


SUN, MON, TUE, WED, THU, FRI, SAT = range(7)
REFUSED = {
    "Tuesday 10:00, Pacific Tuesday": utc(TUE, 10),
    "Wednesday 10:00, Pacific Wednesday": utc(WED, 10),
    "Saturday 07:30, Pacific Friday in winter": utc(SAT, 7, 30),
    "Tuesday 07:30, Pacific Tuesday in summer": utc(TUE, 7, 30),
    "Tuesday 07:00, Pacific Tuesday in summer": utc(TUE, 7),
    "Sunday 03:00, Pacific Saturday": utc(SUN, 3),
    "Sunday 07:59, Pacific Saturday in winter": utc(SUN, 7, 59),
    "Thursday 03:00, Pacific Wednesday": utc(THU, 3),
    "Thursday 07:30, Pacific Wednesday in winter": utc(THU, 7, 30),
    "Friday 07:00, Pacific Friday in summer": utc(FRI, 7),
}
ALLOWED = {
    "Monday 12:00": utc(MON, 12),
    "Thursday 12:00": utc(THU, 12),
    "Sunday 08:00, Pacific Sunday at both lags": utc(SUN, 8),
    "Tuesday 03:00, Pacific Monday": utc(TUE, 3),
    "Tuesday 06:59, Pacific Monday at both lags": utc(TUE, 6, 59),
    "Thursday 08:00, Pacific Thursday at both lags": utc(THU, 8),
    "Friday 03:00, Pacific Thursday": utc(FRI, 3),
    "Friday 06:59, Pacific Thursday at both lags": utc(FRI, 6, 59),
}


def test_acceptance(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for i, now in enumerate(REFUSED.values()):
        test_pacific_quota_days_make_no_call(now, monkeypatch, tmp_path / f"refused-{i}")
    for i, now in enumerate(ALLOWED.values()):
        test_other_pacific_days_respec(now, monkeypatch, tmp_path / f"allowed-{i}")
    test_main_reads_the_utc_time(monkeypatch, tmp_path / "main")


@pytest.mark.parametrize("now", REFUSED.values(), ids=REFUSED.keys())
def test_pacific_quota_days_make_no_call(now: datetime, monkeypatch: pytest.MonkeyPatch,
                                         tmp_path: Path) -> None:
    queue_dir = queue(tmp_path, "case-a")
    before = snapshot(queue_dir)
    fake = FakeSpec()
    assert run(monkeypatch, tmp_path, queue_dir, fake, now) != 0
    assert fake.calls == [] and snapshot(queue_dir) == before
    assert not (tmp_path / "out" / "pr_body.md").exists()


@pytest.mark.parametrize("now", ALLOWED.values(), ids=ALLOWED.keys())
def test_other_pacific_days_respec(now: datetime, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fake = FakeSpec()
    assert run(monkeypatch, tmp_path, queue(tmp_path, "case-a"), fake, now) == 0
    assert len(fake.calls) == 1


def test_main_reads_the_utc_time(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Sunday 03:00 UTC is Pacific Saturday: refused, though the UTC date alone would allow it."""
    module = respec()

    class FrozenClock(datetime):
        @classmethod
        def now(cls, tz: Any = None) -> "FrozenClock":
            assert tz is timezone.utc, "main must ask for UTC"
            return cls(2026, 12, 6, 3, tzinfo=timezone.utc)

    monkeypatch.setattr(module, "datetime", FrozenClock)
    fake = FakeSpec()
    monkeypatch.setattr(generate, "write_spec", fake, raising=False)
    queue_dir = queue(tmp_path, "case-a")
    assert module.main([str(SOURCES), str(queue_dir), str(tmp_path / "out")]) != 0
    assert fake.calls == []

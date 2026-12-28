"""Every approved script still parses and passes validation (backlog, p3i-retire-painted security note).

Owned by no task, so it always runs: a rule change that would refuse a queued script shows here first.
"""

from pathlib import Path

import pytest

from pipeline.schema import Script
from pipeline.script import validate

APPROVED = sorted((Path(__file__).resolve().parents[1] / "queue" / "approved").glob("*.json"))


def test_the_queue_is_not_empty() -> None:
    assert APPROVED


@pytest.mark.parametrize("path", APPROVED, ids=lambda p: p.stem)
def test_an_approved_script_passes_validation(path: Path) -> None:
    script = Script.model_validate_json(path.read_text(encoding="utf-8"))
    assert validate.problems(script) == []

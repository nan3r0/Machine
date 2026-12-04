"""Writer thinking level and per-attempt timing logs (task p4e-writer-timeout).

Weekly-scripts run 47417689664 (M2) left out 3 scripts on "Gemini request timed out twice" and the
log could not say why: no elapsed time, no request size, no token counts, and a first attempt's
failure was never logged (the third script took 134 s, so one attempt failed fast with a reason
nobody saw). The writer now asks for a low thinking level, and every attempt leaves one INFO record.

urllib.request.OpenerDirector.open, time.sleep and time.monotonic are replaced by fakes; the fake
opener moves the fake clock forward by each request's duration.
"""

import json
import logging
import re
import time
import urllib.request
from typing import Any

import pytest

from pipeline import constants
from pipeline.script import gemini
from pipeline.script.gemini import GeminiError
from tests.script.gemini_fakes import FakeUrlopen, as_json, http_error, interaction

KEY = "AIzaFAKE-test-key-0123456789abcdefghij"
PROMPT = "Write one line about the hum."
SCHEMA = {"type": "object", "properties": {"narration": {"type": "string"}}, "required": ["narration"]}
ANSWER = {"narration": "The sound was ice."}
LOGGER = "pipeline.script.gemini"


class TimedUrlopen(FakeUrlopen):
    """FakeUrlopen whose each request takes `durations[i]` seconds on the fake clock."""

    def __init__(self, clock: list[float], durations: list[float], *outcomes: Any) -> None:
        super().__init__(*outcomes)
        self.clock, self.durations = clock, durations

    def __call__(self, request: urllib.request.Request, *args: Any, **kwargs: Any) -> Any:
        self.clock[0] += self.durations.pop(0)
        return super().__call__(request, *args, **kwargs)


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    now = [1000.0]
    monkeypatch.setattr(time, "monotonic", lambda: now[0])
    monkeypatch.setattr(time, "sleep", lambda seconds: None)
    monkeypatch.setenv("GEMINI_API_KEY", KEY)
    return now


def install(monkeypatch: pytest.MonkeyPatch, clock: list[float], durations: list[float],
            *outcomes: Any) -> TimedUrlopen:
    fake = TimedUrlopen(clock, durations, *outcomes)
    monkeypatch.setattr(urllib.request.OpenerDirector, "open", fake)
    return fake


def sent(fake: FakeUrlopen, index: int = 0) -> dict[str, Any]:
    data = fake.requests[index].data
    assert isinstance(data, bytes)
    loaded: dict[str, Any] = json.loads(data)
    return loaded


def attempt_lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.name == LOGGER and r.levelno == logging.INFO]


def test_thinking_levels_are_ones_the_models_accept() -> None:
    assert constants.GEMINI_THINKING_LEVELS[constants.WRITER_MODEL] == "low"
    # gemini-3.8-flash answers "minimal" with HTTP 400; "xhigh" would make the timeouts worse.
    assert set(constants.GEMINI_THINKING_LEVELS.values()) <= {"low", "medium", "high"}
    assert constants.CHECKER_MODEL not in constants.GEMINI_THINKING_LEVELS


def test_writer_sends_its_thinking_level(monkeypatch: pytest.MonkeyPatch, clock: list[float]) -> None:
    fake = install(monkeypatch, clock, [1.0], interaction(as_json(ANSWER)))
    gemini.generate_json(constants.WRITER_MODEL, PROMPT, SCHEMA)
    assert sent(fake)["generation_config"] == {
        "thinking_level": constants.GEMINI_THINKING_LEVELS[constants.WRITER_MODEL]}


def test_checker_request_is_unchanged(monkeypatch: pytest.MonkeyPatch, clock: list[float]) -> None:
    fake = install(monkeypatch, clock, [1.0], interaction(as_json(ANSWER)))
    gemini.generate_json(constants.CHECKER_MODEL, PROMPT, SCHEMA, constants.CHECKER_TEMPERATURE)
    assert sent(fake)["generation_config"] == {"temperature": constants.CHECKER_TEMPERATURE}
    fake = install(monkeypatch, clock, [1.0], interaction(as_json(ANSWER)))
    gemini.generate_json(constants.CHECKER_MODEL, PROMPT, SCHEMA)
    assert "generation_config" not in sent(fake)


def test_a_success_logs_time_size_and_tokens(monkeypatch: pytest.MonkeyPatch, clock: list[float],
                                             caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    fake = install(monkeypatch, clock, [42.5], interaction(as_json(ANSWER)))
    gemini.generate_json(constants.WRITER_MODEL, PROMPT, SCHEMA)
    [line] = attempt_lines(caplog)
    size = len(fake.requests[0].data or b"")
    assert constants.WRITER_MODEL in line and "attempt 1" in line
    assert "42.5 s" in line
    assert f"{size} bytes" in line
    # The usage block of the reference response: 7 input, 49 thought, 23 output tokens.
    assert re.search(r"\b7 input\b", line) and re.search(r"\b49 thought\b", line)
    assert re.search(r"\b23 output\b", line)


def test_a_success_without_usage_still_logs(monkeypatch: pytest.MonkeyPatch, clock: list[float],
                                            caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    response = interaction(as_json(ANSWER))
    del response["usage"]
    install(monkeypatch, clock, [3.0], response)
    assert gemini.generate_json(constants.WRITER_MODEL, PROMPT, SCHEMA) == ANSWER
    [line] = attempt_lines(caplog)
    assert "attempt 1" in line and "3.0 s" in line


def test_every_attempt_is_logged_with_its_own_outcome(monkeypatch: pytest.MonkeyPatch,
                                                      clock: list[float],
                                                      caplog: pytest.LogCaptureFixture) -> None:
    """The M2 third-script case: a fast 503, then a retry that times out. Both must show."""
    caplog.set_level(logging.INFO)
    install(monkeypatch, clock, [3.4, 120.0], http_error(503), TimeoutError("timed out"))
    with pytest.raises(GeminiError) as caught:
        gemini.generate_json(constants.WRITER_MODEL, PROMPT, SCHEMA)
    first, second = attempt_lines(caplog)
    assert "attempt 1" in first and "503" in first and "3.4 s" in first
    assert "attempt 2" in second and "timed out" in second and "120.0 s" in second
    assert "twice" not in str(caught.value), "only one of the two attempts timed out"


def test_two_timeouts_still_say_twice(monkeypatch: pytest.MonkeyPatch, clock: list[float],
                                      caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    install(monkeypatch, clock, [120.0, 120.0], TimeoutError("timed out"), TimeoutError("timed out"))
    with pytest.raises(GeminiError, match="timed out twice"):
        gemini.generate_json(constants.WRITER_MODEL, PROMPT, SCHEMA)
    assert len(attempt_lines(caplog)) == 2


@pytest.mark.parametrize("failure, logged", [
    (http_error(404), "404"),
    (http_error(429, '{"error": {"message": "limit: 20 requests per day"}}'), "429"),
    (ConnectionResetError("reset"), "ConnectionResetError"),
])
def test_a_failure_without_retry_logs_its_attempt(failure: BaseException, logged: str,
                                                  monkeypatch: pytest.MonkeyPatch, clock: list[float],
                                                  caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    install(monkeypatch, clock, [2.0], failure)
    with pytest.raises(GeminiError):
        gemini.generate_json(constants.WRITER_MODEL, PROMPT, SCHEMA)
    [line] = attempt_lines(caplog)
    assert "attempt 1" in line and logged in line and "2.0 s" in line


def test_usage_that_is_not_a_number_is_not_logged(monkeypatch: pytest.MonkeyPatch, clock: list[float],
                                                  caplog: pytest.LogCaptureFixture) -> None:
    """Usage comes from the response, so it is untrusted: only ints reach the log."""
    caplog.set_level(logging.INFO)
    response = interaction(as_json(ANSWER))
    response["usage"]["total_input_tokens"] = "7\nINJECTED"
    response["usage"]["total_thought_tokens"] = True
    install(monkeypatch, clock, [1.0], response)
    assert gemini.generate_json(constants.WRITER_MODEL, PROMPT, SCHEMA) == ANSWER
    [line] = attempt_lines(caplog)
    assert "INJECTED" not in caplog.text
    assert "True" not in line and "attempt 1" in line


def test_attempt_logs_hold_no_key_prompt_or_answer(monkeypatch: pytest.MonkeyPatch, clock: list[float],
                                                   caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    echo = f'{{"error": {{"message": "bad key {KEY}"}}}}'
    install(monkeypatch, clock, [1.0, 1.0], http_error(500, echo), interaction(as_json(ANSWER)))
    gemini.generate_json(constants.WRITER_MODEL, PROMPT, SCHEMA)
    for line in attempt_lines(caplog):
        assert KEY not in line and PROMPT not in line and ANSWER["narration"] not in line
    assert KEY not in caplog.text


def test_acceptance(monkeypatch: pytest.MonkeyPatch, clock: list[float],
                    caplog: pytest.LogCaptureFixture) -> None:
    """The writer asks for low thinking, and a failed-then-retried call leaves one record per
    attempt with its outcome, time and request size, so the next timeout can be told apart from a
    slow Gemini."""
    caplog.set_level(logging.INFO)
    fake = install(monkeypatch, clock, [3.4, 20.0], http_error(503), interaction(as_json(ANSWER)))
    assert gemini.generate_json(constants.WRITER_MODEL, PROMPT, SCHEMA) == ANSWER
    assert sent(fake, 1)["generation_config"]["thinking_level"] == "low"
    first, second = attempt_lines(caplog)
    size = len(fake.requests[0].data or b"")
    assert "503" in first and "3.4 s" in first and f"{size} bytes" in first
    assert "20.0 s" in second and re.search(r"\b49 thought\b", second)

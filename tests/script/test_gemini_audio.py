"""gemini.speak, the TTS request of the Gemini voice (task p3i-voice; plan
.harness/handoffs/p3i-voice-plan.md, "Voice step"). The answer is tests/fixtures/voice/tts_answer.json,
rebuilt from spike run 52527901068 (its README says which fields are real)."""

import base64
import copy
import json
import socket
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import pytest

from pipeline import constants
from pipeline.script import gemini
from pipeline.script.gemini import GeminiError, GeminiQuotaError
from tests.script.gemini_fakes import FakeUrlopen, http_error

KEY = "AIzaFAKE-tts-key-0123456789"
ANSWER: dict[str, Any] = json.loads(
    (Path(__file__).resolve().parent.parent / "fixtures/voice/tts_answer.json").read_text(encoding="utf-8")
)
AUDIO = base64.b64decode(ANSWER["steps"][0]["content"][0]["data"])
TEXT = "Thirty-five bronze gears. <long pause> Inside a lump of rock."
PER_DAY = '{"error": {"code": 429, "message": "Quota exceeded for metric: requests per day"}}'


@pytest.fixture(autouse=True)
def sleeps(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    waited: list[float] = []
    monkeypatch.setattr(time, "sleep", waited.append)
    monkeypatch.setenv("GEMINI_API_KEY", KEY)
    return waited


def install(monkeypatch: pytest.MonkeyPatch, *outcomes: Any) -> FakeUrlopen:
    fake = FakeUrlopen(*outcomes)
    monkeypatch.setattr(urllib.request.OpenerDirector, "open", fake)
    return fake


def test_acceptance(monkeypatch: pytest.MonkeyPatch, sleeps: list[float]) -> None:
    """The spike's request, byte for byte in meaning, and the answer's audio back."""
    fake = install(monkeypatch, ANSWER)
    assert gemini.speak(TEXT) == AUDIO
    request = fake.requests[0]
    assert request.full_url == constants.GEMINI_ENDPOINT
    assert request.get_method() == "POST"
    assert json.loads(request.data) == {  # type: ignore[arg-type]
        "model": constants.TTS_MODEL,
        "input": [
            {
                "type": "user_input",
                "content": [
                    {
                        "type": "text",
                        "text": TEXT,
                        "annotations": [{"type": "speech_metadata", "style": constants.TTS_STYLE}],
                    }
                ],
            }
        ],
        "response_format": {"type": "audio"},
        "generation_config": {"speech_config": [{"voice": constants.TTS_VOICE}]},
    }
    headers = {name.lower(): value for name, value in request.header_items()}
    assert headers["x-goog-api-key"] == KEY
    assert headers["content-type"] == "application/json"
    assert "api-revision" not in headers
    assert fake.timeouts == [constants.TTS_TIMEOUT_S]
    assert sleeps == []


def test_the_fixture_audio_is_a_wav() -> None:
    assert AUDIO[:4] == b"RIFF" and AUDIO[8:12] == b"WAVE"


def test_the_last_audio_part_is_returned(monkeypatch: pytest.MonkeyPatch) -> None:
    answer = copy.deepcopy(ANSWER)
    first = {"type": "audio", "data": base64.b64encode(b"RIFF-not-this").decode()}
    answer["steps"][0]["content"].insert(0, first)
    install(monkeypatch, answer)
    assert gemini.speak(TEXT) == AUDIO


def test_a_missing_key_fails_before_any_request(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY")
    fake = install(monkeypatch, ANSWER)
    with pytest.raises(GeminiError, match="GEMINI_API_KEY"):
        gemini.speak(TEXT)
    assert fake.requests == []


@pytest.mark.parametrize(
    "first",
    [http_error(503), http_error(429), urllib.error.URLError(TimeoutError("timed out")), socket.timeout()],
)
def test_one_retry_after_the_request_gap(
    monkeypatch: pytest.MonkeyPatch, sleeps: list[float], first: BaseException
) -> None:
    fake = install(monkeypatch, first, ANSWER)
    assert gemini.speak(TEXT) == AUDIO
    assert len(fake.requests) == 2
    assert sleeps == [constants.TTS_REQUEST_GAP_S]


def test_two_failures_are_gemini_error(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = install(monkeypatch, http_error(503), http_error(500))
    with pytest.raises(GeminiError):
        gemini.speak(TEXT)
    assert len(fake.requests) == 2


def test_a_daily_quota_429_is_not_retried(monkeypatch: pytest.MonkeyPatch, sleeps: list[float]) -> None:
    fake = install(monkeypatch, http_error(429, PER_DAY), ANSWER)
    with pytest.raises(GeminiQuotaError):
        gemini.speak(TEXT)
    assert len(fake.requests) == 1 and sleeps == []


def test_a_4xx_is_not_retried(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = install(monkeypatch, http_error(400), ANSWER)
    with pytest.raises(GeminiError):
        gemini.speak(TEXT)
    assert len(fake.requests) == 1


def test_every_request_is_counted(monkeypatch: pytest.MonkeyPatch) -> None:
    install(monkeypatch, http_error(503), ANSWER)
    before = gemini.requests_sent
    gemini.speak(TEXT)
    assert gemini.requests_sent == before + 2


def _without_audio() -> dict[str, Any]:
    answer = copy.deepcopy(ANSWER)
    answer["steps"][0]["content"] = [{"type": "text", "text": "I cannot read that."}]
    return answer


def _bad_base64() -> dict[str, Any]:
    answer = copy.deepcopy(ANSWER)
    answer["steps"][0]["content"][0]["data"] = "not base64 at all!"
    return answer


@pytest.mark.parametrize(
    "answer",
    [_without_audio(), _bad_base64(), {"steps": []}, {"usage": {}}, [1, 2]],
    ids=["text only", "bad base64", "no steps", "no steps key", "a list"],
)
def test_an_answer_without_audio_is_the_unexpected_shape(
    monkeypatch: pytest.MonkeyPatch, answer: Any
) -> None:
    install(monkeypatch, answer)
    with pytest.raises(GeminiError, match="unexpected shape"):
        gemini.speak(TEXT)


def test_not_json_is_gemini_error(monkeypatch: pytest.MonkeyPatch) -> None:
    install(monkeypatch, b"<html>busy</html>")
    with pytest.raises(GeminiError):
        gemini.speak(TEXT)


def test_the_key_is_in_no_error_message(monkeypatch: pytest.MonkeyPatch) -> None:
    body = '{"error": {"code": 403, "message": "key AIzaFAKE-tts-key-0123456789 is not allowed"}}'
    install(monkeypatch, http_error(403, body))
    with pytest.raises(GeminiError) as caught:
        gemini.speak(TEXT)
    assert KEY not in str(caught.value)


def test_a_redirect_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = install(monkeypatch, http_error(302), ANSWER)
    with pytest.raises(GeminiError):
        gemini.speak(TEXT)
    assert len(fake.requests) == 1


def test_one_log_line_per_attempt_with_token_counts(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    install(monkeypatch, http_error(503), ANSWER)
    with caplog.at_level("INFO", logger=gemini.log.name):
        gemini.speak(TEXT)
    lines = [r.getMessage() for r in caplog.records if r.name == gemini.log.name]
    assert len(lines) == 2
    assert constants.TTS_MODEL in lines[1] and "223 input" in lines[1] and "2165 output" in lines[1]
    assert all(KEY not in line for line in lines)


def test_generate_json_keeps_its_own_retry_wait(monkeypatch: pytest.MonkeyPatch, sleeps: list[float]) -> None:
    """speak's longer wait must not leak into the writer's calls through the shared retry helper."""
    from tests.script.gemini_fakes import interaction

    install(monkeypatch, http_error(503), interaction('{"narration": "x"}'))
    schema = {"type": "object", "properties": {"narration": {"type": "string"}}, "required": ["narration"]}
    gemini.generate_json(constants.WRITER_MODEL, "Write one line.", schema)
    assert sleeps == [constants.GEMINI_RETRY_WAIT_S]

"""Locked tests of pipeline/visuals/critic.py and gemini.generate_json_parts (task p3h-critic). The
critic is tested with a fake gemini.generate_json_parts; the client function with the urllib fakes of
tests/script/gemini_fakes.py. Frames are tiny byte strings with JPEG magic: the critic never decodes.
"""

import base64
import json
import time
import urllib.request
from typing import Any

import pytest

from pipeline import constants as c
from pipeline.schema import BeatVerdict
from pipeline.script import gemini
from pipeline.visuals import critic
from tests.script.gemini_fakes import FakeUrlopen, as_json, http_error, interaction

KEY = "test-key-not-real"
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
BEATS = ["A glacier is bleeding.", "In 1911 explorers found it.", "They blamed algae."]


def row(i: int, ok: bool = True, reason: str = "fine") -> dict[str, Any]:
    return {"beat": i, "subject_visible": ok, "shows_idea": True, "contradicts": False, "cut_off": False,
            "reason": reason}


class Fake:
    def __init__(self, *answers: Any) -> None:
        self.answers = list(answers)
        self.calls: list[tuple[str, list[dict[str, Any]], dict[str, Any]]] = []

    def __call__(self, model: str, parts: list[dict[str, Any]], schema: dict[str, Any],
                 temperature: float | None = None) -> dict[str, Any]:
        self.calls.append((model, parts, schema))
        out = self.answers.pop(0)
        if isinstance(out, BaseException):
            raise out
        return out  # type: ignore[no-any-return]


def install(monkeypatch: pytest.MonkeyPatch, *answers: Any) -> Fake:
    fake = Fake(*answers)
    monkeypatch.setattr(gemini, "generate_json_parts", fake)
    return fake


def test_input_pairs_each_beat_text_with_its_frame() -> None:
    parts = critic.build_input(BEATS, [JPEG, JPEG + b"1", JPEG + b"2"])
    assert parts[0]["type"] == "text"
    images = [p for p in parts if p["type"] == "image"]
    texts = [p["text"] for p in parts[1:] if p["type"] == "text"]
    assert len(images) == 3 and all(BEATS[i] in texts[i] for i in range(3))
    assert base64.b64decode(images[2]["data"]) == JPEG + b"2"
    assert all(p["mime_type"] == "image/jpeg" for p in images)
    assert all(p["resolution"] == c.CRITIC_FRAME_RESOLUTION for p in images)
    for i, p in enumerate(parts[1:]):
        if p["type"] == "image":
            assert parts[i]["type"] == "text", "every image follows its beat's text"


def test_all_pass(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = install(monkeypatch, {"verdicts": [row(2), row(0), row(1)]})
    verdicts = critic.judge(BEATS, [JPEG] * 3)
    assert [v.beat for v in verdicts] == [0, 1, 2] and all(v.passed for v in verdicts)
    assert len(fake.calls) == 1 and fake.calls[0][0] == c.CRITIC_MODEL


@pytest.mark.parametrize("field", ["subject_visible", "shows_idea", "cut_off"])
def test_any_question_failing_fails_the_beat(field: str, monkeypatch: pytest.MonkeyPatch) -> None:
    bad = row(1)
    bad[field] = not bad[field]
    install(monkeypatch, {"verdicts": [row(0), bad, row(2)]})
    assert [v.passed for v in critic.judge(BEATS, [JPEG] * 3)] == [True, False, True]


def test_reasons_are_clipped_and_never_blank(monkeypatch: pytest.MonkeyPatch) -> None:
    install(monkeypatch, {"verdicts": [row(0, reason="x" * 999), row(1, reason="  "), row(2)]})
    verdicts = critic.judge(BEATS, [JPEG] * 3)
    assert len(verdicts[0].reason) == c.REASON_MAX_CHARS
    assert isinstance(verdicts[1], BeatVerdict) and verdicts[1].reason.strip()


@pytest.mark.parametrize("answer", [
    {"verdicts": [row(0), row(1)]},
    {"verdicts": [row(0), row(1), row(1)]},
    {"verdicts": [row(0), row(1), row(5)]},
    {"verdicts": [row(0), row(1), {**row(2), "shows_idea": "yes"}]},
    {"verdicts": "all pass"},
    {},
])
def test_malformed_answers_fail_closed(answer: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    install(monkeypatch, answer)
    with pytest.raises(critic.CriticError):
        critic.judge(BEATS, [JPEG] * 3)


@pytest.mark.parametrize("frames", [
    [JPEG, JPEG], [JPEG, JPEG, b"\x89PNG...."], [JPEG, JPEG, JPEG + b"\x00" * c.CRITIC_FRAME_MAX_BYTES],
])
def test_bad_frames_fail_before_any_request(frames: list[bytes], monkeypatch: pytest.MonkeyPatch) -> None:
    fake = install(monkeypatch)
    with pytest.raises(critic.CriticError):
        critic.judge(BEATS, frames)
    assert not fake.calls


def test_no_beats_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    install(monkeypatch)
    with pytest.raises(critic.CriticError):
        critic.judge([], [])


def test_gemini_errors_pass_through(monkeypatch: pytest.MonkeyPatch) -> None:
    install(monkeypatch, gemini.GeminiError("HTTP 500"))
    with pytest.raises(gemini.GeminiError):
        critic.judge(BEATS, [JPEG] * 3)


# gemini.generate_json_parts


def client(monkeypatch: pytest.MonkeyPatch, *outcomes: Any) -> FakeUrlopen:
    monkeypatch.setattr(time, "sleep", lambda s: None)
    monkeypatch.setenv("GEMINI_API_KEY", KEY)
    fake = FakeUrlopen(*outcomes)
    monkeypatch.setattr(urllib.request.OpenerDirector, "open", fake)
    return fake


def test_parts_go_in_as_the_input_list_with_the_key_in_the_header(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = client(monkeypatch, interaction(as_json({"verdicts": []})))
    parts = critic.build_input(BEATS[:1], [JPEG])
    assert gemini.generate_json_parts(c.CRITIC_MODEL, parts, {"type": "object"}) == {"verdicts": []}
    request = fake.requests[0]
    body = json.loads(request.data)  # type: ignore[arg-type]
    assert body["input"] == parts and body["model"] == c.CRITIC_MODEL
    assert body["response_format"]["schema"] == {"type": "object"}
    assert request.get_header("X-goog-api-key") == KEY and KEY not in request.full_url
    assert KEY not in json.dumps(body)


def test_parts_calls_retry_once_and_count_requests(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = client(monkeypatch, http_error(503), interaction(as_json({"ok": True})))
    before = gemini.requests_sent
    assert gemini.generate_json_parts(c.CRITIC_MODEL, [{"type": "text", "text": "hi"}], {}) == {"ok": True}
    assert len(fake.requests) == 2 and gemini.requests_sent - before == 2


def test_parts_calls_stop_on_a_daily_quota(monkeypatch: pytest.MonkeyPatch) -> None:
    body = '{"error": {"code": 429, "message": "Quota exceeded: requests per day"}}'
    fake = client(monkeypatch, http_error(429, body), interaction(as_json({})))
    with pytest.raises(gemini.GeminiQuotaError):
        gemini.generate_json_parts(c.CRITIC_MODEL, [{"type": "text", "text": "hi"}], {})
    assert len(fake.requests) == 1


def test_parts_need_the_key(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = client(monkeypatch)
    monkeypatch.setenv("GEMINI_API_KEY", " ")
    with pytest.raises(gemini.GeminiError, match="GEMINI_API_KEY"):
        gemini.generate_json_parts(c.CRITIC_MODEL, [], {})
    assert not fake.requests

"""The only module that talks to Gemini (task p2-gemini). Standard library only (spec.md section 7).

Interactions API, documented shape read 2026-11-16 (PRD.md section 7). Request:
`POST constants.GEMINI_ENDPOINT` with headers `Content-Type: application/json`,
`x-goog-api-key: <key>` and `Api-Revision: constants.GEMINI_API_REVISION`, and the JSON body
`{"model": model, "input": prompt, "response_format": {"type": "text", "mime_type":
"application/json", "schema": schema}}`, plus `"generation_config"` only when it has something:
`"temperature": t` when a temperature is given and `"thinking_level"` when
`constants.GEMINI_THINKING_LEVELS` names the model. Response: `{"status": "completed", "steps":
[{"type": "model_output", "content": [{"type": "text", "text": "..."}]}], "usage": {...}, ...}`.

Every HTTP attempt logs one INFO record on the module logger: model, attempt number, outcome,
elapsed time, request size and, on success, the token counts from `usage`. Never the key, the
prompt, the answer or an error body.
"""

import http.client
import json
import logging
import os
import re
import time
import urllib.error
import urllib.request
from typing import Any

from pipeline import constants

_EXCERPT_CHARS = 200
_UNEXPECTED_SHAPE = "Gemini response has an unexpected shape"
# "20 requests per day" and quota ids such as "GenerateRequestsPerDayPerProjectPerModel-FreeTier".
_PER_DAY = re.compile(r"per\s?day", re.IGNORECASE)
_TOKEN_FIELDS = ("total_input_tokens", "total_thought_tokens", "total_output_tokens")

log = logging.getLogger(__name__)
requests_sent = 0


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Turns any 3xx into an HTTPError, so the key header is never re-sent to another host."""

    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


class GeminiError(Exception):
    """Any failed Gemini call. The message never contains the API key."""


class GeminiQuotaError(GeminiError):
    """HTTP 429 whose error body names a per-day limit. It cannot clear the same day, so it is
    sent once and never retried. A GeminiError, so callers that catch GeminiError still catch it."""


def generate_json(
    model: str, prompt: str, schema: dict[str, Any], temperature: float | None = None
) -> dict[str, Any]:
    """Ask `model` for one JSON object matching `schema` and return it parsed.

    The key is read from the GEMINI_API_KEY environment variable at call time and sent only in the
    x-goog-api-key header: never in the URL, a log record or an exception message. A missing or
    blank key raises GeminiError naming GEMINI_API_KEY before any request.

    The request asks for the model's thinking level from `constants.GEMINI_THINKING_LEVELS`, if it
    has one there, so callers keep this signature.

    Sends with `opener.open(request, timeout=constants.GEMINI_TIMEOUT_S)`, an opener that never
    follows redirects. The timeout bounds each blocking socket operation, not the whole call; the
    response is not streamed, so in practice it bounds the wait for Gemini's answer. HTTP 429, any
    5xx and a timeout are retried once after `time.sleep(constants.GEMINI_RETRY_WAIT_S)`; if the
    retry fails too, GeminiError. Its message says "timed out twice" only when both attempts timed
    out; each attempt's own outcome is in its log record. A 429 whose
    full error body names a per-day limit (`_PER_DAY`) is not retried: GeminiQuotaError at once, also
    when it is the retry's answer. A 429 whose body cannot be read is an ordinary 429. Any other
    failure raises GeminiError at once with no retry: any 3xx (a redirect would re-send the key
    header to another host), HTTP 404 (its message names `model`, since a retired model id is the
    usual cause), other 4xx, an OSError or http.client.HTTPException while sending or reading the
    body (its message names the exception type only), a status other than "completed", `steps` or
    a model_output step's `content` that is not a list, no text in the model_output steps, text
    that is not a JSON object, deeply nested JSON (RecursionError) in the response or the text.
    Error messages give the HTTP status and at most a short excerpt of the response body; if
    reading the error body fails, the message keeps the status (and the model name for 404) and
    has no excerpt.

    The module-level `requests_sent` counts the HTTP requests handed to the opener (successes,
    errors, timeouts and retries alike), never a call that fails on a missing key. Callers take a
    difference to count their own requests.

    Each attempt, the ones that raise included, logs one INFO record: `<model> attempt <n>:
    <outcome>, <x.x> s, <n> bytes`, where the outcome is "ok", "HTTP <code>", "timed out" or the
    exception type name, the time is `time.monotonic()` around that attempt and the size is the
    request body's. On "ok" the record adds "<i> input, <t> thought, <o> output tokens" when the
    response's `usage` holds all three as ints; the response is untrusted, so nothing else from it
    is logged.

    The returned text is the text parts of the model_output steps joined in order. The output is
    untrusted: it is only parsed here, and callers validate it.
    """
    return _generate(model, prompt, schema, temperature)


def _generate(
    model: str, model_input: Any, schema: dict[str, Any], temperature: float | None
) -> dict[str, Any]:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise GeminiError("GEMINI_API_KEY is not set")
    payload: dict[str, Any] = {
        "model": model,
        "input": model_input,
        "response_format": {"type": "text", "mime_type": "application/json", "schema": schema},
    }
    generation_config: dict[str, Any] = {}
    if temperature is not None:
        generation_config["temperature"] = temperature
    if model in constants.GEMINI_THINKING_LEVELS:
        generation_config["thinking_level"] = constants.GEMINI_THINKING_LEVELS[model]
    if generation_config:
        payload["generation_config"] = generation_config
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        constants.GEMINI_ENDPOINT,
        data=data,
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": key,
            "Api-Revision": constants.GEMINI_API_REVISION,
        },
        method="POST",
    )
    raw = _send_with_one_retry(request, model, key, len(data))
    return _parse_answer(raw)


def generate_json_parts(
    model: str, parts: list[dict[str, Any]], schema: dict[str, Any], temperature: float | None = None
) -> dict[str, Any]:
    """`generate_json` with `parts` (an Interactions `input` list of text and image items) as the
    request's `input` in place of a prompt string (task p3h-critic). Everything else is the same: the
    key in the header only, thinking level, temperature, the one retry, quota and redirect rules,
    the per-attempt log line, `requests_sent`, the answer parsing and every error. The two share one
    request builder, so they cannot drift."""
    return _generate(model, parts, schema, temperature)


def speak(text: str) -> bytes:
    """Voice `text` with constants.TTS_MODEL and return the answer's audio bytes (a wav, as the spike
    measured), task p3i-voice. Body, as spike run 52527901068 sent it: `{"model": TTS_MODEL, "input":
    [{"type": "user_input", "content": [{"type": "text", "text": text, "annotations": [{"type":
    "speech_metadata", "style": TTS_STYLE}]}]}], "response_format": {"type": "audio"},
    "generation_config": {"speech_config": [{"voice": TTS_VOICE}]}}`, posted to GEMINI_ENDPOINT with the
    key header and Content-Type only (the spike sent no Api-Revision). Answer: the base64 `data` of the
    last `"type": "audio"` part of the model_output steps' `content`.

    Same rules as generate_json: the key check, the no-redirect opener, `requests_sent`, the per-attempt
    log line and its token counts, GeminiQuotaError on a per-day 429 with no retry, every error message
    free of the key, and one retry on a 5xx, a plain 429 or a timeout, but after TTS_REQUEST_GAP_S (the
    free tier allows 3 requests a minute) and with TTS_TIMEOUT_S. No audio part, or data that is not
    base64: GeminiError(_UNEXPECTED_SHAPE ...). The bytes are untrusted; the caller decodes them."""
    raise NotImplementedError("p3i-voice")


def _send_with_one_retry(request: urllib.request.Request, model: str, key: str, size: int) -> bytes:
    global requests_sent
    timeouts = 0
    for attempt in (1, 2):
        requests_sent += 1
        started = time.monotonic()
        try:
            with _OPENER.open(request, timeout=constants.GEMINI_TIMEOUT_S) as response:
                body: bytes = response.read()
        except urllib.error.HTTPError as error:
            error_text = _read_body(error, key)
            _log_attempt(model, attempt, f"HTTP {error.code}", started, size)
            if error.code == 429 and error_text is not None and _PER_DAY.search(error_text):
                raise GeminiQuotaError(_http_message(error, model, error_text)) from None
            retryable = error.code == 429 or error.code >= 500
            if not retryable or attempt == 2:
                raise GeminiError(_http_message(error, model, error_text)) from None
        except (OSError, http.client.HTTPException) as error:
            # After HTTPError, which is an OSError too. A URLError carries the real cause in `reason`.
            cause = error.reason if isinstance(error, urllib.error.URLError) else error
            if not isinstance(cause, TimeoutError):
                _log_attempt(model, attempt, type(cause).__name__, started, size)
                raise GeminiError(f"Gemini request failed: {type(cause).__name__}") from None
            _log_attempt(model, attempt, "timed out", started, size)
            timeouts += 1
            if attempt == 2:
                what = "timed out twice" if timeouts == 2 else "retry timed out"
                raise GeminiError(f"Gemini request {what}") from None
        else:
            _log_attempt(model, attempt, "ok", started, size, _token_counts(body))
            return body
        time.sleep(constants.GEMINI_RETRY_WAIT_S)
    raise AssertionError("unreachable")


def _log_attempt(model: str, attempt: int, outcome: str, started: float, size: int, tokens: str = "") -> None:
    elapsed = time.monotonic() - started
    log.info("%s attempt %d: %s, %.1f s, %d bytes%s", model, attempt, outcome, elapsed, size, tokens)


def _token_counts(raw: bytes) -> str:
    """The log suffix with the input, thought and output token counts from the response's usage, or
    "" when any of them is missing or not an int. Never raises: `_parse_answer` reports a bad
    response."""
    try:
        usage = json.loads(raw).get("usage")
    except (ValueError, RecursionError, AttributeError):
        return ""
    if not isinstance(usage, dict):
        return ""
    counts = [usage.get(field) for field in _TOKEN_FIELDS]
    if not all(type(count) is int for count in counts):
        return ""
    return ", {} input, {} thought, {} output tokens".format(*counts)


def _read_body(error: urllib.error.HTTPError, key: str) -> str | None:
    """The whole error body with the key redacted, or None when reading fails. Read once only:
    `HTTPError.read()` drains the stream."""
    try:
        body = error.read()
    except (OSError, http.client.HTTPException):
        # Raised inside the HTTPError handler, so the sibling excepts do not catch it.
        return None
    return body.decode("utf-8", errors="replace").replace(key, "[redacted]")


def _http_message(error: urllib.error.HTTPError, model: str, body: str | None) -> str:
    # `body` is redacted before the cut, so a key split by the cut cannot survive as a prefix.
    message = f"Gemini HTTP {error.code}"
    if error.code == 404:
        message += f" (model {model} not found, it may have been retired)"
    if body is None:
        return message
    return f"{message}: {body[:_EXCERPT_CHARS]}"


def _parse_answer(raw: bytes) -> dict[str, Any]:
    try:
        interaction = json.loads(raw)
    except (ValueError, RecursionError):
        raise GeminiError("Gemini response is not JSON") from None
    if not isinstance(interaction, dict) or interaction.get("status") != "completed":
        status = interaction.get("status") if isinstance(interaction, dict) else None
        raise GeminiError(f"Gemini interaction not completed (status {status!r})")
    steps = interaction.get("steps", [])
    if not isinstance(steps, list):
        raise GeminiError(_UNEXPECTED_SHAPE)
    texts: list[str] = []
    for step in steps:
        if not isinstance(step, dict) or step.get("type") != "model_output":
            continue
        content = step.get("content", [])
        if not isinstance(content, list):
            raise GeminiError(_UNEXPECTED_SHAPE)
        texts += [
            part["text"]
            for part in content
            if isinstance(part, dict) and part.get("type") == "text" and isinstance(part.get("text"), str)
        ]
    if not texts:
        raise GeminiError("Gemini returned no text")
    try:
        answer = json.loads("".join(texts))
    except (ValueError, RecursionError):
        raise GeminiError("Gemini text is not valid JSON") from None
    if not isinstance(answer, dict):
        raise GeminiError("Gemini text is not a JSON object")
    return answer

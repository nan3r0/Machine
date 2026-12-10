"""The only module that talks to Cloudflare Workers AI (task p3c-flux-client). Standard library only.

flux-1-schnell over the REST API, read 2026-11-28 (.harness/handoffs/p3c-plan.md). Request:
`POST constants.FLUX_ENDPOINT` (with the account id filled in) with headers
`Authorization: Bearer <token>` and `Content-Type: application/json`, and the JSON body
`{"prompt": FLUX_STYLE_PREFIX + prompt, "steps": FLUX_STEPS}`. Response: Cloudflare's envelope
`{"success": true, "errors": [], "messages": [], "result": {"image": "<base64 JPEG>"}}`.
"""

import base64
import binascii
import http.client
import json
import os
import re
import time
import urllib.error
import urllib.request
from typing import Any

from pipeline import constants

_EXCERPT_CHARS = 200
_ACCOUNT_ID = re.compile(r"[0-9a-f]{32}")
_QUOTA = re.compile(r'"code"\s*:\s*4006\b|daily free allocation', re.IGNORECASE)
_SOF_MARKERS = frozenset(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC}
_NO_LENGTH_MARKERS = frozenset({0x01, 0xD8, *range(0xD0, 0xD8)})

requests_sent = 0


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Turns any 3xx into an HTTPError, so the token header is never re-sent to another host."""

    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)



class FluxError(Exception):
    """Any failed image call. The message never contains the API token."""


class FluxQuotaError(FluxError):
    """The free daily neuron allocation is used up. It cannot clear before 00:00 UTC, so it is never
    retried. A FluxError, so callers that catch FluxError still catch it."""


def generate_image(prompt: str, *, style_prefix: str = constants.FLUX_STYLE_PREFIX) -> bytes:
    """Paint one image and return the JPEG bytes, checked by `image_size`.

    The token and account id are read from the CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID
    environment variables at call time. A missing or blank one raises FluxError naming the variable,
    and an account id that is not exactly 32 lowercase hex characters raises FluxError, both before
    any request. The token goes only in the Authorization header: never in the URL, a log record or
    an exception message.

    The sent prompt is `style_prefix + prompt`. A blank `prompt`, or a sent prompt
    longer than `FLUX_PROMPT_MAX_CHARS`, raises FluxError before any request.

    Sends with `opener.open(request, timeout=constants.FLUX_TIMEOUT_S)` through an opener that never
    follows redirects, to the https host of FLUX_ENDPOINT only. HTTP 429, any 5xx and a timeout are
    retried once after `time.sleep(constants.FLUX_RETRY_WAIT_S)`; if the retry fails too, FluxError.
    An HTTP 4xx (429 included) whose error body holds Cloudflare's daily-allocation error (code 4006,
    or the words "daily free allocation", any case) raises FluxQuotaError at once with no retry, also
    when it is the retry's answer. Any other failure raises FluxError at once: any 3xx, other 4xx
    (401 and 403 say the token was refused), an OSError or http.client.HTTPException while sending
    or reading (the message names the exception type only), a body over FLUX_RESPONSE_MAX_BYTES (read
    at most one byte past the cap), a body that is not a JSON object, `success` not true, no string
    `result.image`, base64 that does not decode strictly, or an image `image_size` rejects. Error
    messages give the HTTP status and at most a 200-character excerpt of the body.

    The module-level `requests_sent` counts the HTTP requests handed to the opener (retries
    included), never a call that fails before sending.
    """
    token = _secret("CLOUDFLARE_API_TOKEN")
    account = _secret("CLOUDFLARE_ACCOUNT_ID")
    if not _ACCOUNT_ID.fullmatch(account):
        raise FluxError("CLOUDFLARE_ACCOUNT_ID is not 32 lowercase hex characters")
    if not prompt.strip():
        raise FluxError("Flux prompt is blank")
    sent_prompt = style_prefix + prompt
    if len(sent_prompt) > constants.FLUX_PROMPT_MAX_CHARS:
        raise FluxError(f"Flux prompt is over {constants.FLUX_PROMPT_MAX_CHARS} characters")
    request = urllib.request.Request(
        constants.FLUX_ENDPOINT.format(account_id=account),
        data=json.dumps({"prompt": sent_prompt, "steps": constants.FLUX_STEPS}).encode("utf-8"),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method="POST",
    )
    return _parse_answer(_send_with_one_retry(request, token))


def _secret(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise FluxError(f"{name} is not set")
    return value


def _send_with_one_retry(request: urllib.request.Request, token: str) -> bytes:
    global requests_sent
    for attempt in (1, 2):
        requests_sent += 1
        try:
            with _OPENER.open(request, timeout=constants.FLUX_TIMEOUT_S) as response:
                body: bytes = response.read(constants.FLUX_RESPONSE_MAX_BYTES + 1)
            if len(body) > constants.FLUX_RESPONSE_MAX_BYTES:
                raise FluxError("Flux response is over the size cap")
            return body
        except urllib.error.HTTPError as error:
            text = _read_error_body(error, token)
            if error.code < 500 and _QUOTA.search(text or ""):
                raise FluxQuotaError(_http_message(error, text)) from None
            if not (error.code == 429 or error.code >= 500) or attempt == 2:
                raise FluxError(_http_message(error, text)) from None
        except TimeoutError:
            if attempt == 2:
                raise FluxError("Flux request timed out twice") from None
        except urllib.error.URLError as error:
            if not isinstance(error.reason, TimeoutError):
                raise FluxError(f"Flux request failed: {type(error.reason).__name__}") from None
            if attempt == 2:
                raise FluxError("Flux request timed out twice") from None
        except (OSError, http.client.HTTPException) as error:
            # Last, since TimeoutError and URLError are OSErrors with their own rules above.
            raise FluxError(f"Flux request failed: {type(error).__name__}") from None
        time.sleep(constants.FLUX_RETRY_WAIT_S)
    raise AssertionError("unreachable")


def _read_error_body(error: urllib.error.HTTPError, token: str) -> str | None:
    """The error body (capped) with the token redacted, or None when reading fails."""
    try:
        body = error.read(constants.FLUX_RESPONSE_MAX_BYTES)
    except (OSError, http.client.HTTPException):
        return None
    if not isinstance(body, bytes):  # an HTTPError built without a stream
        return None
    return body.decode("utf-8", errors="replace").replace(token, "[redacted]")


def _http_message(error: urllib.error.HTTPError, body: str | None) -> str:
    message = f"Flux HTTP {error.code}"
    if error.code in (401, 403):
        message += " (token refused)"
    return message if body is None else f"{message}: {body[:_EXCERPT_CHARS]}"


def _parse_answer(raw: bytes) -> bytes:
    try:
        envelope = json.loads(raw)
    except (ValueError, RecursionError):
        raise FluxError("Flux response is not JSON") from None
    if not isinstance(envelope, dict) or envelope.get("success") is not True:
        raise FluxError("Flux response is not a successful envelope")
    result = envelope.get("result")
    picture = result.get("image") if isinstance(result, dict) else None
    if not isinstance(picture, str):
        raise FluxError("Flux response has no image")
    try:
        image = base64.b64decode(picture, validate=True)
    except (binascii.Error, ValueError):
        raise FluxError("Flux image is not valid base64") from None
    image_size(image)
    return image


def image_size(data: bytes) -> tuple[int, int]:
    """(width, height) of a baseline or progressive JPEG, read from its first SOF marker.

    Raises FluxError if `data` is over FLUX_IMAGE_MAX_BYTES, does not start with the JPEG magic
    FF D8 FF, ends before a start-of-frame marker (C0 to CF, except C4, C8 and CC), or if either side
    lies outside FLUX_IMAGE_SIDE_PX (inclusive). Reads only marker headers; never decodes pixels.
    """
    if len(data) > constants.FLUX_IMAGE_MAX_BYTES:
        raise FluxError("Flux image is over the size cap")
    if data[:3] != bytes([0xFF, 0xD8, 0xFF]):
        raise FluxError("Flux image is not a JPEG")
    pos = 2
    while pos + 4 <= len(data):
        if data[pos] != 0xFF:
            break
        marker = data[pos + 1]
        if marker == 0xFF:  # fill byte
            pos += 1
            continue
        if marker in _NO_LENGTH_MARKERS:
            pos += 2
            continue
        if marker in _SOF_MARKERS:
            if pos + 9 > len(data):
                break
            height = int.from_bytes(data[pos + 5:pos + 7], "big")
            width = int.from_bytes(data[pos + 7:pos + 9], "big")
            low, high = constants.FLUX_IMAGE_SIDE_PX
            if not (low <= width <= high and low <= height <= high):
                raise FluxError(f"Flux image is {width}x{height}, outside {low} to {high}")
            return width, height
        if marker in (0xD9, 0xDA):
            break
        pos += 2 + int.from_bytes(data[pos + 2:pos + 4], "big")
    raise FluxError("Flux image has no frame header")

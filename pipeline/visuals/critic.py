"""The critic (Phase 3h, task p3h-critic): one Gemini request per video on CRITIC_MODEL with every beat's
frame next to its text; fails closed. Frames are JPEG bytes it checks (magic, size) but never decodes.
Gemini is called through the module (`gemini.generate_json_parts`), so tests can replace it. Logs
counts and script ids only. Contract: signatures and docstrings are the Architect's.
"""

from collections.abc import Sequence
from typing import Any

from pipeline.schema import BeatVerdict

JPEG_MAGIC = b"\xff\xd8\xff"


class CriticError(Exception):
    """The critic could not give a verdict for every beat (bad frame, malformed or incomplete answer).
    Callers treat it as a fail: the script is left out."""


def build_input(beats: Sequence[str], frames: Sequence[bytes]) -> list[dict[str, Any]]:
    """The Interactions `input` list: one {"type": "text"} instruction (per beat: is its subject on
    screen, does the frame show its idea, is anything cut off or covered), then per beat a text part
    "Beat <i>: <text>" and an image part {"type": "image", "data": <base64>, "mime_type": "image/jpeg",
    "resolution": CRITIC_FRAME_RESOLUTION}."""
    raise NotImplementedError


def judge(beats: Sequence[str], frames: Sequence[bytes]) -> list[BeatVerdict]:
    """One verdict per beat, in beat order, from one gemini.generate_json_parts(CRITIC_MODEL, ...)
    call. A beat passes when the answer says its subject is visible, it shows the idea and nothing is
    cut off. Reasons are clipped to REASON_MAX_CHARS (a blank reason becomes "no reason given").
    Raises CriticError before any request when the counts differ, there are no beats, or a frame
    lacks JPEG_MAGIC or is over CRITIC_FRAME_MAX_BYTES; and after it when the answer has a missing,
    repeated or out-of-range beat or a field of the wrong type. GeminiError propagates."""
    raise NotImplementedError

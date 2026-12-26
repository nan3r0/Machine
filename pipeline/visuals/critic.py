"""The critic (Phase 3h, task p3h-critic): one Gemini request per video on CRITIC_MODEL with every beat's
frame next to its text; fails closed. Frames are JPEG bytes it checks (magic, size) but never decodes.
Gemini is called through the module (`gemini.generate_json_parts`), so tests can replace it. Logs
counts and script ids only. Contract: signatures and docstrings are the Architect's.
"""

import base64
import logging
from collections.abc import Sequence
from typing import Any

from pipeline import constants as c
from pipeline.schema import BeatVerdict
from pipeline.script import gemini

JPEG_MAGIC = b"\xff\xd8\xff"
QUESTIONS = ("subject_visible", "shows_idea", "cut_off", "contradicts")
SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "verdicts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "beat": {"type": "integer"},
                    "subject_visible": {"type": "boolean"},
                    "shows_idea": {"type": "boolean"},
                    "cut_off": {"type": "boolean"},
                    "contradicts": {"type": "boolean"},
                    "reason": {"type": "string"},
                },
                "required": ["beat", *QUESTIONS, "reason"],
            },
        }
    },
    "required": ["verdicts"],
}
INSTRUCTION = (
    "Each frame below is a still of a short cartoon video, with the narration beat it should show. "
    "For every beat answer: subject_visible (is the beat's main subject on screen), "
    "shows_idea (does the frame show the beat's idea), "
    "cut_off (is anything cut off or covered), "
    "contradicts (does a number, date, place or named object in the frame differ from what the beat "
    "says), and a short reason. Digits and spelled numbers are the same, and a stickman may stand for "
    "any person. Answer contradicts true for a clearly wrong number of things, such as 12 for "
    "\"thirty-five\", and false when you only cannot count them exactly. Use the beat numbers given."
)

log = logging.getLogger(__name__)


class CriticError(Exception):
    """The critic could not give a verdict for every beat (bad frame, malformed or incomplete answer).
    Callers treat it as a fail: the script is left out."""


def build_input(beats: Sequence[str], frames: Sequence[bytes]) -> list[dict[str, Any]]:
    """The Interactions `input` list: one {"type": "text"} instruction (per beat: is its subject on
    screen, does the frame show its idea, is anything cut off or covered, does the frame contradict the
    beat), then per beat a text part
    "Beat <i>: <text>" and an image part {"type": "image", "data": <base64>, "mime_type": "image/jpeg",
    "resolution": CRITIC_FRAME_RESOLUTION}."""
    parts: list[dict[str, Any]] = [{"type": "text", "text": INSTRUCTION}]
    for i, (text, frame) in enumerate(zip(beats, frames, strict=True)):
        parts.append({"type": "text", "text": f"Beat {i}: {text}"})
        parts.append({
            "type": "image",
            "data": base64.b64encode(frame).decode("ascii"),
            "mime_type": "image/jpeg",
            "resolution": c.CRITIC_FRAME_RESOLUTION,
        })
    return parts


def judge(beats: Sequence[str], frames: Sequence[bytes]) -> list[BeatVerdict]:
    """One verdict per beat, in beat order, from one gemini.generate_json_parts(CRITIC_MODEL, ...)
    call. A beat passes when the answer says its subject is visible, it shows the idea, nothing is
    cut off and no number, date, place or named object contradicts the beat. Reasons are clipped to
    REASON_MAX_CHARS (a blank reason becomes "no reason given").
    Raises CriticError before any request when the counts differ, there are no beats, or a frame
    lacks JPEG_MAGIC or is over CRITIC_FRAME_MAX_BYTES; and after it when the answer has a missing,
    repeated or out-of-range beat or a field of the wrong type. GeminiError propagates."""
    if not beats or len(beats) != len(frames):
        raise CriticError(f"{len(beats)} beats and {len(frames)} frames")
    for i, frame in enumerate(frames):
        if not frame.startswith(JPEG_MAGIC) or len(frame) > c.CRITIC_FRAME_MAX_BYTES:
            raise CriticError(f"frame {i} is not a JPEG or is over {c.CRITIC_FRAME_MAX_BYTES} bytes")
    answer = gemini.generate_json_parts(c.CRITIC_MODEL, build_input(beats, frames), SCHEMA)
    verdicts = _verdicts(answer.get("verdicts"), len(beats))
    log.info("critic: %d beats, %d failed", len(verdicts), sum(not v.passed for v in verdicts))
    return verdicts


def _verdicts(rows: object, count: int) -> list[BeatVerdict]:
    if not isinstance(rows, list) or len(rows) != count:
        raise CriticError("the answer does not hold one verdict per beat")
    by_beat: dict[int, BeatVerdict] = {}
    for row in rows:
        verdict = _verdict(row, count)
        if verdict.beat in by_beat:
            raise CriticError(f"beat {verdict.beat} judged twice")
        by_beat[verdict.beat] = verdict
    return [by_beat[i] for i in range(count)]


def _verdict(row: object, count: int) -> BeatVerdict:
    if not isinstance(row, dict):
        raise CriticError("a verdict is not an object")
    beat, reason = row.get("beat"), row.get("reason")
    answers = [row.get(q) for q in QUESTIONS]
    if type(beat) is not int or not 0 <= beat < count:
        raise CriticError("a verdict names a beat out of range")
    if not all(type(a) is bool for a in answers) or not isinstance(reason, str):
        raise CriticError(f"beat {beat}: a field has the wrong type")
    subject_visible, shows_idea, cut_off, contradicts = answers
    return BeatVerdict(
        beat=beat,
        passed=bool(subject_visible and shows_idea and not cut_off and not contradicts),
        reason=reason.strip()[: c.REASON_MAX_CHARS] or "no reason given",
    )

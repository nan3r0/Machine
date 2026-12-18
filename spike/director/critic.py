"""Critic probe: the committed spike stills and their sentences go to the checker model in one request.

`generate_json` takes no image, so the request is built here and sent through gemini's own retry and
answer parser (no redirects, key only in the header). The job never decodes the JPEGs.
"""

import base64
import json
import os
import urllib.request
from pathlib import Path
from typing import Any

from pipeline import constants as c
from pipeline.script import gemini

MODEL = c.CHECKER_MODEL  # never the writer model (writer quota)
FRAME_DIRS = (Path("spike/shots/frames"), Path("spike/act/frames"))
JPEG_MAGIC = b"\xff\xd8\xff"
FRAME_MAX_BYTES = 200_000
REASON_MAX_CHARS = 160
QUESTIONS = ("subject_visible", "shows_idea", "cut_off")
SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "verdicts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "frame": {"type": "integer"},
                    "subject_visible": {"type": "boolean"},
                    "shows_idea": {"type": "boolean"},
                    "cut_off": {"type": "boolean"},
                    "reason": {"type": "string"},
                },
                "required": ["frame", *QUESTIONS, "reason"],
            },
        }
    },
    "required": ["verdicts"],
}
INSTRUCTION = (
    "Each frame below is a still of a short cartoon video, with the narration sentence it should show. "
    "For every frame answer: subject_visible (is the sentence's main subject on screen), "
    "shows_idea (does the frame show the sentence's idea), "
    "cut_off (is anything cut off or covered), and a short reason."
)


def load_frames() -> list[dict[str, Any]]:
    """Frames of both folders as {file, sentence, data}, checked for JPEG magic and size, never decoded."""
    frames = []
    for folder in FRAME_DIRS:
        for entry in json.loads((folder / "frames.json").read_text(encoding="utf-8")):
            data = (folder / entry["file"]).read_bytes()
            if not data.startswith(JPEG_MAGIC) or len(data) > FRAME_MAX_BYTES:
                raise ValueError(f"{entry['file']}: not a JPEG or over {FRAME_MAX_BYTES} bytes")
            frames.append({"file": entry["file"], "sentence": entry["sentence"], "data": data})
    return frames


def swapped_pair(frames: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The first two frames again, each with the other's sentence: the critic must fail both."""
    return [
        {**frames[0], "sentence": frames[1]["sentence"]},
        {**frames[1], "sentence": frames[0]["sentence"]},
    ]


def _image_part(data: bytes) -> dict[str, str]:
    # Unverified: part shape taken from memory, not checked against Google's current docs (docs fetch was
    # blocked while writing this). The probe records the HTTP status, so a wrong shape shows as a 400.
    return {"type": "image", "data": base64.b64encode(data).decode("ascii"), "mime_type": "image/jpeg"}


def build_input(frames: list[dict[str, Any]]) -> list[dict[str, Any]]:
    parts: list[dict[str, Any]] = [{"type": "text", "text": INSTRUCTION}]
    for i, frame in enumerate(frames):
        parts.append({"type": "text", "text": f"Frame {i}. Sentence: {frame['sentence']}"})
        parts.append(_image_part(frame["data"]))
    return parts


def judge(frames: list[dict[str, Any]]) -> dict[str, Any]:
    """One request with every frame. Raises gemini.GeminiError like generate_json."""
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise gemini.GeminiError("GEMINI_API_KEY is not set")
    payload = {
        "model": MODEL,
        "input": build_input(frames),
        "response_format": {"type": "text", "mime_type": "application/json", "schema": SCHEMA},
    }
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        c.GEMINI_ENDPOINT,
        data=data,
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": key,
            "Api-Revision": c.GEMINI_API_REVISION,
        },
        method="POST",
    )
    return gemini._parse_answer(gemini._send_with_one_retry(request, MODEL, key, len(data)))


def capped(answer: dict[str, Any]) -> list[dict[str, Any]]:
    """The verdicts with reasons cut to REASON_MAX_CHARS."""
    verdicts = answer.get("verdicts")
    if not isinstance(verdicts, list):
        return []
    return [
        {**v, "reason": str(v.get("reason", ""))[:REASON_MAX_CHARS]} for v in verdicts if isinstance(v, dict)
    ]

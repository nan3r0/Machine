"""Spike: the whole narration of one video in one Gemini TTS call (voice Gacrux)."""

import base64
import json
import os
import pathlib
import urllib.error
import urllib.request

URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODEL = "gemini-3.8-flash-tts"
VOICE = "Iapetus"
STYLE = (
    "a deep, captivating mystery narrator: curious and suspenseful, rising on questions, "
    "quiet and deliberate at the reveals"
)
TEXT = (
    "NASA photographed a face on Mars. Twice. <long pause> "
    "July nineteen seventy-six. The Viking One orbiter was passing high over Cydonia. "
    "One mesa below looked strangely human. <long pause> "
    "Scientists called it an illusion. Just random shadows dancing across a two-kilometer mound of Martian rock. "
    "<long pause> Thirty-five orbits later, Viking returned under a completely different sun angle. "
    "The eyes and mouth remained. <long pause> "
    "Could ancient hands have built a monument on another world? "
    "Or was our own technology hiding the truth? <long pause> "
    "The early pictures were blurred, fifty meters per pixel. "
    "Decades drifted by in speculation, until new orbiters finally peered closer. <long pause> "
    "In two thousand one and two thousand seven, crystal-clear cameras revealed the chilling reality: "
    "just a natural, crumbling hill. <long pause> "
    "The face was an illusion. Pure pareidolia. Our minds simply forged humanity out of empty alien stone. "
    "And it all started back on the day"
)


def speak(key: str) -> bytes:
    body = {
        "model": MODEL,
        "input": [{"type": "user_input", "content": [{
            "type": "text",
            "text": TEXT,
            "annotations": [{"type": "speech_metadata", "style": STYLE}],
        }]}],
        "response_format": {"type": "audio"},
        "generation_config": {"speech_config": [{"voice": VOICE}]},
    }
    request = urllib.request.Request(
        URL,
        data=json.dumps(body).encode(),
        headers={"x-goog-api-key": key, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=300) as response:
            answer = json.load(response)
    except urllib.error.HTTPError as error:
        raise SystemExit(f"HTTP {error.code}: {error.read(500).decode(errors='replace')}")
    parts = [part for step in answer["steps"] if step["type"] == "model_output"
             for part in step["content"] if part["type"] == "audio"]
    return base64.b64decode(parts[-1]["data"])


if __name__ == "__main__":
    out = pathlib.Path("out")
    out.mkdir(exist_ok=True)
    (out / "raw.wav").write_bytes(speak(os.environ["GEMINI_API_KEY"]))
    print(VOICE, "ok")

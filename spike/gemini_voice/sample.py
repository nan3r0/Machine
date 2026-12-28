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
    "A glacier in Antarctica is bleeding. <long pause> "
    "In the arid Taylor Valley, silence rules the dry valleys of East Antarctica. Nothing should flow here. "
    "Yet something does. <long pause> "
    "A stark red plume creeps down the tongue of Taylor Glacier, staining the frozen crust of West Lake Bonney. "
    "In nineteen eleven, explorers stumbled upon this scarlet cascade. At first, they blamed red algae. <long pause> "
    "They were wrong. What could survive under all that crushing ice to turn water red? <long pause> "
    "The secret lay locked beneath. Trapped deep under the glacier rests ancient seawater, "
    "isolated for millennia into a dense, salty brine. "
    "Rich in dissolved iron, this buried brine slowly forces its way upward through fissures in the ice. "
    "<long pause> The moment the clear liquid touches open air, oxygen triggers a sudden reaction. "
    "The iron rusts on contact, painting the glacier in crimson iron oxides. "
    "And that's why, deep in the frozen desert, to this day"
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

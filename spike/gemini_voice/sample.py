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
    "Nobody could read these tablets. Who wrote them? <long pause> "
    "In nineteen hundred, excavators broke ground at Knossos on Crete. "
    "Deep under the ruins, hundreds of unreadable clay tablets emerged from the dark earth. <long pause> "
    "They carried forgotten markings from fourteen fifty BC. "
    "An unknown civilization had carved eighty-seven phonetic signs and over one hundred symbols. <long pause> "
    "Arthur Evans, who led the dig, believed the script was not Greek. "
    "Most of the tablets stayed unpublished for decades. <long pause> "
    "Alice Kober began sorting the symbols into meticulous grids of three. "
    "She proved the mystery language had complex grammar, without knowing how it sounded. <long pause> "
    "Then in nineteen fifty-two, architect Michael Ventris took the risk. "
    "He tested the names of places, like Knossos itself. "
    "Teaming up with classicist John Chadwick, the code suddenly shattered. "
    "So what language had it been hiding? <long pause> "
    "The script was not an alien tongue at all. "
    "It was an archaic dialect of early Greek, whispering across thirty-four centuries. <long pause> "
    "And the tablets held no epic poems. Just lists of sheep, chariots and offerings. "
    "Yet before Ventris,"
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

"""Spike: one short Clever Hans reading per Gemini TTS voice, to compare with Kokoro."""

import base64
import json
import os
import pathlib
import urllib.error
import urllib.request

URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODEL = "gemini-3.8-flash-tts"
VOICES = ("Charon", "Algenib", "Gacrux")
STYLE = (
    "a deep, captivating mystery narrator: curious and suspenseful, rising on questions, "
    "quiet and deliberate at the reveals"
)
TEXT = (
    "A horse solved sums. <short pause> Experts found no tricks. <long pause> "
    "So was this animal truly thinking? <short pause> Or was something hidden in plain sight? <long pause> "
    "A researcher named Oskar Pfungst devised a test. He fitted Hans with blinders. <short pause> "
    "The horse failed. <long pause> Hans could not do arithmetic."
)


def speak(voice: str, key: str) -> bytes:
    body = {
        "model": MODEL,
        "input": [{"type": "user_input", "content": [{
            "type": "text",
            "text": TEXT,
            "annotations": [{"type": "speech_metadata", "style": STYLE}],
        }]}],
        "response_format": {"type": "audio"},
        "generation_config": {"speech_config": [{"voice": voice}]},
    }
    request = urllib.request.Request(
        URL,
        data=json.dumps(body).encode(),
        headers={"x-goog-api-key": key, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            answer = json.load(response)
    except urllib.error.HTTPError as error:
        raise SystemExit(f"{voice}: HTTP {error.code}: {error.read(500).decode(errors='replace')}")
    parts = [part for step in answer["steps"] if step["type"] == "model_output"
             for part in step["content"] if part["type"] == "audio"]
    return base64.b64decode(parts[-1]["data"])


if __name__ == "__main__":
    out = pathlib.Path("out")
    out.mkdir(exist_ok=True)
    for name in VOICES:
        (out / f"{name.lower()}.wav").write_bytes(speak(name, os.environ["GEMINI_API_KEY"]))
        print(name, "ok")

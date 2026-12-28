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
    "Something strange kept hitting a giant telescope. <long pause> "
    "At Parkes Observatory in Australia, astronomers were catching strange radio pulses with their telescope. They seemed to come from far away, and the source was baffling. <long pause> "
    "The oldest ones go back to nineteen ninety-eight. On a single June day that year, sixteen of them showed up within just seven minutes. Nobody could explain it. <long pause> "
    "Researchers searched the old records, from nineteen ninety-eight to twenty fifteen. They found forty-six of these flashes, and gave them a name: perytons. <long pause> "
    "And there was something odd. Every single peryton came with radio emission at two point five gigahertz. And it arrived from outside the spot the dish was watching. <long pause> "
    "So what were they? Alien beacons, or exotic stellar collisions? <long pause> "
    "In twenty fifteen, tests found the answer. Staff were opening a microwave oven door before the timer had finished. About half the times the door was opened early, a peryton appeared. Stray microwaves were leaking out, and the telescope was listening to lunch. <long pause> "
    "That same year, Petroff and colleagues published the finding. So if a strange signal ever seems to come from deep space, check the kitchen first."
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

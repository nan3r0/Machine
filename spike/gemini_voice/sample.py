"""Spike: the whole Clever Hans narration in one Gemini TTS call (voice Gacrux)."""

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
    "A horse solved sums. Experts found no tricks. <long pause> "
    "A mathematics teacher stepped forward. Wilhelm von Osten believed his horse could think. "
    "Beside him stood a horse called Clever Hans. "
    "Ask him to add numbers, and he answered. He tapped his hoof against the stones. Eleven taps for eleven. "
    "In September nineteen-o-four, a formal commission investigated. Their final verdict shocked the world. "
    "No tricks were found. "
    "So was this animal truly thinking? <long pause> Or was something hidden in plain sight? <long pause> "
    "A researcher named Oskar Pfungst devised a test. He fitted Hans with blinders. "
    "He asked questions nobody in the yard knew the answers to. <long pause> "
    "The horse failed. He only gave the correct answer when he could see a person who already knew it. "
    "<long pause> Hans could not do arithmetic. He was reading involuntary body language. "
    "A slight shift in posture told him when to stop tapping. "
    "Today, science calls this the Clever Hans effect. "
    "It proves our quiet expectations can shape the results of an entire room. "
    "Yet it all began when people believed that"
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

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
    "A wooden cabinet plays master chess. <long pause> "
    "In seventeen seventy, Wolfgang von Kempelen built a wooden figure that played chess, to impress the Empress Maria Theresa. <long pause> "
    "It won most of its games. It even beat Napoleon Bonaparte and Benjamin Franklin, without saying a word. A wooden opponent, sitting perfectly still, and somehow it kept on winning. <long pause> "
    "For eighty-four years it toured, and crowds came to see the machine that could think. Year after year, the puzzle travelled on, and the same question followed it everywhere. <long pause> "
    "Yet how could clockwork outsmart great players, unless something breathing sat inside the wood? <long pause> "
    "At one show, the hidden operator slipped out of the cabinet, and two teens watching from a rooftop saw him. "
    "The secret was a chess master, hidden in the lower cabinet. Each piece had a small, strong magnet on its base, and levers let the hidden player make each move. From the outside, it looked like pure invention. Inside, it was a very patient human being. <long pause> "
    "In eighteen fifty-seven, an article by the owner's son explained it all, ending the belief that,"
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

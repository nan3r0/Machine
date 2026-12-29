"""Spike: each narration of scripts.json in one Gemini TTS call, no retries, stop on the first 429."""

import base64
import http.client
import json
import os
import pathlib
import time
import urllib.error
import urllib.request

URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODEL = "gemini-3.8-flash-tts"
VOICE = "Iapetus"
STYLE = (
    "a deep, captivating mystery narrator: curious and suspenseful, rising on questions, "
    "quiet and deliberate at the reveals"
)
SCRIPTS = pathlib.Path(__file__).with_name("scripts.json")
GAP_S = 35  # start to start: under 3 requests and 10,000 tokens a minute


def speak(key: str, text: str) -> bytes:
    body = {
        "model": MODEL,
        "input": [{"type": "user_input", "content": [{
            "type": "text",
            "text": text,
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
    with urllib.request.urlopen(request, timeout=300) as response:
        answer = json.load(response)
    print("usage", json.dumps(answer.get("usage")), flush=True)
    parts = [part for step in answer["steps"] if step["type"] == "model_output"
             for part in step["content"] if part["type"] == "audio"]
    return base64.b64decode(parts[-1]["data"])


def main() -> None:
    done, started = 0, -float("inf")
    for name, text in json.loads(SCRIPTS.read_text(encoding="utf-8")).items():
        time.sleep(max(0.0, started + GAP_S - time.monotonic()))
        started = time.monotonic()
        try:
            audio = speak(os.environ["GEMINI_API_KEY"], text)
        except urllib.error.HTTPError as error:
            print(name, f"HTTP {error.code}: {error.read(1500).decode(errors='replace')}", flush=True)
            if error.code == 429:
                break
            continue
        except (OSError, http.client.HTTPException, LookupError, ValueError) as error:
            print(name, f"failed: {error!r}", flush=True)
            continue
        folder = pathlib.Path("out", name)
        folder.mkdir(parents=True)
        (folder / "raw.wav").write_bytes(audio)
        done += 1
        print(name, f"ok, {time.monotonic() - started:.1f} s", flush=True)
    if not done:
        raise SystemExit("nothing was voiced")


if __name__ == "__main__":
    main()

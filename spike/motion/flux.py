"""Throwaway p3c-motion-spike (never merged): paint the chained stills of spike/motion/s.json and
a.json with Cloudflare flux-1-schnell. Trimmed from spike/p3c-paint's spike/flux.py: paint only.

Usage: python -m spike.motion.flux OUT_DIR

Each scene with `image` gives stills/<story>/<scene>.jpg. A scene with `image_mid` (the overlay scenes,
painted again with the clear space in the middle instead of the upper third) also gives
<scene>_mid.jpg. At most MAX_CALLS calls in all, checked before the first one.

Reads CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID from the environment. Neither is ever printed,
and both are replaced with <redacted> in every recorded body and header, because the artifact of a
public repo is readable. Without them it writes FFmpeg test stills and says so.
"""

import base64
import hashlib
import http.client
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from pipeline.constants import FLUX_ENDPOINT, FLUX_STEPS, FLUX_STYLE_PREFIX, FLUX_TIMEOUT_S

STORIES = ("s", "a")
HERE = Path(__file__).parent
MAX_CALLS = 20  # task limit; about 58 neurons each at 4 steps, so about 1,200 of the daily 10,000
BODY_KEEP = 2000


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: object, **kwargs: object) -> None:
        return None  # a 3xx surfaces as HTTPError instead of being followed


_OPENER = urllib.request.build_opener(_NoRedirect)


def secrets() -> tuple[str, str] | None:
    token, account = os.environ.get("CLOUDFLARE_API_TOKEN", ""), os.environ.get("CLOUDFLARE_ACCOUNT_ID", "")
    return (token, account) if token and account else None


def redact(text: str, hidden: tuple[str, ...]) -> str:
    for value in hidden:
        if value:
            text = text.replace(value, "<redacted>")
    return text


def call(token: str, account: str, prompt: str, hidden: tuple[str, ...]) -> dict[str, object]:
    """One POST. Returns a record; on success it also holds the decoded image under `_image`."""
    request = urllib.request.Request(
        FLUX_ENDPOINT.format(account_id=account),
        data=json.dumps({"prompt": FLUX_STYLE_PREFIX + prompt, "steps": FLUX_STEPS}).encode("utf-8"),
        method="POST",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    started = time.perf_counter()
    record: dict[str, object] = {}
    try:
        with _OPENER.open(request, timeout=FLUX_TIMEOUT_S) as response:
            body = response.read()
            record["status"] = response.status
    except urllib.error.HTTPError as error:
        record.update(
            status=error.code,
            body=redact(error.read().decode("utf-8", "replace")[:BODY_KEEP], hidden),
            seconds=round(time.perf_counter() - started, 2),
        )
        return record
    except (OSError, http.client.HTTPException) as error:  # URLError, timeouts, resets, short reads
        record.update(
            status=None, error=redact(str(error), hidden), seconds=round(time.perf_counter() - started, 2)
        )
        return record
    record["seconds"] = round(time.perf_counter() - started, 2)
    try:
        image = base64.b64decode(json.loads(body)["result"]["image"])
    except (ValueError, KeyError, TypeError) as error:
        record["parse_error"] = redact(f"{error!r}: {body[:300]!r}", hidden)
        return record
    record["image_bytes"] = len(image)
    record["sha256_16"] = hashlib.sha256(image).hexdigest()[:16]
    record["_image"] = image
    return record


def test_still(path: Path, n: int) -> None:
    source = "testsrc2=s=1024x1024:d=1" if n % 2 else f"gradients=s=1024x1024:d=1:seed={n}:speed=0.01"
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-y", "-f", "lavfi", "-i", source]
        + ["-frames:v", "1", "-q:v", "2", str(path)],
        check=True,
        timeout=60,
    )


def plan() -> list[tuple[str, str, str]]:
    """(story, file stem, prompt) for every painting."""
    jobs = []
    for story in STORIES:
        script = json.loads((HERE / f"{story}.json").read_text(encoding="utf-8"))
        for n, scene in enumerate(script["scenes"], 1):
            data = scene["visual"]["data"]
            if "image" in data:
                jobs.append((story, str(n), data["image"]))
            if "image_mid" in data:
                jobs.append((story, f"{n}_mid", data["image_mid"]))
    assert len(jobs) <= MAX_CALLS, f"{len(jobs)} paintings planned, the limit is {MAX_CALLS}"
    return jobs


def dump(path: Path, data: dict[str, object]) -> None:
    """Rewritten after every call, so a crash or timeout still leaves what was learned."""
    path.write_text(json.dumps(data, indent=1), encoding="utf-8")


def paint(out: Path) -> int:
    found = secrets()
    token, account = found or ("", "")
    hidden = (token, account) if found else ()
    images: list[dict[str, object]] = []
    log: dict[str, object] = {
        "real_paintings": bool(found),
        "style_prefix": FLUX_STYLE_PREFIX,
        "images": images,
    }
    out.mkdir(parents=True, exist_ok=True)
    for k, (story, stem, prompt) in enumerate(plan(), 1):
        folder = out / "stills" / story
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{stem}.jpg"
        record: dict[str, object] = {"story": story, "scene": stem, "prompt": prompt}
        if found:
            record.update(call(token, account, prompt, hidden))
        image = record.pop("_image", None)
        if isinstance(image, bytes):
            path.write_bytes(image)
        else:
            test_still(path, k)
            record["fallback"] = "ffmpeg test still"
        images.append(record)
        dump(out / "flux.json", log)
    print(f"paint: real paintings {bool(found)}, {len(images)} stills")
    return 0


if __name__ == "__main__":
    raise SystemExit(paint(Path(sys.argv[1])))

"""Throwaway spike p3c-voice-samples: candidate deep male Kokoro voices, mp3 previews, length fit.

Run by .github/workflows/spike_voice.yml on branch spike/p3c-voice, never merged. Every voice speaks
four narrations through the production `synthesize()`, then gets a fit of
seconds = syllables / rate + full_stops * pause and the constants p3c-contracts-voice would lock.
`python spike/voice_samples.py --self-check` runs the counting and fit checks without Kokoro.
"""

import argparse
import json
import math
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# sha256 at VOICE_REPO_REVISION, from .harness/handoffs/p3c-plan.md "Voice". af_heart is the control:
# its sample-65s spoke in 69.5 s in render run 43873059742, so its row shows whether this spike
# measures what a render does.
VOICE_HASHES = {
    "af_heart": "0ab5709b8ffab19bfd849cd11d98f75b60af7733253ad0d67b12382a102cb4ff",
    "am_fenrir": "98e507eca1db08230ae3b6232d59c10aec9630022d19accac4f5d12fcec3c37a",
    "am_michael": "9a443b79a4b22489a5b0ab7c651a0bcd1a30bef675c28333f06971abbd47bd37",
    "am_onyx": "e8452be16cd0f6da7b4579eaf7b1e4506e92524882053d86d72b96b9a7fed584",
    "am_puck": "dd1d8973f4ce4b7d8ae407c77a435f485dabc052081b80ea75c4f30b84f36223",
    "am_echo": "8bcfdc852bc985fb45c396c561e571ffb9183930071f962f1b50df5c97b161e8",
    "am_eric": "ada66f0eefff34ec921b1d7474d7ac8bec00cd863c170f1c534916e9b8212aae",
    "am_liam": "c82550757ddb31308b97f30040dda8c2d609a9e2de6135848d0a948368138518",
    "bm_george": "f1bc812213dc59774769e5c80004b13eeb79bd78130b11b2d7f934542dab811b",
    "bm_fable": "d44935f3135257a9064df99f007fc1342ff1aa767552b4a4fa4c3b2e6e59079c",
    "bm_lewis": "b5204750dcba01029d2ac9cec17aec3b20a6d64073c579d694a23cb40effbd0e",
    "bm_daniel": "fc3fce4e9c12ed4dbc8fa9680cfe51ee190a96444ce7c3ad647549a30823fc5d",
}
SCRIPTS = {
    "sample-65s": "queue/approved/sample-65s.json",
    "demo-data": "tests/fixtures/scripts/demo-data.json",
}
PLAIN_TEXTS = {"short-words": "spike/short-words.txt", "long-words": "spike/long-words.txt"}
REAL = tuple(SCRIPTS)  # word rates and stop density come from real scripts, not the two extremes
PREVIEW_TEXT, PREVIEW_S = "sample-65s", 25
MIN_S, TARGET_S, MAX_S = 62.0, 65.0, 90.0

_ONES = (
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen"
).split()
_TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
_SCALES = ((10**9, "billion"), (10**6, "million"), (1000, "thousand"), (100, "hundred"))
_NUMBER = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")
_VOWEL_GROUP = re.compile(r"[aeiouy]+")
_FULL_STOP = re.compile(r"[.!?]+(?!\d)")
_COMMA = re.compile(r",(?!\d)")


def _below_100(n: int) -> str:
    if n < 20:
        return _ONES[n]
    return _TENS[n // 10] + (f"-{_ONES[n % 10]}" if n % 10 else "")


def _cardinal(n: int) -> str:
    for size, name in _SCALES:
        if n >= size:
            head, rest = divmod(n, size)
            return f"{_cardinal(head)} {name}" + (f" {_cardinal(rest)}" if rest else "")
    return _below_100(n)


def spoken_number(token: str) -> str:
    """Digits as Kokoro reads them: years in pairs ("1997" -> nineteen ninety-seven), else cardinal."""
    whole, _, frac = token.replace(",", "").partition(".")
    n = int(whole)
    if "," not in token and not frac and len(whole) == 4 and (1100 <= n <= 1999 or 2010 <= n):
        hi, lo = divmod(n, 100)
        tail = "hundred" if lo == 0 else f"oh {_ONES[lo]}" if lo < 10 else _below_100(lo)
        return f"{_below_100(hi)} {tail}"
    words = _cardinal(n)
    return words + (" point " + " ".join(_ONES[int(d)] for d in frac) if frac else "")


def syllables(text: str) -> int:
    """Vowel groups ([aeiouy]+) per whitespace word, at least 1 for a word with a letter."""
    spoken = _NUMBER.sub(lambda m: spoken_number(m.group()), text).lower()
    return sum(
        max(1, len(_VOWEL_GROUP.findall(word))) for word in spoken.split() if re.search("[a-z]", word)
    )


def counts(text: str) -> dict[str, int]:
    return {
        "words": len(text.split()),
        "syllables": syllables(text),
        "full_stops": len(_FULL_STOP.findall(text)),
        "commas": len(_COMMA.findall(text)),
    }


def fit(rows: list[dict[str, float]]) -> tuple[float, float]:
    """Least squares, no intercept: seconds = a * syllables + b * full_stops. Returns (a, b)."""
    ss = sum(r["syllables"] ** 2 for r in rows)
    sp = sum(r["syllables"] * r["full_stops"] for r in rows)
    pp = sum(r["full_stops"] ** 2 for r in rows)
    st = sum(r["syllables"] * r["seconds"] for r in rows)
    pt = sum(r["full_stops"] * r["seconds"] for r in rows)
    det = ss * pp - sp * sp
    return (st * pp - sp * pt) / det, (ss * pt - sp * st) / det


def proposal(rows: list[dict[str, float]]) -> dict[str, object]:
    """Fitted rate and pause, plus the constants they imply, rounded inwards like constants.py."""
    a, b = fit(rows)
    real = [r for r in rows if r["text"] in REAL]
    wpm = 60 * sum(r["words"] for r in real) / sum(r["seconds"] for r in real)
    density = sum(r["full_stops"] for r in real) / sum(r["syllables"] for r in real)
    per_syllable = a + density * b  # seconds per syllable at the real scripts' full-stop density
    return {
        "syllables_per_minute": round(60 / a, 1),
        "pause_s": round(b, 3),
        "residuals_s": {
            r["text"]: round(r["seconds"] - a * r["syllables"] - b * r["full_stops"], 2) for r in rows
        },
        "SPEECH_WPM": round(wpm),
        "TIKTOK_WORDS": (math.ceil(MIN_S * round(wpm) / 60), math.floor(MAX_S * round(wpm) / 60)),
        "TARGET_WORDS": round(TARGET_S * round(wpm) / 60),
        "syllable_range": (math.ceil(MIN_S / per_syllable), math.floor(MAX_S / per_syllable)),
        "target_syllables": round(TARGET_S / per_syllable),
    }


def load_texts() -> dict[str, str]:
    from pipeline.schema import Script

    texts = {
        name: Script.model_validate_json((ROOT / path).read_text(encoding="utf-8")).narration_text()
        for name, path in SCRIPTS.items()
    }
    for name, path in PLAIN_TEXTS.items():
        texts[name] = (ROOT / path).read_text(encoding="utf-8").strip()
    return texts


def run_voice(voice: str, texts: dict[str, str], speed: float, out: Path, cache: Path) -> list[dict]:
    from pipeline.voice import kokoro

    kokoro.VOICE_FILE_SHA256[f"voices/{voice}.pt"] = VOICE_HASHES[voice]
    kokoro.VOICE_LANG_CODE = voice[0]  # "a" American, "b" British
    rows = []
    for name, text in texts.items():
        wav = out / f"{voice}-{name}.wav"
        started = time.monotonic()
        kokoro.synthesize(text, wav, cache, voice=voice, speed=speed)
        rows.append({"text": name, "seconds": round(kokoro.check_wav(wav), 2),
                     "synth_s": round(time.monotonic() - started, 1), **counts(text)})
        if name == PREVIEW_TEXT:
            subprocess.run(
                ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(wav),
                 "-t", str(PREVIEW_S), "-codec:a", "libmp3lame", "-q:a", "3", str(out / f"{voice}.mp3")],
                check=True, timeout=120,
            )
        wav.unlink()
    return rows


def table(results: dict[str, dict]) -> str:
    lines = [
        "| Voice | " + " | ".join(f"{t} s" for t in [*SCRIPTS, *PLAIN_TEXTS]) + " | wpm | syll/min | pause s "
        "| max abs residual s | TIKTOK_WORDS | TARGET_WORDS | syllable range | target syll |",
        "|---" * 13 + "|",
    ]
    for voice, result in results.items():
        if "error" in result:
            lines.append(f"| {voice} | failed: {result['error'][:120]} |" + " |" * 11)
            continue
        p, secs = result["proposal"], [str(r["seconds"]) for r in result["rows"]]
        worst = max(abs(v) for v in p["residuals_s"].values())
        lines.append(
            f"| {voice} | " + " | ".join(secs) + f" | {p['SPEECH_WPM']} | {p['syllables_per_minute']} "
            f"| {p['pause_s']} | {worst} | {p['TIKTOK_WORDS']} | {p['TARGET_WORDS']} "
            f"| {p['syllable_range']} | {p['target_syllables']} |"
        )
    return "\n".join(lines) + "\n"


def text_table(texts: dict[str, str]) -> str:
    lines = ["| Text | words | syllables | full stops | commas |", "|---|---|---|---|---|"]
    for name, text in texts.items():
        lines.append(f"| {name} | " + " | ".join(str(v) for v in counts(text).values()) + " |")
    return "\n".join(lines) + "\n"


def self_check() -> None:
    assert spoken_number("1997") == "nineteen ninety-seven"
    assert spoken_number("1905") == "nineteen oh five"
    assert spoken_number("2005") == "two thousand five"
    assert spoken_number("3,219") == "three thousand two hundred nineteen"
    assert spoken_number("3.5") == "three point five"
    assert syllables("The cat sat.") == 3
    assert syllables("Mysterious, in 1997!") == 3 + 1 + 8  # y-e-iou, i, i-e-ee i-e-y-e-e
    assert counts("It was 3.5 km. Then, by 3,219 people! Done") == {
        "words": 9, "syllables": syllables("It was 3.5 km. Then, by 3,219 people! Done"),
        "full_stops": 2, "commas": 1,
    }
    rows = [{"text": t, "syllables": s, "full_stops": p, "seconds": s / 4 + p * 0.5, "words": s}
            for t, s, p in [("sample-65s", 260, 30), ("demo-data", 240, 20), ("x", 200, 22), ("y", 400, 15)]]
    a, b = fit(rows)
    assert abs(a - 0.25) < 1e-9 and abs(b - 0.5) < 1e-9
    assert proposal(rows)["syllables_per_minute"] == 240.0
    print("self-check passed")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path, nargs="?")
    parser.add_argument("--speed", type=float, default=0.9)
    parser.add_argument("--voices", default=",".join(VOICE_HASHES))
    parser.add_argument("--cache-dir", type=Path, default=ROOT / ".cache/models")
    parser.add_argument("--self-check", action="store_true")
    args = parser.parse_args()
    if args.self_check:
        self_check()
        return
    args.out.mkdir(parents=True, exist_ok=True)
    texts = load_texts()
    results: dict[str, dict] = {}
    for voice in args.voices.split(","):
        try:
            rows = run_voice(voice, texts, args.speed, args.out, args.cache_dir)
            results[voice] = {"rows": rows, "proposal": proposal(rows)}
        except Exception as err:  # one failing voice (e.g. a "b" G2P problem) must not lose the rest
            results[voice] = {"error": f"{type(err).__name__}: {err}"}
        print(voice, "error" if "error" in results[voice] else "ok", flush=True)
    (args.out / "results.json").write_text(json.dumps({"speed": args.speed, "voices": results}, indent=2))
    report = f"# Voice samples at speed {args.speed}\n\n" + text_table(texts) + "\n" + table(results)
    (args.out / "table.md").write_text(report, encoding="utf-8")
    print(report)
    if all("error" in r for r in results.values()):
        sys.exit("every voice failed")


if __name__ == "__main__":
    main()

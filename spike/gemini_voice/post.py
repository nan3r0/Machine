"""Spike: out/raw.wav -> out/voice.wav (1.25x, no pause over MAX_PAUSE) and out/words.json."""

import json
import pathlib
import re
import subprocess
import sys
import wave

import numpy as np

SPEED, MAX_PAUSE = 1.25, 1.15  # the cap is 1.2 s; the margin covers how the quiet is measured
OUT = pathlib.Path("out")


def trim(audio: np.ndarray, rate: int) -> np.ndarray:
    """Cut the middle out of every quiet run (under -38 dB of the peak) longer than MAX_PAUSE."""
    step = rate // 200
    blocks = [audio[i:i + step] for i in range(0, len(audio), step)]
    loud = np.abs(audio).max() * 10 ** (-38 / 20)
    keep = int(MAX_PAUSE * rate / step)
    kept, quiet = [], []
    for block in [*blocks, None]:
        if block is not None and np.abs(block).max() < loud:
            quiet.append(block)
            continue
        if len(quiet) > keep:
            print(f"trimmed a {len(quiet) * step / rate:.2f} s pause")
            quiet = quiet[:keep // 2] + quiet[-(keep - keep // 2):]
        kept += quiet
        quiet = []
        if block is not None:
            kept.append(block)
    return np.concatenate(kept)


def main() -> None:
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-n", "-i", str(OUT / "raw.wav"),
                    "-af", f"atempo={SPEED}", "-ac", "1", "-c:a", "pcm_s16le", str(OUT / "tempo.wav")], check=True)
    with wave.open(str(OUT / "tempo.wav"), "rb") as source:
        rate = source.getframerate()
        audio = np.frombuffer(source.readframes(source.getnframes()), np.int16)
    trimmed = trim(audio.astype(np.int32), rate).astype(np.int16)
    with wave.open(str(OUT / "voice.wav"), "wb") as target:
        target.setnchannels(1)
        target.setsampwidth(2)
        target.setframerate(rate)
        target.writeframes(trimmed.tobytes())
    print(f"voice.wav {len(trimmed) / rate:.2f} s")
    if "--no-align" in sys.argv:
        return
    sys.path.insert(0, ".")
    from pipeline.voice.align import align_words
    from sample import TEXT

    text = " ".join(re.sub(r"<[a-z ]+>", " ", TEXT).split())
    words = align_words(OUT / "voice.wav", text, pathlib.Path(".cache/models"))
    (OUT / "words.json").write_text(json.dumps([w.model_dump() for w in words]), encoding="utf-8")
    print("aligned", len(words), "words")
    # alignment forces every word, so a transcription is what shows a skipped one
    import stable_whisper

    model = stable_whisper.load_model("small.en", device="cpu", download_root=".cache/models")
    print("HEARD:", model.transcribe(str(OUT / "voice.wav"), verbose=None).text)


if __name__ == "__main__":
    main()

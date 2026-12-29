"""Spike: out/<id>/raw.wav -> voice.wav (1.25x, no pause over MAX_PAUSE) and result.json."""

import json
import pathlib
import subprocess
import sys
import traceback
import wave

import numpy as np

SPEED, MAX_PAUSE = 1.25, 1.15  # the cap is 1.2 s; the margin covers how the quiet is measured
MIN_RUN_S = 0.1  # shorter quiet runs are not reported
SCRIPTS = pathlib.Path(__file__).with_name("scripts.json")


def trim(audio: np.ndarray, rate: int) -> tuple[np.ndarray, list[tuple[float, float, float]]]:
    """Cut the middle out of every quiet run (under -38 dB of the peak) longer than MAX_PAUSE.

    Also returns every quiet run as (start in the trimmed audio, seconds before, seconds after)."""
    step = rate // 200
    blocks = [audio[i:i + step] for i in range(0, len(audio), step)]
    loud = np.abs(audio).max() * 10 ** (-38 / 20)
    keep = int(MAX_PAUSE * rate / step)
    kept, quiet, runs, size = [], [], [], 0
    for block in [*blocks, None]:
        if block is not None and np.abs(block).max() < loud:
            quiet.append(block)
            continue
        before = sum(map(len, quiet)) / rate
        if len(quiet) > keep:
            quiet = quiet[:keep // 2] + quiet[-(keep - keep // 2):]
        after = sum(map(len, quiet)) / rate
        if before >= MIN_RUN_S:
            runs.append((round(size / rate, 3), round(before, 3), round(after, 3)))
        for piece in quiet if block is None else [*quiet, block]:
            kept.append(piece)
            size += len(piece)
        quiet = []
    return np.concatenate(kept), runs


def measure(folder: pathlib.Path, text: str, align: bool) -> None:
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-n", "-i", str(folder / "raw.wav"),
                    "-af", f"atempo={SPEED}", "-ac", "1", "-c:a", "pcm_s16le", str(folder / "tempo.wav")],
                   check=True)
    with wave.open(str(folder / "tempo.wav"), "rb") as source:
        rate = source.getframerate()
        audio = np.frombuffer(source.readframes(source.getnframes()), np.int16)
    trimmed, runs = trim(audio.astype(np.int32), rate)
    with wave.open(str(folder / "voice.wav"), "wb") as target:
        target.setnchannels(1)
        target.setsampwidth(2)
        target.setframerate(rate)
        target.writeframes(trimmed.astype(np.int16).tobytes())
    result = {"tempo_s": len(audio) / rate, "voice_s": len(trimmed) / rate, "runs": runs}
    save = folder / "result.json"
    save.write_text(json.dumps(result), encoding="utf-8")
    print(folder.name, f"{result['voice_s']:.2f} s", flush=True)
    if not align:
        return
    # alignment forces every word, so a transcription is what shows a skipped one; it goes first,
    # because a skipped word is also what can make the alignment fail
    import stable_whisper

    model = stable_whisper.load_model("small.en", device="cpu", download_root=".cache/models")
    result["heard"] = model.transcribe(str(folder / "voice.wav"), verbose=None).text
    save.write_text(json.dumps(result), encoding="utf-8")
    print("HEARD:", result["heard"], flush=True)

    sys.path.insert(0, ".")
    from pipeline.voice.align import align_words

    plain = " ".join(text.replace("<long pause>", " ").split())
    words = align_words(folder / "voice.wav", plain, pathlib.Path(".cache/models"))
    result["words"] = [w.model_dump() for w in words]
    save.write_text(json.dumps(result), encoding="utf-8")


def main() -> None:
    failed = False
    for name, text in json.loads(SCRIPTS.read_text(encoding="utf-8")).items():
        folder = pathlib.Path("out", name)
        if not (folder / "raw.wav").exists():
            print(name, "was not voiced", flush=True)
            continue
        try:
            measure(folder, text, "--no-align" not in sys.argv)
        except Exception:  # one bad script must not lose the others
            traceback.print_exc()
            failed = True
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

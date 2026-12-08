"""Kokoro CPU voice: narration text to a mono voice.wav (task p1-tts-kokoro).

Heavy libraries (`kokoro`, `torch`) are imported inside functions, never at module top, so this
module imports on a machine without them.
"""

import bisect
import hashlib
import wave
from pathlib import Path
from typing import Any

import numpy as np

from pipeline.constants import (
    GAP_CAP_S,
    SILENCE_NOISE_DB,
    SPEECH_QUESTION_PAUSE_S,
    SPEECH_SENTENCE_PAUSE_S,
    VOICE_CUT_SNAP_S,
    VOICE_FILE_SHA256,
    VOICE_LANG_CODE,
    VOICE_MIN_PEAK,
    VOICE_NAME,
    VOICE_REPO_ID,
    VOICE_REPO_REVISION,
    VOICE_SAMPLE_RATE,
    VOICE_SPEED,
)
from pipeline.script.validate import sentence_pauses


class VoiceError(RuntimeError):
    """Voice synthesis failed. The run must stop; it never continues with a bad wav."""


def synthesize(
    text: str,
    out_path: Path,
    cache_dir: Path,
    voice: str = VOICE_NAME,
    speed: float = VOICE_SPEED,
    sentence_pause_s: float = SPEECH_SENTENCE_PAUSE_S,
    question_pause_s: float = SPEECH_QUESTION_PAUSE_S,
) -> Path:
    """Speak `text` with Kokoro and write a mono 16-bit wav at VOICE_SAMPLE_RATE to `out_path`.

    Model weights and voices download once into `cache_dir` (used as the Hugging Face cache), so
    the caller can cache that folder between runs. Returns `out_path`.

    Weights are pinned: each of `config.json`, `kokoro-v1_0.pth` and `voices/<voice>.pt` comes from
    `hf_hub_download(VOICE_REPO_ID, <repo path>, revision=VOICE_REPO_REVISION, cache_dir=cache_dir)`,
    and all three sha256 hashes must equal their VOICE_FILE_SHA256 entries before anything from
    kokoro is constructed. Kokoro is then given the local paths, so it never downloads by itself
    without the revision: `KPipeline(lang_code=VOICE_LANG_CODE, model=KModel(config=..., model=...))`,
    called once with the whole text, the voice `.pt` path and `speed`. One call matters: Kokoro
    picks its style row by phoneme count, so per-sentence calls speak about 1.6 times slower.
    Kokoro barely pauses at a sentence end, so after each sentence but the last of
    `validate.sentence_pauses(text, sentence_pause_s, question_pause_s)` its pause is spliced in
    as zero samples, placed from the Results' token timestamps (no sample dropped or repeated).
    The gap is capped: Kokoro's own near-silence at the cut (below SILENCE_NOISE_DB, both sides,
    across a Result boundary too) plus the inserted zeros stays within GAP_CAP_S, and nothing is
    inserted where Kokoro's gap alone reaches it. The length model in validate.py predicts every
    pause in full; the cap trims little. Text with one sentence needs no tokens.

    The only heavy imports, made inside this function, are `from huggingface_hub import
    hf_hub_download` and `from kokoro import KModel, KPipeline`; torch is not imported directly
    (Kokoro's audio converts with numpy). Kokoro loads on every call, never cached at module level.
    The non-heavy tests replace both modules in `sys.modules` and rely on this.

    Raises VoiceError for blank text or a voice with no `voices/<voice>.pt` entry in
    VOICE_FILE_SHA256, both checked before kokoro or torch is imported and before any download;
    also for a hash mismatch, any Kokoro failure, or output that
    `check_wav` rejects. On any error no file is left at `out_path`. No retry.
    """
    if not text.strip():
        raise VoiceError("narration text is blank")
    voice_file = f"voices/{voice}.pt"
    repo_files = ["config.json", "kokoro-v1_0.pth", voice_file]
    if voice_file not in VOICE_FILE_SHA256:
        raise VoiceError(f"voice {voice!r} has no pinned hash in VOICE_FILE_SHA256")
    try:
        paths = _download_pinned(repo_files, cache_dir)
        parts = sentence_pauses(text, sentence_pause_s, question_pause_s)
        _write_speech(text, parts, out_path, paths, voice_file, speed)
        check_wav(out_path)
    except Exception as err:
        out_path.unlink(missing_ok=True)
        if isinstance(err, VoiceError):
            raise
        raise VoiceError(f"Kokoro voice failed: {err}") from err
    return out_path


def _download_pinned(repo_files: list[str], cache_dir: Path) -> dict[str, str]:
    """Download each repo file at VOICE_REPO_REVISION and check its sha256. Returns local paths."""
    from huggingface_hub import hf_hub_download

    paths = {}
    for repo_path in repo_files:
        local = hf_hub_download(
            VOICE_REPO_ID, repo_path, revision=VOICE_REPO_REVISION, cache_dir=cache_dir
        )
        digest = hashlib.sha256(Path(local).read_bytes()).hexdigest()
        if digest != VOICE_FILE_SHA256[repo_path]:
            raise VoiceError(f"{repo_path} does not match its pinned sha256")
        paths[repo_path] = local
    return paths


def _write_speech(
    text: str,
    parts: list[tuple[str, float]],
    out_path: Path,
    paths: dict[str, str],
    voice_file: str,
    speed: float,
) -> None:
    from kokoro import KModel, KPipeline

    model = KModel(config=paths["config.json"], model=paths["kokoro-v1_0.pth"])
    pipeline = KPipeline(lang_code=VOICE_LANG_CODE, model=model)
    results = [
        result
        for result in pipeline(text, voice=paths[voice_file], speed=speed)
        if result.audio is not None
    ]
    audios = [result.audio.numpy() for result in results]
    if not audios:
        raise VoiceError("Kokoro produced no audio")
    joined = np.concatenate(audios)
    cuts = _pause_cuts(text, parts, results, audios) if any(p for _, p in parts) else []
    samples = np.clip(_splice(joined, _capped(joined, cuts)), -1.0, 1.0)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(VOICE_SAMPLE_RATE)
        wav.writeframes((samples * 32767).astype("<i2").tobytes())


def _pause_cuts(
    text: str, parts: list[tuple[str, float]], results: list[Any], audios: list[np.ndarray]
) -> list[tuple[int, int]]:
    """Where each pause goes: (sample position in all Results' audio joined, pause in samples).

    A pause follows the last token whose text ends at or before its sentence's end in `text`.
    Tokens are found with str.find walking forward; one misaki rewrote is not found and skipped.
    A sentence end no found token reaches gets its pause at the start of the first Result.
    """
    token_ends: list[int] = []
    token_at: list[tuple[int, int]] = []
    cursor = 0
    for r, result in enumerate(results):
        for t, token in enumerate(result.tokens or []):
            found = text.find(token.text, cursor)
            if found >= 0:
                cursor = found + len(token.text)
                token_ends.append(cursor)
                token_at.append((r, t))
    starts = np.cumsum([0, *map(len, audios)])
    cuts, pos = [], 0
    for sentence, pause in parts:
        pos = text.find(sentence, pos) + len(sentence)
        if not pause:
            continue
        last = bisect.bisect_right(token_ends, pos) - 1
        r, t = token_at[last] if last >= 0 else (0, -1)
        at = _cut_at(results[r].tokens, t, audios[r]) if t >= 0 else 0
        cuts.append((int(starts[r]) + at, round(pause * VOICE_SAMPLE_RATE)))
    return cuts


def _cut_at(tokens: list[Any], t: int, audio: np.ndarray) -> int:
    """Sample position for a pause after token `t` of a Result with `tokens` and `audio`.

    After the Result's last token the pause follows the whole Result. Otherwise it goes at the
    token's end_ts (or the nearest earlier timed token's; with none, the Result's start), moved to
    the quietest sample within VOICE_CUT_SNAP_S so the cut does not click.
    """
    if t == len(tokens) - 1:
        return len(audio)
    timed = [token.end_ts for token in tokens[: t + 1] if token.end_ts is not None]
    if not timed:
        return 0
    # ponytail: nearest-quiet-sample snap, no crossfade; add a short fade if the audition hears clicks.
    centre, snap = round(float(timed[-1]) * VOICE_SAMPLE_RATE), round(VOICE_CUT_SNAP_S * VOICE_SAMPLE_RATE)
    low = min(max(centre - snap, 0), len(audio))
    high = min(max(centre + snap + 1, 0), len(audio))
    if low >= high:
        return low
    return low + int(np.argmin(np.abs(audio[low:high])))


def _capped(audio: np.ndarray, cuts: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Each cut's pause, cut back so it plus Kokoro's own gap there stays within GAP_CAP_S.

    Kokoro's gap is the run of contiguous samples below the SILENCE_NOISE_DB floor on both sides
    of the cut, measured on `audio` before any zeros go in.
    """
    loud = np.flatnonzero(np.abs(audio) >= 10 ** (SILENCE_NOISE_DB / 20))
    cap = round(GAP_CAP_S * VOICE_SAMPLE_RATE)
    capped = []
    for at, pause in cuts:
        i = int(np.searchsorted(loud, at))
        end = int(loud[i]) if i < len(loud) else len(audio)
        start = int(loud[i - 1]) + 1 if i > 0 else 0
        capped.append((at, max(0, min(pause, cap - (end - start)))))
    return capped


def _splice(audio: np.ndarray, cuts: list[tuple[int, int]]) -> np.ndarray:
    """`audio` with each cut's zero samples inserted before its position."""
    pieces, start = [], 0
    for at, zeros in sorted(cuts):
        pieces += [audio[start:at], np.zeros(zeros, dtype=np.float32)]
        start = at
    pieces.append(audio[start:])
    return np.concatenate(pieces)


def check_wav(path: Path) -> float:
    """Return the duration in seconds of a usable voice wav.

    Raises VoiceError if the file is missing, has no samples, is not mono, is not at
    VOICE_SAMPLE_RATE, or is silent (peak amplitude below VOICE_MIN_PEAK, full scale 1.0).
    """
    try:
        with wave.open(str(path), "rb") as wav:
            channels, width = wav.getnchannels(), wav.getsampwidth()
            rate, frames = wav.getframerate(), wav.getnframes()
            data = wav.readframes(frames)
    except (OSError, EOFError, wave.Error) as err:
        raise VoiceError(f"cannot read {path}: {err}") from err
    if channels != 1 or rate != VOICE_SAMPLE_RATE or width != 2:
        raise VoiceError(f"{path} is not mono 16-bit at {VOICE_SAMPLE_RATE} Hz")
    if frames == 0:
        raise VoiceError(f"{path} has no samples")
    peak = np.abs(np.frombuffer(data, dtype="<i2").astype(np.float64)).max() / 32768
    if peak < VOICE_MIN_PEAK:
        raise VoiceError(f"{path} is silent (peak {peak:.4f})")
    return frames / rate

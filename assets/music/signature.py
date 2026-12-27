"""The channel's signature tune: pizzicato strings and a light marimba at 100 BPM, synthesized here, so
no licence applies. The build-up, music cuts and vibraphone chords follow the narration: the reveals are
the longest pauses after the last question (at most two, at least 10 s apart), and the build-up runs
from that question to the first one.

Usage: python signature.py <word timings.json> <video seconds> <out.wav>
"""

import json
import sys
import wave
from pathlib import Path

import numpy as np

SR = 48_000
BEAT = 60 / 100
PAUSE_S = 0.9  # a gap between two sentences this long is a deliberate beat
MAX_REVEALS = 2
MIN_REVEAL_SPACING_S = 10.0  # two chords closer than this sound like one stumble
CHORDS = [  # Am Dm E Am F G E7 Am
    (45, 57, 60, 64), (38, 57, 62, 65), (40, 56, 59, 64), (45, 57, 60, 64),
    (41, 57, 60, 65), (43, 55, 59, 62), (40, 56, 59, 62), (45, 57, 60, 64),
]
# marimba phrases as (eighth, chord tone): they answer each other, then a bar rests
PHRASES = [
    [(0, 1), (3, 2), (4, 3), (6, 2)],
    [(1, 3), (2, 2), (5, 1)],
    [(0, 2), (2, 3), (3, 2), (4, 1), (7, 2)],
    [],
]


def cues(words):
    """(build start, [(cut start, voice resumes)]) from [{"word", "start", "end"}]."""
    sentences, first = [], 0
    for i, w in enumerate(words):
        if w["word"].rstrip("\"'").endswith((".", "?", "!")) or i == len(words) - 1:
            sentences.append((words[first]["start"], w["end"], "?" in w["word"]))
            first = i + 1
    pairs = list(zip(sentences, sentences[1:], strict=False))
    hook_end = next((i for i, (a, b) in enumerate(pairs) if b[0] - a[1] >= PAUSE_S), 0)
    last_question = max((i for i, (a, _) in enumerate(pairs) if a[2]), default=hook_end)
    beats = [(b[0] - a[1], b[0]) for i, (a, b) in enumerate(pairs)
             if i > last_question and b[0] - a[1] >= PAUSE_S]
    reveals = []
    for _, start in sorted(beats, reverse=True):  # longest beat first
        if len(reveals) < MAX_REVEALS and all(abs(start - kept) >= MIN_REVEAL_SPACING_S for kept in reveals):
            reveals.append(start)
    reveals.sort()
    if not reveals:
        return None, []
    asked = pairs[last_question][0][2]
    build = pairs[last_question][1][0] if asked else max(reveals[0] - 8.0, 0.0)
    return build, [(resume - 0.65, resume - 0.05) for resume in reveals]


def hz(note):
    return 440.0 * 2 ** ((note - 69) / 12)


def clock(seconds):
    return np.arange(int(seconds * SR)) / SR


class Tune:
    def __init__(self, seconds):
        self.seconds = seconds
        self.rng = np.random.default_rng(11)  # seeded: the tune is the same on every video
        self.out = np.zeros((int(SR * seconds), 2))

    def add(self, at, sig, pan):
        a = int(at * SR)
        b = min(a + len(sig), len(self.out))
        if a < len(self.out):
            self.out[a:b, 0] += sig[: b - a] * (1 - pan)
            self.out[a:b, 1] += sig[: b - a] * pan

    def pizz(self, note, secs=0.6, ring=0.955):
        period = int(round(SR / hz(note)))
        n = int(secs * SR)
        line = np.convolve(self.rng.uniform(-1, 1, period), np.ones(6) / 6, mode="same")
        line -= line.mean()
        blocks = [line]
        for _ in range(n // period):
            line = ring * 0.5 * (line + np.roll(line, 1))
            blocks.append(line)
        sig = np.concatenate(blocks)[:n]
        return sig * np.clip((n - np.arange(n)) / (0.03 * SR), 0, 1) / (np.abs(sig).max() + 1e-9)

    def shaker(self):
        noise = np.diff(self.rng.standard_normal(int(0.05 * SR) + 1))
        return noise * np.exp(-np.arange(len(noise)) / (0.012 * SR))

    def bars(self):
        for bar in range(int(self.seconds / (4 * BEAT)) + 1):
            start, chord = bar * 4 * BEAT, CHORDS[bar % 8]
            for beat, note in ((0, chord[0]), (2, chord[0] + 7)):
                self.add(start + beat * BEAT, 0.9 * self.pizz(note, 0.7, 0.97), 0.45)
            for beat in (1, 3):
                for k, note in enumerate(chord[1:]):
                    self.add(start + beat * BEAT + 0.008 * k, 0.32 * self.pizz(note), 0.3)
            if bar >= 1:
                for eighth, tone in PHRASES[(bar + bar // 8) % 4]:
                    at = start + eighth * BEAT / 2
                    self.add(at, 0.42 * marimba(chord[tone] + 12), 0.68)

    def build_up(self, start, end):
        at = start
        while at < end:
            rise = (at - start) / (end - start)
            self.add(at, (0.05 + 0.14 * rise) * self.shaker(), 0.65)
            if int(round((at - start) / (BEAT / 4))) % 2 == 0:
                u = clock(0.08)
                block = np.sin(2 * np.pi * 950.0 * u) * np.exp(-u / 0.012)
                self.add(at, (0.12 + 0.25 * rise) * block, 0.35)
            at += BEAT / (4 if rise > 0.5 else 2)

    def reveal(self, cuts):
        """Silence the music at each cut, then ring a chord as the voice resumes."""
        t = np.arange(len(self.out)) / SR
        for a, b in cuts:
            gain = np.clip((a - t) / 0.05, 0, 1) + np.clip((t - (b + 1.2)) / 1.0, 0, 1)
            self.out *= gain[:, None]
        for _, b in cuts:
            for i, note in enumerate((69, 72, 76, 81)):
                self.add(b - 0.12 + 0.015 * i, 0.3 * vibraphone(note), 0.3 + 0.13 * i)

    def save(self, path):
        t = np.arange(len(self.out)) / SR
        fade = np.clip(t / 0.5, 0, 1) * np.clip((self.seconds - t) / 2.0, 0, 1)
        self.out *= fade[:, None]
        self.out *= 0.5 / np.abs(self.out).max()
        with wave.open(path, "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes((self.out * 32767).astype("<i2").tobytes())


def marimba(note, secs=0.7):
    u = clock(secs)
    f = hz(note)
    sig = np.sin(2 * np.pi * f * u) * np.exp(-u / 0.22)
    sig += 0.25 * np.sin(2 * np.pi * 3.93 * f * u) * np.exp(-u / 0.035)
    return sig * np.clip(u / 0.004, 0, 1) * np.clip((secs - u) / 0.05, 0, 1)


def vibraphone(note, secs=2.4):
    u = clock(secs)
    f = hz(note)
    sig = np.sin(2 * np.pi * f * u) + 0.12 * np.sin(2 * np.pi * 4 * f * u) * np.exp(-u / 0.2)
    sig *= np.exp(-u / 0.9) * (1 + 0.25 * np.sin(2 * np.pi * 5.5 * u))
    return sig * np.clip(u / 0.005, 0, 1) * np.clip((secs - u) / 0.2, 0, 1)


def main(timings, seconds, out):
    build, cuts = cues(json.loads(Path(timings).read_text(encoding="utf-8")))
    tune = Tune(float(seconds))
    tune.bars()
    if cuts:
        tune.build_up(build, cuts[0][0])
        tune.reveal(cuts)
    tune.save(out)
    print("build", build, "cuts", [(round(a, 2), round(b, 2)) for a, b in cuts])


if __name__ == "__main__":
    main(*sys.argv[1:4])

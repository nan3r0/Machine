"""Smoke test for the act spike (task p3h-spike-act, wave 1 of .harness/handoffs/p3h-plan.md).

Interface the spike keeps (the only names this test touches), all in `spike.act.act` unless named:
- `OUTFITS` (3 names), `STAGES` (2 names), `POSES` (6 names, "sit" and "run" among them).
- `frame(outfit, stage, cues, timings, t) -> np.ndarray`: shape (HEIGHT, WIDTH, 3), uint8. `cues` is
  the director's cue list `[(word_index, action)]`, an action being a name in POSES; `timings` are the
  voice's `WordTiming`s. An action starts at its word's onset, never by hand timing; the mouth changes
  at word onsets. An action not in POSES raises ValueError. A pure function of its arguments: any
  noise (grain, blink) is seeded, never random per call, and grain is the same in R, G and B.
- `kf(t, keys) -> float`: keyframes `[(time, value, ease)]` in time order, `ease` ("linear", "out",
  "back", "elastic") shaping the segment that ends at that key. Exact at each key time, held before
  the first key and after the last.
- `ik(root, target, l1, l2) -> (elbow, hand)`: two-bone arm. The hand reaches a reachable target; an
  unreachable one gets the arm stretched straight towards it. Bone lengths are kept.
- `spike.act.look.PALETTE`: dict of colour name to RGB, the one place every colour comes from, read
  when a frame renders.

No FFmpeg, no Kokoro: timings are built here. Spike code is imported inside each test.
"""

import importlib
import math
from types import ModuleType

import numpy as np
import pytest

from pipeline import constants as c
from pipeline.schema import WordTiming

STEP = 0.4
GREY = (128, 128, 128)


def act() -> ModuleType:
    return importlib.import_module("spike.act.act")


def timings(indices: range | list[int]) -> list[WordTiming]:
    return [WordTiming(word=f"w{i}", start=i * STEP, end=i * STEP + 0.3) for i in indices]


WORDS = timings(range(30))


def same(a: np.ndarray, b: np.ndarray) -> bool:
    return bool(np.array_equal(a, b))


def test_every_outfit_and_stage_renders_a_full_frame() -> None:
    m = act()
    assert len(m.OUTFITS) == 3 and len(m.STAGES) == 2
    frames = {(o, s): m.frame(o, s, [(0, "walk")], WORDS, 1.0) for o in m.OUTFITS for s in m.STAGES}
    for img in frames.values():
        assert img.shape == (c.HEIGHT, c.WIDTH, 3) and img.dtype == np.uint8
    first = (m.OUTFITS[0], m.STAGES[0])
    assert same(frames[first], m.frame(*first, [(0, "walk")], WORDS, 1.0)), "not a pure function"
    stage = m.STAGES[0]
    looks = [frames[(o, stage)] for o in m.OUTFITS]
    assert not any(same(a, b) for i, a in enumerate(looks) for b in looks[i + 1 :]), "outfits look alike"
    assert not same(frames[(m.OUTFITS[0], m.STAGES[0])], frames[(m.OUTFITS[0], m.STAGES[1])])


def test_six_poses_each_look_different() -> None:
    m = act()
    assert len(m.POSES) == 6 and {"sit", "run"} <= set(m.POSES)
    o, s = m.OUTFITS[0], m.STAGES[0]
    held = [m.frame(o, s, [(0, pose)], WORDS, 3.0) for pose in m.POSES]
    assert not any(same(a, b) for i, a in enumerate(held) for b in held[i + 1 :])


def test_unknown_action_raises() -> None:
    m = act()
    with pytest.raises(ValueError):
        m.frame(m.OUTFITS[0], m.STAGES[0], [(0, "moonwalk")], WORDS, 1.0)


def test_mouth_follows_the_word_onsets() -> None:
    m = act()
    o, s = m.OUTFITS[0], m.STAGES[0]
    gap = timings([*range(10), *range(20, 30)])  # silent from 4.0 s to 8.0 s, same voice length
    assert same(m.frame(o, s, [(0, "point")], WORDS, 1.0), m.frame(o, s, [(0, "point")], gap, 1.0))
    mid_words = [i * STEP + 0.15 for i in range(10, 20)]
    assert any(
        not same(m.frame(o, s, [(0, "point")], WORDS, t), m.frame(o, s, [(0, "point")], gap, t))
        for t in mid_words
    ), "the mouth does not move while words are spoken"


def test_kf_hits_its_keys_and_holds_outside_them() -> None:
    keys = [(0.0, 0.0, "linear"), (1.0, 10.0, "out"), (2.0, 4.0, "back"), (3.0, 6.0, "elastic")]
    kf = act().kf
    for t, v, _ in keys:
        assert kf(t, keys) == pytest.approx(v)
    assert kf(-1.0, keys) == pytest.approx(0.0) and kf(9.0, keys) == pytest.approx(6.0)
    assert 0.0 < kf(0.5, keys) < 10.0


def test_ik_reaches_the_target_and_keeps_bone_lengths() -> None:
    ik = act().ik
    elbow, hand = (np.asarray(p, float) for p in ik((0.0, 0.0), (100.0, 50.0), 120.0, 110.0))
    assert hand == pytest.approx([100.0, 50.0], abs=1e-6)
    assert math.dist(elbow, (0, 0)) == pytest.approx(120.0) and math.dist(elbow, hand) == pytest.approx(110.0)
    elbow, hand = (np.asarray(p, float) for p in ik((0.0, 0.0), (500.0, 0.0), 120.0, 110.0))
    assert hand == pytest.approx([230.0, 0.0], abs=1e-6) and elbow == pytest.approx([120.0, 0.0], abs=1e-6)


def test_every_colour_comes_from_the_palette(monkeypatch: pytest.MonkeyPatch) -> None:
    m, look = act(), importlib.import_module("spike.act.look")
    for name in list(look.PALETTE):
        monkeypatch.setitem(look.PALETTE, name, GREY)
    for o in m.OUTFITS:
        for s in m.STAGES:
            img = m.frame(o, s, [(0, "carry")], WORDS, 2.0).astype(np.int16)
            spread = np.abs(img[..., 0] - img[..., 1]).max(), np.abs(img[..., 1] - img[..., 2]).max()
            assert max(spread) <= 3, f"{o} on {s} draws a colour that is not in PALETTE"


def test_acceptance() -> None:
    """A cue changes the action at its word's onset: two cue lists that differ only in the action
    cued at word 10 (onset 4.0 s) give the same frames well before it and different ones after."""
    m = act()
    o, s = m.OUTFITS[0], m.STAGES[0]
    sit, run = [(0, "walk"), (10, "sit")], [(0, "walk"), (10, "run")]
    for t in (0.5, 2.0, 2.9):
        assert same(m.frame(o, s, sit, WORDS, t), m.frame(o, s, run, WORDS, t)), f"differs at {t} s"
    assert not same(m.frame(o, s, sit, WORDS, 5.0), m.frame(o, s, run, WORDS, 5.0))

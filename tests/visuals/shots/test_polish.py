"""Locked tests of task p3h-shots-polish: the visual QA flaws of the shot library. The safe area rule runs
over every shot kind, at the critic frame and at the end of short and long beats; the rest is one test per
flaw, measured on pixels.
"""

import re
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from pydantic import TypeAdapter

from pipeline import constants as c
from pipeline.schema import ActShot, CrackShot, LocateShot, ManyShot, Shot
from pipeline.visuals import shots
from pipeline.visuals.shots import act, moving, posed
from pipeline.visuals.shots.types import Ctx, Layer
from pipeline.visuals.toon import sprites
from pipeline.visuals.toon.types import ToonError
from tests.visuals.shots.kit import blob, ctx, opaque
from tests.visuals.shots.test_render import connection, pooled

SHORT, LONG = 2.1, 10.0  # beat lengths in s; the longest beat of the approved scripts is 9.3 s
ACT = {"kind": "act", "outfit": "doctor", "stage": "lab", "expression": "calm"}
SHOTS: list[dict[str, Any]] = [
    {"kind": "hero", "subject": "a", "mark": "none"},
    {"kind": "hero", "subject": "a", "mark": "question"},
    {"kind": "hero", "subject": "a", "mark": "check"},
    {"kind": "hero", "subject": "a", "mark": "cross"},
    {"kind": "many", "subject": "a", "count": 2},
    {"kind": "many", "subject": "a", "count": 12},
    {"kind": "many", "subject": "a", "count": 12, "number": "35"},
    {"kind": "versus", "left": "a", "right": "b", "struck": "right"},
    {"kind": "cause", "cause": "a", "effect": "b"},
    {"kind": "timeline", "start": "1998", "end": "2015"},
    {"kind": "xray", "shell": "a", "inner": "b"},
    {"kind": "crack", "subject": "a", "inner": "b"},
    *({"kind": "travel", "subject": "a", "direction": d} for d in ("up", "down", "left", "right")),
    *(ACT | {"pose": p} for p in ("walk", "point", "carry", "react", "sit")),  # run: puffs, see test_act.py
]
# The globe and a detail fill the frame on purpose; the globe's lit place has a test of its own.
FULL_FRAME = {"locate", "detail"}


def build(fields: dict[str, Any]) -> Any:
    return TypeAdapter(Shot).validate_python(fields)


def drawn_rows(layer: Layer) -> tuple[int, int]:
    """(first, last) row with anything drawn, ignoring the faint edge fringe."""
    rows = np.nonzero((layer[..., 3] > 127).any(axis=1))[0]
    assert len(rows), "nothing drawn"
    return int(rows[0]), int(rows[-1])


def near(layer: Layer, rgb: tuple[int, int, int], tol: float = 3.0) -> np.ndarray:
    """Mask of the opaque pixels within `tol` of `rgb` on every channel."""
    off = np.abs(layer[..., :3] - np.array(rgb, np.float32))
    mask: np.ndarray = opaque(layer) & (off <= tol).all(axis=-1)
    return mask


def test_the_safe_area_cases_cover_every_kind() -> None:
    assert {s["kind"] for s in SHOTS} | FULL_FRAME == set(shots.DRAWERS)


@pytest.mark.parametrize("fields", SHOTS, ids=lambda f: "-".join(str(v) for v in f.values()))
def test_acceptance(fields: dict[str, Any]) -> None:
    """Whatever the sprite's shape and the beat's length, a shot stays under the top safe line, and it
    and its hard shadow stay off a two-line caption."""
    shot = build(fields)
    uses_sprites = "a" in fields.values()
    for aspect in (0.3, 1.0, 1.8) if uses_sprites else (1.0,):
        cast = {i: blob(i, aspect=aspect) for i in ("a", "b")}
        for length in (SHORT, LONG):
            k = Ctx(cast, {"a": "gold", "b": "rock"}, length, [])
            for t in (c.CRITIC_FRAME_AT * length, length):
                top, bottom = drawn_rows(shots.DRAWERS[shot.kind](shot, t, k).front)
                where = f"aspect {aspect}, {t:.1f} s of {length}: rows {top} to {bottom}"
                assert top >= c.SAFE_TOP_PX, where
                assert bottom + c.LOOK_SHADOW_PX[1] < c.TOON_CAPTION_TOP, where


def test_a_subject_still_fills_the_free_rows_at_the_end_of_its_beat() -> None:
    """The fix is a better fit, not a small subject: a tall one ends within 5% of the free height."""
    k = Ctx({"a": blob("a", aspect=0.5)}, {"a": "gold"}, LONG, [])
    top, bottom = drawn_rows(posed.hero(build(SHOTS[0]), LONG, k).front)
    assert bottom - top >= 0.95 * (c.TOON_FIT_BOTTOM - c.SAFE_TOP_PX)


@pytest.mark.parametrize("place", ["Greece", "Texas", "Iceland"])
def test_the_lit_place_of_the_globe_is_clear_of_the_captions(place: str) -> None:
    light, dark = (np.array(v, np.float32) for v in c.LOOK_TINTS["gold"])
    axis = dark - light
    for t in (c.CRITIC_FRAME_AT * LONG, LONG):
        front = moving.locate(LocateShot(kind="locate", place=place), t, ctx([], length=LONG)).front
        off = front[..., :3] - light
        along = np.clip(off @ axis / (axis @ axis), 0, 1)[..., None]
        lit = opaque(front) & (np.abs(off - axis * along) <= 3).all(axis=-1)
        rows = np.nonzero(lit.any(axis=1))[0]
        assert len(rows) and rows[0] >= c.SAFE_TOP_PX and rows[-1] < c.TOON_CAPTION_TOP


@pytest.mark.parametrize("count", [3, 8, c.SHOT_MANY_MAX])
def test_the_number_stands_over_the_copies(count: int) -> None:
    """The number is ASS text, so no pixel test of the layer sees it: its line box is read from the event."""
    shot = ManyShot(kind="many", subject="a", count=count, number="35")
    (event,) = posed.many_texts(shot, 0.0, LONG)
    place, size = re.search(r"\\pos\([\d.]+,([\d.]+)\)", event), re.search(r"\\fs(\d+)", event)
    assert place and size
    top, bottom = (float(place[1]) + k * float(size[1]) / 2 for k in (-1, 1))
    assert top >= c.SAFE_TOP_PX
    for length in (SHORT, LONG):
        for t in (c.CRITIC_FRAME_AT * length, length):
            assert drawn_rows(posed.many(shot, t, ctx(["a"], length=length)).front)[0] >= bottom, (length, t)


# act


def figure(pose: str, t: float, length: float = LONG, outfit: str = "doctor", stage: str = "lab") -> Any:
    fields = ACT | {"pose": pose, "outfit": outfit, "stage": stage}
    return act.act(ActShot.model_validate(fields), t, ctx([], length=length))


@pytest.mark.parametrize("outfit", ["detective", "doctor"])  # the sailor's scarf has the sparkle's colour
def test_no_sparkle_floats_by_the_pointing_hand(outfit: str) -> None:
    for t in (0.4, 1.0, c.CRITIC_FRAME_AT * LONG):
        assert not near(figure("point", t, outfit=outfit).front, c.LOOK_RGB["hot"]).any()


@pytest.mark.parametrize(("outfit", "coat"), [
    ("detective", c.LOOK_TINTS["rock"][0]), ("doctor", c.LOOK_RGB["text"]),
])
def test_a_sitting_coat_ends_at_the_seat(outfit: str, coat: tuple[int, int, int]) -> None:
    for t in (0.7, c.CRITIC_FRAME_AT * LONG):
        rows = np.nonzero(near(figure("sit", t, outfit=outfit).front, coat).any(axis=1))[0]
        assert rows[-1] <= c.ACT_GROUND - 90, "the legs show under the seat"
    standing = near(figure("point", 1.0, outfit=outfit).front, coat)
    assert np.nonzero(standing.any(axis=1))[0][-1] > c.ACT_GROUND - 130, "the standing coat stays long"


@pytest.mark.parametrize("pose", ["walk", "carry"])  # a run's puffs cover its back shoe
def test_the_critic_frame_catches_a_full_stride(pose: str) -> None:
    def spread(t: float, length: float) -> int:
        shoes = near(figure(pose, t, length).front, c.LOOK_TINTS["gold"][1])[c.ACT_GROUND - 70 :]
        cols = np.nonzero(shoes.any(axis=0))[0]
        return int(cols[-1] - cols[0])

    cycle = c.ACT_STRIDE / c.ACT_SPEED[pose]
    widest = max(spread(1.0 + cycle * i / 16, LONG) for i in range(16))
    for length in (2.1, 2.9, 3.4, 4.6, 5.5, 8.0):
        assert spread(c.CRITIC_FRAME_AT * length, length) >= 0.95 * widest, length


def test_the_lab_floor_has_an_edge_and_moving_seams_and_is_plain_behind_the_captions() -> None:
    first, later = (figure("walk", t).back for t in (1.0, 1.6))
    top, bottom = int(c.TOON_CAPTION_TOP) + 1, c.SAFE_BOTTOM_PX
    band = first[top:bottom]
    assert (band == band[:1, :1]).all(), "one colour behind the captions"
    strip = first[c.ACT_GROUND + 6 : top]
    level = strip[(strip == strip[:, :1]).all(axis=(1, 2)), 0]  # the colour of each row that is one colour
    line = np.array((*c.LOOK_RGB["line"], 255), np.float32)
    apart = (np.abs(level - band[0, 0]).max(axis=1) > 12) & (np.abs(level - line).max(axis=1) > 12)
    assert apart.sum() >= 12, "a strip along the wall, in its own colour"
    assert len(np.unique(first[bottom:].reshape(-1, 4), axis=0)) > 1, "seams under the captions"
    assert not np.array_equal(first[bottom:], later[bottom:]), "the floor moves with the walk"
    still = [figure("point", t).back for t in (1.0, 1.6)]
    assert np.array_equal(*still)


# crack


@pytest.mark.parametrize("h", [240, 900])  # a painted sprite is about 900 px high
@pytest.mark.parametrize("seed", ["rock", "ice", "pipe"])
def test_both_edges_of_the_crack_are_inked(seed: str, h: int) -> None:
    k = Ctx({"rock": blob(seed, h=h)}, {"rock": "ice"}, LONG, [])
    front = moving.crack(CrackShot(kind="crack", subject="rock"), 5.0, k).front
    drawn = (front[..., 3] > 127).any(axis=0)
    left = int(np.nonzero(drawn)[0][0])
    gap = left + int(np.nonzero(~drawn[left:])[0][0])
    top, bottom = drawn_rows(front)
    quarter = (bottom - top) // 4  # the middle rows, where the silhouette's own outline is far away
    solid, line = opaque(front), np.array(c.LOOK_RGB["line"], np.float32)
    inked: dict[int, list[bool]] = {3: [], 45: []}
    for y in range(top + quarter, bottom - quarter):
        cols = np.nonzero(solid[y])[0]
        for edge, step in ((cols[cols < gap][-1], -1), (cols[cols > gap][0], 1)):
            for depth, seen in inked.items():
                seen.append(bool(np.abs(front[y, edge + step * depth, :3] - line).max() < 30))
    assert np.mean(inked[3]) >= 0.95, "an ink line along the cut"
    assert np.mean(inked[45]) <= 0.05, "a line, not a dark half"


# worker errors and the sprite decode


class Shouts:
    """A sprite whose use fails with a message far longer than a pipe write."""

    def __getattr__(self, name: str) -> Any:
        if name.startswith("__"):
            raise AttributeError(name)
        raise ValueError("why it failed " + "\N{SNOWMAN WITHOUT SNOW}\N{GRINNING FACE}" * 50_000)


def test_a_long_worker_error_is_cut_before_the_result_pipe(monkeypatch: pytest.MonkeyPatch,
                                                           tmp_path: Path) -> None:
    sizes: list[int] = []
    pipe = getattr(connection, "PipeConnection", None) or connection.Connection  # Windows, POSIX
    read = pipe._recv_bytes

    def measured(self: Any, maxsize: int | None = None) -> Any:
        message = read(self, maxsize)
        sizes.append(message.getbuffer().nbytes)
        return message

    monkeypatch.setattr(pipe, "_recv_bytes", measured)
    with pytest.raises(ToonError, match=r"beat 1\b.*ValueError.*why it failed") as caught:
        pooled(monkeypatch, tmp_path, 12, second=Shouts())
    assert len(str(caught.value)) < 1000
    assert sizes and max(sizes) <= 4096, "PIPE_BUF on Linux"


def test_decode_reads_one_frame_no_bigger_than_the_header_says(monkeypatch: pytest.MonkeyPatch,
                                                               tmp_path: Path) -> None:
    """A JPEG file can hold more frames, or a bigger one, than its first header; FFmpeg must stop there,
    since its output is kept in memory. FFmpeg's own side of this is the heavy tests of test_sprites.py."""
    w, h = 640, 512
    sof = bytes([0xFF, 0xD8, 0xFF, 0xC0, 0, 17, 8, *h.to_bytes(2, "big"), *w.to_bytes(2, "big"), 3])
    jpeg = tmp_path / "rock.jpg"
    jpeg.write_bytes(sof + bytes(20))
    calls: list[list[str]] = []

    def fake_run(args: Any, **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        assert not kwargs.get("shell") and kwargs["timeout"] == c.SPRITE_DECODE_TIMEOUT_S
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, bytes(w * h * 3), b"")

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert sprites.decode(jpeg).shape == (h, w, 3)
    (args,) = calls
    source = args.index("-i")
    assert args[args.index("-max_pixels", 0, source) + 1] == str(w * h), "an input option"
    assert args[args.index("-frames:v", source) + 1] == "1", "an output option"

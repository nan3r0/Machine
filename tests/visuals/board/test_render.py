"""Locked tests for the whiteboard renderer (p3i-render): board.build, frame_at, critic_frames, render, the
board command line, captions_ass.build_board_ass, and render_one's refusal of a script with no board.

Non-heavy tests replace the steps board calls through their modules (sprites, trace, layout, checks,
frames, compose), so they need no painting and no FFmpeg, except the one clean build of `tiny` through
the real layout and checks. The one heavy test renders `tiny` (about 6.4 s) with dry timings.
"""

import json
import pickle
import re
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from pipeline import constants as c
from pipeline import render_one, schema
from pipeline.render import captions_ass, compose
from pipeline.schema import Script, WordTiming
from pipeline.visuals import board, toon
from pipeline.visuals.board import __main__ as cli
from pipeline.visuals.board import checks, frames, ink, layout, trace
from pipeline.visuals.board.camera import view_at
from pipeline.visuals.board.types import Drawn, Key, Mark, Scene, Thing, Traced, View, judged_at
from pipeline.visuals.toon import sprites
from pipeline.visuals.toon.types import ToonError
from pipeline.voice import align, kokoro
from tests import media
from tests.test_render_one import Fakes, fakes  # noqa: F401  (fakes is a fixture)
from tests.visuals.board import plans
from tests.wavs import write_wav

IMAGES = Path(c.IMAGES_DIR) / "antikythera-mechanism"
DRAWING = Traced(100.0, 100.0, (np.array([(-50, 0), (50, 0), (50, -100), (-50, -100)], np.float64),), (), 1.0)


def _no_board(tmp_path: Path) -> Path:
    data = json.loads(plans.ANTIKYTHERA.read_text(encoding="utf-8"))
    del data["board"]
    path = tmp_path / "no-board.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def _ass(rgb: tuple[int, int, int]) -> str:
    r, g, b = rgb
    return f"&H00{b:02X}{g:02X}{r:02X}"


class Steps:
    """Stand-ins for the steps `build` calls, recording what each got."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, found: list[str]) -> None:
        self.loads: list[tuple[Path, str]] = []
        self.layouts: list[tuple[Any, ...]] = []
        self.checked: list[Scene] = []
        self.scene = _scene()
        self.found = found
        monkeypatch.setattr(sprites, "load", self.load)
        monkeypatch.setattr(trace, "trace", lambda sprite: DRAWING)
        monkeypatch.setattr(layout, "layout", self.layout)
        monkeypatch.setattr(checks, "problems", self.problems)

    def load(self, jpeg: Path, cast_id: str) -> tuple[object, object]:
        self.loads.append((jpeg, cast_id))
        return object(), object()

    def layout(self, script: Script, timings: Any, drawings: Any, duration: float) -> Scene:
        self.layouts.append((script, list(timings), dict(drawings), duration))
        return self.scene

    def problems(self, scene: Scene) -> list[str]:
        self.checked.append(scene)
        return self.found


def _square(x: float, rgb: tuple[int, int, int]) -> Mark:
    ring = np.array([(x, 700), (x + 500, 700), (x + 500, 1200), (x, 1200)], np.float64)
    return Mark("fill", (ring,), rgb)


def _thing(beat: int, cue: float, mark: Mark) -> Thing:
    def draw(t: float) -> Drawn:
        return Drawn((mark,) if t > cue else (), (0.0, 0.0, 1.0, 1.0), 0.3)
    return Thing(beat, "object", cue, 2.0, draw, (0.0, 0.0, c.WIDTH, c.HEIGHT))


def _scene() -> Scene:
    """Two overlapping squares, the second cued later and painted over the first, and a camera that
    moves and zooms: frame_at must follow the time, the order and the view."""
    things = (_thing(0, 0.2, _square(200, (200, 30, 30))), _thing(1, 1.4, _square(450, (30, 30, 200))))
    keys = (Key(0.0, View(540.0, 960.0, 1.0)), Key(2.5, View(800.0, 900.0, 1.5)))
    box = (0.0, 0.0, float(c.WIDTH), float(c.HEIGHT))
    return Scene(things, keys, ((0.0, 1.2), (1.2, 3.0), (3.0, 3.4)), (box, box), 3.4, ((0,), (1,)))


# build


def test_build_refuses_a_script_with_no_board_before_loading(monkeypatch: pytest.MonkeyPatch) -> None:
    steps = Steps(monkeypatch, [])
    script = plans.antikythera().model_copy(update={"board": None})
    timings, duration = toon.dry_timings(script)
    with pytest.raises(ToonError, match="board"):
        board.build(script, timings, IMAGES, duration)
    assert steps.loads == [] and steps.layouts == []


def test_build_traces_only_the_drawn_images_once_each(monkeypatch: pytest.MonkeyPatch) -> None:
    steps = Steps(monkeypatch, [])
    script = plans.antikythera()
    assert script.board is not None
    drawn = set(schema.board_cast_ids(script.board))
    timings, duration = toon.dry_timings(script)
    assert board.build(script, timings, IMAGES, duration) is steps.scene
    assert sorted(cid for _, cid in steps.loads) == sorted(drawn)
    assert all(jpeg == IMAGES / f"{cid}.jpg" for jpeg, cid in steps.loads)
    [(sc, got_timings, drawings, got_duration)] = steps.layouts
    assert sc == script and got_timings == timings and got_duration == duration
    assert drawings == {cid: DRAWING for cid in drawn}
    assert steps.checked == [steps.scene]


def test_build_refuses_a_missing_drawn_image(tmp_path: Path) -> None:
    script = plans.antikythera()
    assert script.board is not None
    timings, duration = toon.dry_timings(script)
    with pytest.raises(ToonError) as raised:
        board.build(script, timings, tmp_path, duration)
    assert any(cid in str(raised.value) for cid in schema.board_cast_ids(script.board))


def test_build_names_every_problem_on_its_own_line(monkeypatch: pytest.MonkeyPatch) -> None:
    found = ["beat 0: paper: bare paper at 0.40 s", "beat 1: reveal: date out of view at 2.10 s"]
    Steps(monkeypatch, found)
    script = plans.tiny()
    timings, duration = toon.dry_timings(script)
    with pytest.raises(ToonError) as raised:
        board.build(script, timings, IMAGES, duration)
    lines = str(raised.value).splitlines()
    assert all(problem in lines for problem in found)


def test_build_of_tiny_passes_the_real_layout_and_checks(tmp_path: Path) -> None:
    script = plans.tiny()
    assert script.board is not None
    timings, duration = toon.dry_timings(script)
    scene = board.build(script, timings, tmp_path, duration)
    assert len(scene.beats) == len(script.board.beats) + 1
    assert scene.duration == pytest.approx(duration)


# frame_at and critic_frames


def test_frame_at_paints_every_thing_in_order_at_the_camera_view() -> None:
    scene = _scene()
    pictures = []
    for t in (0.1, 0.8, 1.7, 3.2):
        marks = [m for thing in scene.things for m in thing.draw(t).marks]
        expected = ink.frame(marks, view_at(scene.keys, t))
        got = board.frame_at(scene, t)
        assert got.shape == (c.HEIGHT, c.WIDTH, 3) and got.dtype == np.uint8
        assert np.array_equal(got, expected), t
        pictures.append(expected)
    assert not any(np.array_equal(a, b) for a, b in zip(pictures, pictures[1:], strict=False))


def test_critic_frames_are_one_a_plan_beat_at_judged_at_with_the_captions(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    scene = _scene()
    captions = tmp_path / "captions.ass"
    seen: list[tuple[np.ndarray, Path, float]] = []

    def jpeg(frame: np.ndarray, over: Path, t: float) -> bytes:
        seen.append((frame, over, t))
        return f"jpeg {len(seen)}".encode()

    monkeypatch.setattr(frames, "jpeg", jpeg)
    assert board.critic_frames(scene, captions) == [b"jpeg 1", b"jpeg 2"]
    assert [t for _, _, t in seen] == [judged_at(scene, 0), judged_at(scene, 1)]
    assert all(over == captions for _, over, _ in seen)
    assert all(np.array_equal(frame, board.frame_at(scene, t)) for frame, _, t in seen)


# render


class Compose:
    """A stand-in for compose.compose_toon, frames.frames and frames.jpeg (no FFmpeg)."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.calls: list[dict[str, Any]] = []
        self.pooled: list[tuple[Any, int]] = []
        monkeypatch.setattr(compose, "compose_toon", self.compose_toon)
        monkeypatch.setattr(frames, "frames", self.frames)
        monkeypatch.setattr(frames, "jpeg", lambda frame, over, t: b"jpeg")

    def compose_toon(self, voice: Path, under: Path, over: Path, captions: Path, frames: Any, out: Path,
                     fonts_dir: Path, log_path: Path, knocks: Any = (), timeout_s: float = 0.0) -> Path:
        self.calls.append(dict(voice=voice, under=under, over=over, captions=captions, frames=frames,
                               out=out, fonts_dir=fonts_dir, log_path=log_path, knocks=list(knocks)))
        out.write_bytes(b"mp4")
        return out

    def frames(self, draw: Any, n: int) -> Any:
        self.pooled.append((draw, n))
        return iter(())


def _tiny_render(tmp_path: Path) -> tuple[Script, list[WordTiming], Path, float]:
    script = plans.tiny()
    timings, duration = toon.dry_timings(script)
    voice = write_wav(tmp_path / "voice.wav", duration, c.VOICE_SAMPLE_RATE, amplitude=0.0)
    return script, timings, voice, compose._wav_seconds(voice)


def test_render_builds_once_then_composes_with_board_captions(tmp_path: Path,
                                                              monkeypatch: pytest.MonkeyPatch) -> None:
    script, timings, voice, length = _tiny_render(tmp_path)
    built: list[tuple[Any, ...]] = []

    def build(script: Script, timings: Any, images: Path, duration: float) -> Scene:
        built.append((script, list(timings), images, duration))
        return _scene()

    monkeypatch.setattr(board, "build", build)
    fake = Compose(monkeypatch)
    out, fonts, images = tmp_path / "out", tmp_path / "fonts", tmp_path / "images"
    out.mkdir()
    assert board.render(script, timings, voice, images, out, fonts) == out / "final.mp4"
    assert built == [(script, timings, images, length)]
    [call] = fake.calls
    under, over, captions = out / "under.ass", out / "over.ass", out / "captions.ass"
    assert (call["voice"], call["under"], call["over"], call["captions"]) == (voice, under, over, captions)
    assert (call["out"], call["fonts_dir"], call["log_path"]) == (out / "final.mp4", fonts,
                                                                  out / "logs" / "compose.log")
    assert call["knocks"] == []
    assert captions.read_text(encoding="utf-8") == captions_ass.build_board_ass(timings)
    for empty in (under, over):
        assert "Dialogue:" not in empty.read_text(encoding="utf-8")
    assert list(call["frames"](7)) == [] and fake.pooled[0][1] == 7
    draw = pickle.loads(pickle.dumps(fake.pooled[0][0]))  # the frame function goes to every worker
    assert np.array_equal(draw(1.7), board.frame_at(_scene(), 1.7))
    builds = len(built)
    assert np.array_equal(draw(0.8), board.frame_at(_scene(), 0.8))
    assert len(built) == builds  # the scene is built once in each worker, not once a frame


def test_render_writes_one_critic_frame_a_beat_for_visual_qa(tmp_path: Path,
                                                             monkeypatch: pytest.MonkeyPatch) -> None:
    script, timings, voice, _ = _tiny_render(tmp_path)
    scene = _scene()
    monkeypatch.setattr(board, "build", lambda *_: scene)
    asked: list[tuple[Scene, Path]] = []

    def critic_frames(got: Scene, captions: Path) -> list[bytes]:
        asked.append((got, captions))
        return [b"first", b"second"]

    monkeypatch.setattr(board, "critic_frames", critic_frames)
    Compose(monkeypatch)
    out = tmp_path / "out"
    out.mkdir()
    board.render(script, timings, voice, tmp_path / "images", out, tmp_path / "fonts")
    assert asked == [(scene, out / "captions.ass")]
    assert sorted(p.name for p in (out / "critic").iterdir()) == ["beat-00.jpg", "beat-01.jpg"]
    assert (out / "critic" / "beat-01.jpg").read_bytes() == b"second"


def test_render_never_composes_a_scene_with_problems(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    script, timings, voice, _ = _tiny_render(tmp_path)

    def refuse(script: Script, timings: Any, images: Path, duration: float) -> Scene:
        raise ToonError("beat 0: paper: bare paper")

    monkeypatch.setattr(board, "build", refuse)
    fake = Compose(monkeypatch)
    out = tmp_path / "out"
    out.mkdir()
    with pytest.raises(ToonError, match="bare paper"):
        board.render(script, timings, voice, tmp_path, out, tmp_path)
    assert fake.calls == [] and not (out / "captions.ass").exists()


# render_one


def test_render_one_refuses_a_script_with_no_board_before_voicing(
        tmp_path: Path, fakes: Fakes, capsys: pytest.CaptureFixture[str]) -> None:  # noqa: F811
    assert render_one.main([str(_no_board(tmp_path)), str(tmp_path / "out")]) == 2
    assert fakes.calls == []
    assert "no whiteboard plan" in capsys.readouterr().err


# the command line


def _cli_fakes(monkeypatch: pytest.MonkeyPatch) -> list[tuple[Any, ...]]:
    calls: list[tuple[Any, ...]] = []

    def render(script: Script, timings: Any, voice: Path, images: Path, out_dir: Path,
               fonts_dir: Path) -> Path:
        calls.append((script, timings, voice, images, out_dir, fonts_dir))
        return out_dir / "final.mp4"

    def no_model(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("--dry loads no model")

    monkeypatch.setattr(board, "render", render)
    monkeypatch.setattr(kokoro, "synthesize", no_model)
    monkeypatch.setattr(align, "align_words", no_model)
    return calls


def test_cli_dry_renders_with_dry_timings_and_a_silent_voice(tmp_path: Path,
                                                             monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _cli_fakes(monkeypatch)
    out = tmp_path / "out"
    assert cli.main([str(plans.TINY), str(out), "--dry"]) == 0
    script = plans.tiny()
    timings, duration = toon.dry_timings(script)
    [(sc, got, voice, images, out_dir, fonts)] = calls
    assert (sc, list(got), voice, out_dir) == (script, timings, out / "voice.wav", out)
    assert (images, fonts) == (Path(c.IMAGES_DIR) / script.id, Path(c.FONTS_DIR))
    assert compose._wav_seconds(voice) == pytest.approx(duration, abs=1 / c.VOICE_SAMPLE_RATE)


@pytest.mark.parametrize("case", ["unparsable", "no board", "render fails"])
def test_cli_exits_2_with_one_line(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                   capsys: pytest.CaptureFixture[str], case: str) -> None:
    _cli_fakes(monkeypatch)
    path = plans.TINY
    if case == "unparsable":
        path = tmp_path / "bad.json"
        path.write_text("{}", encoding="utf-8")
    elif case == "no board":
        path = _no_board(tmp_path)
    else:
        def fail(script: Script, timings: Any, voice: Path, images: Path, out_dir: Path,
                 fonts_dir: Path) -> Path:
            raise ToonError("beat 1: reveal: out of view")
        monkeypatch.setattr(board, "render", fail)
    assert cli.main([str(path), str(tmp_path / "out"), "--dry"]) == 2
    err = capsys.readouterr().err.strip()
    assert err and "\n" not in err
    if case == "no board":
        assert "no whiteboard plan" in err and not (tmp_path / "out" / "voice.wav").exists()
    if case == "render fails":
        assert "out of view" in err


# the caption


def _timings(n: int) -> list[WordTiming]:
    words = ["Ancient", "{gear}", "\\N", "Antikythera", "café", "1901", "found", "again", "here"]
    return [WordTiming(word=words[i % len(words)], start=i * 0.4, end=i * 0.4 + 0.3) for i in range(n)]


def _fields(line: str, n: int) -> list[str]:
    return line.split(":", 1)[1].strip().split(",", n - 1)


def _style(text: str) -> dict[str, str]:
    lines = text.splitlines()
    names = _fields(next(line for line in lines if line.startswith("Format: Name")), 23)
    values = _fields(next(line for line in lines if line.startswith("Style:")), 23)
    return dict(zip([n.strip() for n in names], values, strict=True))


def test_board_caption_style_and_events() -> None:
    """build_ass's file with three changes: the style's size, colours and outline, no marked word, and
    the line's height."""
    timings = _timings(9)
    text = captions_ass.build_board_ass(timings)
    lines = text.splitlines()
    style, plain_style = _style(text), _style(captions_ass.build_ass(timings))
    changed = {"Fontsize", "PrimaryColour", "SecondaryColour", "OutlineColour", "Outline"}
    assert {k: v for k, v in style.items() if k not in changed} == {
        k: v for k, v in plain_style.items() if k not in changed}
    assert style["Fontname"] == c.CAPTION_FONT_NAME and int(style["Fontsize"]) == c.BOARD_CAPTION_SIZE
    assert style["PrimaryColour"].upper() == style["SecondaryColour"].upper() == _ass(c.BOARD_CAPTION_RGB)
    assert style["OutlineColour"].upper() == _ass(c.BOARD_CAPTION_OUTLINE_RGB)
    assert (int(style["BorderStyle"]), float(style["Outline"]), float(style["Shadow"])) == (
        1, c.BOARD_CAPTION_OUTLINE_PX, 0)

    dialogues = [line for line in lines if line.startswith("Dialogue:")]
    plain = [line for line in captions_ass.build_ass(timings).splitlines() if line.startswith("Dialogue:")]
    assert len(dialogues) == len(timings)
    for line, old in zip(dialogues, plain, strict=True):
        assert media.ASS_OVERRIDE.sub("", line) == media.ASS_OVERRIDE.sub("", old)
        overrides = "".join(media.ASS_OVERRIDE.findall(line))
        assert not re.search(r"\\[1-4]?c", overrides), line
        [(x, y)] = media.ASS_POS.findall(overrides)
        assert float(y) == pytest.approx((c.BOARD_CAPTION_TOP + c.SAFE_BOTTOM_PX) / 2)
        assert c.SAFE_LEFT_PX <= float(x) <= c.SAFE_RIGHT_PX


def _shown(text: str) -> list[str]:
    return [media.ASS_OVERRIDE.sub("", _fields(line, 10)[9]) for line in text.splitlines()
            if line.startswith("Dialogue:")]


def test_board_caption_lines_end_at_sentence_ends() -> None:
    """p3i-look-contracts: the first render showed "of Antikythera. The". A line is cut after a
    sentence end and after words_per_line words since the last cut; times stay build_ass's."""
    words = ["off", "Antikythera.", "The", "ship", "rested", "there.", "Why?", "\u201cNo!\u201d", "It", "was",
             "old", "and", "rare", "indeed"]
    timings = [WordTiming(word=w, start=i * 0.4, end=i * 0.4 + 0.3) for i, w in enumerate(words)]
    lines = ["off Antikythera.", "The ship rested there.", "Why?", "\u201cNo!\u201d", "It was old and",
             "rare indeed"]
    expected = [line for line in lines for _ in line.split()]
    assert _shown(captions_ass.build_board_ass(timings, words_per_line=4)) == expected
    board_times = [_fields(x, 10)[1:3] for x in captions_ass.build_board_ass(timings).splitlines()
                   if x.startswith("Dialogue:")]
    plain_times = [_fields(x, 10)[1:3] for x in captions_ass.build_ass(timings).splitlines()
                   if x.startswith("Dialogue:")]
    assert board_times == plain_times


def test_board_caption_refuses_what_build_ass_refuses() -> None:
    with pytest.raises(ValueError):
        captions_ass.build_board_ass([])
    with pytest.raises(ValueError):
        captions_ass.build_board_ass(_timings(3), words_per_line=0)


# the one heavy test


@pytest.mark.heavy
def test_acceptance(tmp_path: Path) -> None:
    """tiny renders to a full-frame final.mp4 as long as its voice, with its captions, its log and one
    critic JPEG a plan beat."""
    script = plans.tiny()
    assert script.board is not None
    timings, duration = toon.dry_timings(script)
    voice = write_wav(tmp_path / "voice.wav", duration, c.VOICE_SAMPLE_RATE, amplitude=0.0)
    out = tmp_path / "out"
    out.mkdir()
    final = board.render(script, timings, voice, tmp_path / "images", out, Path(c.FONTS_DIR))
    assert final == out / "final.mp4"
    video = media.stream(media.probe(final), "video")
    assert (video["width"], video["height"]) == (c.WIDTH, c.HEIGHT)
    assert abs(media.duration(final) - duration) <= c.DURATION_MATCH_TOLERANCE_S
    assert (out / "captions.ass").is_file() and (out / "logs" / "compose.log").is_file()
    scene = board.build(script, timings, tmp_path / "images", compose._wav_seconds(voice))
    jpegs = board.critic_frames(scene, out / "captions.ass")
    assert len(jpegs) == len(script.board.beats) and all(j[:2] == b"\xff\xd8" for j in jpegs)

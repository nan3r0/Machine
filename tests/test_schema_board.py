"""The board plan schema and the helpers layout and checks share (p3i-scene-contracts)."""

import json
from pathlib import Path
from typing import Any, get_args

import numpy as np
import pytest
from pydantic import ValidationError

from pipeline import constants as c
from pipeline import schema
from pipeline.script import validate
from pipeline.visuals.board import figure, scenery
from pipeline.visuals.board.types import Drawn, Mark, Scene, Thing, View, done_at, judged_at, screen, seen
from tests.conftest import active_tasks
from tests.visuals.board import plans

ROOT = Path(__file__).resolve().parent.parent
ANTIKYTHERA = ROOT / "queue" / "approved" / "antikythera-mechanism.json"


def _raw() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(ANTIKYTHERA.read_text(encoding="utf-8"))
    return data


def _as_voice_writer_leaves_it(raw: dict[str, Any]) -> dict[str, Any]:
    """The queue file after p3i-voice-writer: no ellipsis, the reveal on scene 6, and a complete loop
    line (owner, 2026-12-29). The fixture already holds that text, since render_one refuses an ellipsis
    once that task is done and p3i-voice-writer may not edit tests. A full stop after "reconstruction"
    keeps the beat split the ellipsis gave (validate.beats), so the board plan's beats stay as they are."""
    old = raw["scenes"][6]["narration"]
    raw["scenes"][6]["narration"] = old.replace("reconstruction... of", "reconstruction. Of").replace(
        "puzzle... finally", "puzzle, finally")
    raw["scenes"][5]["reveal"] = True
    raw["loop_line"] = "And it all started like this."
    return raw


def _with_board(board: dict[str, Any], cast: list[dict[str, Any]] | None = None) -> schema.Script:
    data = _raw()
    data["board"] = {"tints": {m["id"]: "bronze" for m in cast or data["cast"]}, **board}
    if cast is not None:
        data["cast"] = cast
    return schema.Script.model_validate_json(json.dumps(data))


def _beat(*things: dict[str, Any], scenery: str = "seabed") -> dict[str, Any]:
    return {"scenery": scenery, "things": list(things)}


def test_closed_lists_match_the_library() -> None:
    assert get_args(schema.BoardSet) == scenery.SETS
    assert get_args(schema.FigureOutfit) == get_args(figure.Outfit)
    assert get_args(schema.FigureAction) == get_args(figure.Action)
    assert get_args(schema.FigureFace) == get_args(figure.Face)


def test_a_plan_with_every_kind_parses_and_names_its_objects() -> None:
    script = _with_board({"beats": [
        _beat({"kind": "count", "number": "Thirty-five", "subject": "bronze-gear"},
              {"kind": "object", "subject": "rock-lump"}),
        _beat({"kind": "date", "start": "1901"},
              {"kind": "place", "place": "Greece", "said": "Greek island of Antikythera"},
              {"kind": "figure", "outfit": "diver", "action": "swim"}, scenery="sea"),
        _beat({"kind": "count", "number": "thirty"}),
    ]})
    assert script.board is not None
    assert schema.board_cast_ids(script.board) == ["bronze-gear", "rock-lump"]
    figure_thing = script.board.beats[1].things[2]
    assert isinstance(figure_thing, schema.BoardFigure) and figure_thing.face == "calm"


@pytest.mark.parametrize("board", [
    {"beats": []},
    {"beats": [_beat()]},
    {"beats": [_beat({"kind": "object", "subject": "nobody"})]},
    {"beats": [_beat({"kind": "figure", "outfit": "pirate", "action": "walk"})]},
    {"beats": [_beat({"kind": "date", "start": " "})]},
    {"beats": [_beat({"kind": "object", "subject": "shipwreck"}, scenery="space")]},
    {"beats": [_beat({"kind": "object", "subject": "shipwreck", "x": 3})]},
    {"beats": [_beat({"kind": "object", "subject": "shipwreck"})], "tints": {"rock-lump": "rock"}},
])
def test_bad_plans_are_refused(board: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        _with_board(board)


@pytest.mark.parametrize("kind", ["person", "character", None])
def test_a_person_is_never_a_board_object(kind: str | None) -> None:
    cast = [{"id": "diver", "prompt": "a diver", "kind": kind}]
    with pytest.raises(ValidationError, match="object or an animal"):
        _with_board({"beats": [_beat({"kind": "object", "subject": "diver"})]}, cast)
    with pytest.raises(ValidationError, match="object or an animal"):
        _with_board({"beats": [_beat({"kind": "count", "number": "two", "subject": "diver"})]}, cast)


def test_an_animal_is_a_board_object_and_old_kinds_still_parse() -> None:
    cast = [{"id": "horse", "prompt": "a horse", "kind": "animal"},
            {"id": "teacher", "prompt": "a man", "kind": "character"},
            {"id": "slate", "prompt": "a slate"}]
    script = _with_board({"beats": [_beat({"kind": "object", "subject": "horse"})]}, cast)
    assert [m.kind for m in script.cast] == ["animal", "character", None]


def test_spoken_at_finds_the_word_a_thing_is_said_on() -> None:
    script = schema.Script.model_validate_json(ANTIKYTHERA.read_text(encoding="utf-8"))
    words = script.narration_words()
    beats = validate.beats(script)
    assert words[validate.spoken_at(script, beats[0], "thirty five")] == "Thirty-five"
    in_1901 = next(b for b in beats if "1901," in b.text)
    assert words[validate.spoken_at(script, in_1901, "1901", date=True)] == "1901,"
    dated = next(b for b in beats if "eighty seven BC" in b.text)
    i = validate.spoken_at(script, dated, "eighty seven BC", date=True)
    assert words[i : i + 2] == ["eighty", "seven"]
    assert words[validate.spoken_at(script, dated, "two hundred five", date=True)] == "two"
    island = next(b for b in beats if "Greek" in b.text)
    assert words[validate.spoken_at(script, island, "Greek island of Antikythera")] == "Greek"
    with pytest.raises(ValueError, match="1951"):
        validate.spoken_at(script, beats[0], "1951", date=True)


def test_spoken_at_keeps_an_and_outside_a_number() -> None:
    data = json.loads(plans.TINY.read_text(encoding="utf-8"))
    data["scenes"][0]["narration"] = "Two hundred and five coins lay off Newfoundland and Labrador."
    script = schema.Script.model_validate_json(json.dumps(data))
    beat = validate.beats(script)[1]
    words = script.narration_words()
    assert words[validate.spoken_at(script, beat, "Newfoundland and Labrador")] == "Newfoundland"
    assert words[validate.spoken_at(script, beat, "two hundred and five")] == "Two"
    assert words[validate.spoken_at(script, beat, "two hundred five")] == "Two"


@pytest.mark.parametrize("said", ["thirty", "five"])
def test_spoken_at_never_takes_part_of_a_number(said: str) -> None:
    script = schema.Script.model_validate_json(ANTIKYTHERA.read_text(encoding="utf-8"))
    with pytest.raises(ValueError, match=said):
        validate.spoken_at(script, validate.beats(script)[0], said)


def test_seen_is_the_picture_area_mapped_through_the_view() -> None:
    fx, fy = c.BOARD_FOCUS
    assert seen(View(fx, fy, 1.0)) == pytest.approx(
        (c.SAFE_LEFT_PX, c.SAFE_TOP_PX, c.SAFE_RIGHT_PX, c.BOARD_CAPTION_TOP))
    x0, y0, x1, y1 = seen(View(100.0, 50.0, 2.0))
    assert (x1 - x0, y1 - y0) == pytest.approx(
        ((c.SAFE_RIGHT_PX - c.SAFE_LEFT_PX) / 2, (c.BOARD_CAPTION_TOP - c.SAFE_TOP_PX) / 2))
    assert x0 == pytest.approx(100.0 + (c.SAFE_LEFT_PX - fx) / 2)
    assert screen(View(fx, fy, 1.0)) == pytest.approx((0, 0, c.WIDTH, c.HEIGHT))
    sx0, sy0, sx1, sy1 = screen(View(100.0, 50.0, 2.0))
    assert (sx1 - sx0, sy1 - sy0) == pytest.approx((c.WIDTH / 2, c.HEIGHT / 2))


def _thing(beat: int, cue: float, length: float) -> Thing:
    def draw(t: float) -> Drawn:
        mark = Mark("line", (np.array([[0.0, 0.0], [1.0, 1.0]]),), c.BOARD_INK, 2.0)
        return Drawn((mark,), (0.0, 0.0, 1.0, 1.0), done_at(length))
    return Thing(beat, "date", cue, length, draw, (0.0, 0.0, 10.0, 10.0))


def test_the_critic_frame_waits_for_a_thing_cued_late_and_stays_in_the_beat() -> None:
    early = Scene((_thing(0, 0.2, 9.8),), (), ((0.0, 10.0), (10.0, 12.0)), ((0, 0, 1, 1),), 12.0, ((0,),))
    assert judged_at(early, 0) == pytest.approx(c.CRITIC_FRAME_AT * 10.0)
    late = Scene((_thing(0, 9.0, 1.0),), (), ((0.0, 10.0), (10.0, 12.0)), ((0, 0, 1, 1),), 12.0, ((0,),))
    at = judged_at(late, 0)
    assert 9.0 + done_at(1.0) == pytest.approx(at) and at <= 10.0


@pytest.mark.parametrize("make", [plans.antikythera, plans.tiny])
def test_the_fixture_plans_fit_their_scripts(make: Any) -> None:
    """A beat a plan beat, at most BOARD_THINGS_MAX things, palette tints, and every date, place and
    count spoken in its beat, so layout can cue it."""
    sc = make()
    assert sc.board is not None
    bs = validate.beats(sc)
    assert len(sc.board.beats) == len(bs)
    assert set(sc.board.tints.values()) <= set(c.BOARD_PALETTE)
    for beat, planned in zip(bs, sc.board.beats, strict=True):
        assert len(planned.things) <= c.BOARD_THINGS_MAX
        for thing in planned.things:
            if isinstance(thing, schema.BoardDate):
                validate.spoken_at(sc, beat, thing.start, date=True)
            elif isinstance(thing, schema.BoardPlace):
                assert thing.place.lower() in validate._place_names()
                validate.spoken_at(sc, beat, thing.said or thing.place)
            elif isinstance(thing, schema.BoardCount):
                validate.spoken_at(sc, beat, thing.number)


def test_the_antikythera_plan_draws_only_painted_objects() -> None:
    """Two of its cast members have no image; the plan never draws them, so render loads only the rest."""
    drawn = set(schema.board_cast_ids(plans.antikythera().board))  # type: ignore[arg-type]
    assert drawn == {"bronze-gear", "rock-lump", "shipwreck"}
    assert all((ROOT / c.IMAGES_DIR / "antikythera-mechanism" / f"{cid}.jpg").exists() for cid in drawn)
    assert not (ROOT / c.IMAGES_DIR / "antikythera-mechanism" / "mechanism-dial.jpg").exists()


def test_the_antikythera_fixture_is_the_queue_file_plus_a_board() -> None:
    """The fixture copies the approved script so render.yml can render it by path; it must not drift.
    publish_after is left out: the queue moves it when a video is posted by hand, and a render ignores it."""
    data = json.loads(plans.ANTIKYTHERA.read_text(encoding="utf-8"))
    raw = _raw()
    if "p3i-voice-writer" not in active_tasks():
        raw = _as_voice_writer_leaves_it(raw)
    assert data.pop("board")
    data.pop("publish_after")
    raw.pop("publish_after")
    assert data == raw

"""Locked tests of task p3h-shots-fix: the owner's findings on the first preview (render 51983399240). A many
shot draws exactly its count, dates stand on a ruler, the stickman does not speak, and the reveals fit a hook
beat of about 1 s.
"""

import re
from dataclasses import replace

import numpy as np
import pytest

from pipeline import constants as c
from pipeline.schema import ActShot, CrackShot, ManyShot, TimelineShot, WordTiming, XrayShot
from pipeline.visuals.shots import act, act_figure, look, moving, posed
from pipeline.visuals.shots.types import Ctx, Layer
from pipeline.visuals.toon.types import ToonError
from tests.visuals.font_widths import drawn_px
from tests.visuals.shots.kit import LONG, blob, centroid, ctx, has_rgb, opaque

HOOK = 1.26  # s, a beat of three words at TOON_DRY_WORD_S


# many


def runs(line: np.ndarray) -> list[tuple[int, int]]:
    """[start, end) of every run of true values."""
    edges = np.nonzero(np.diff(np.concatenate([[False], line, [False]]).astype(int)))[0]
    return [(int(a), int(b)) for a, b in zip(edges[::2], edges[1::2], strict=True)]


def copies(layer: Layer) -> int:
    """How many separate copies stand in the rows of the grid."""
    drawn = layer[..., 3] > 127
    return sum(len(runs(drawn[a:b].any(axis=0))) for a, b in runs(drawn.any(axis=1)))


@pytest.mark.parametrize("length", [HOOK, LONG])
@pytest.mark.parametrize(("count", "number"), [(2, ""), (12, "twelve"), (13, ""), (35, "Thirty-five"),
                                               (c.SHOT_MANY_MAX, "forty")])
def test_acceptance(count: int, number: str, length: float) -> None:
    """The critic frame shows as many copies as the narration says, also in a short hook beat."""
    shot = ManyShot(kind="many", subject="a", count=count, number=number)
    for aspect in (0.5, 1.0, 1.8):
        k = Ctx({"a": blob("a", aspect=aspect)}, {"a": "gold"}, length, [])
        assert copies(posed.many(shot, c.CRITIC_FRAME_AT * length, k).front) == count, aspect


def test_too_many_copies_are_an_error_and_not_fewer_copies() -> None:
    with pytest.raises(ToonError):
        posed.many(ManyShot(kind="many", subject="a", count=c.SHOT_MANY_MAX + 1), 1.0, ctx(["a"]))


# reveals in a hook beat


def test_the_xray_is_scanned_by_the_critic_frame_of_a_hook_beat() -> None:
    k = ctx(["shell", "core"], tint="rock", length=HOOK)
    front = moving.xray(XrayShot(kind="xray", shell="shell", inner="core"), c.CRITIC_FRAME_AT * HOOK, k).front
    assert has_rgb(front, c.LOOK_RGB["xray"], tol=6) and has_rgb(front, c.LOOK_TINTS["rock"][0], tol=40)


def test_the_crack_is_open_by_the_critic_frame_of_a_hook_beat() -> None:
    front = moving.crack(CrackShot(kind="crack", subject="rock"), c.CRITIC_FRAME_AT * HOOK,
                         ctx(["rock"], length=HOOK)).front
    assert len(runs((front[..., 3] > 0).any(axis=0))) == 2


def test_the_xray_does_not_open_on_its_inner_subject_alone() -> None:
    k = ctx(["shell", "core"], tint="rock")
    shot = XrayShot(kind="xray", shell="shell", inner="core")
    closed = opaque(moving.xray(shot, 1.5, k).front).sum()
    for t in (0.35, c.SHOT_ENTER_S, 1.0):
        assert opaque(moving.xray(shot, t, k).front).sum() > 0.8 * closed, t


# timeline


def dates(start: str, end: str = "", subject: str | None = None) -> TimelineShot:
    return TimelineShot(kind="timeline", start=start, end=end, subject=subject)


BC = dates("two hundred five", "eighty seven BC")


def near(layer: Layer, rgb: tuple[int, int, int], tol: float = 8.0) -> np.ndarray:
    off = np.abs(layer[..., :3] - np.array(rgb, np.float32))
    mask: np.ndarray = opaque(layer) & (off <= tol).all(axis=-1)
    return mask


def marker_x(shot: TimelineShot, t: float, length: float = LONG) -> float:
    """The middle of the marker: the only thing in LOOK_RGB["hot"] on a ruler with no subject."""
    xs = np.nonzero(near(moving.timeline(shot, t, ctx([], length=length)).front, c.LOOK_RGB["hot"]))[1]
    assert len(xs), "a marker in the hot colour"
    return float(xs.mean())


def stop(share: float) -> float:
    return c.SHOT_FOCUS[0] + (share - 0.5) * c.SHOT_RULER_W


def seconds(stamp: str) -> float:
    h, m, s = stamp.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def labels(shot: TimelineShot, at: float, length: float) -> dict[str, tuple[float, float, float, float]]:
    """The still text on screen `at` s into a beat that starts at 2 s: {text: (x0, y0, x1, y1)}."""
    found = {}
    for event in moving.timeline_texts(shot, 2.0, 2.0 + length):
        fields = event.split(",", 9)
        a, b = seconds(fields[1]), seconds(fields[2])
        assert 2.0 <= a <= b <= 2.0 + length + 0.01
        if not a <= 2.0 + at < b:
            continue
        tags, text = fields[9][1:].split("}", 1)
        place, size = re.search(r"\\pos\(([\d.]+),([\d.]+)\)", tags), re.search(r"\\fs(\d+)", tags)
        assert place and size and "\\N" not in text
        x, y, px = float(place[1]), float(place[2]), float(size[1])
        half = drawn_px(text, px) / 2
        found[text] = (x - half, y - px / 2, x + half, y + px / 2)
    return found


@pytest.mark.parametrize("length", [HOOK, 2.1, LONG])
@pytest.mark.parametrize(("shot", "want"), [
    (BC, {"205 BC", "87 BC"}),
    (dates("sixty BC"), {"60 BC"}),
    (dates("2021"), {"2021"}),
    (dates("nineteen eleven"), {"1911"}),
    (dates("1998", "2015"), {"1998", "2015"}),
])
def test_the_ruler_shows_the_stated_years_in_digits_and_no_other(shot: TimelineShot, want: set[str],
                                                                 length: float) -> None:
    for share in (c.CRITIC_FRAME_AT, 0.99):
        assert set(labels(shot, share * length, length)) == want
    texts = " ".join(e.split("}", 1)[1] for e in moving.timeline_texts(shot, 2.0, 2.0 + length))
    assert set(re.findall(r"\d+", texts)) == set(re.findall(r"\d+", " ".join(want)))


def test_the_end_year_appears_only_when_the_marker_gets_there() -> None:
    assert set(labels(BC, c.SHOT_RULER_SLIDE_S[0], LONG)) == {"205 BC"}


def test_the_marker_slides_from_the_start_to_the_end() -> None:
    a, b = c.SHOT_RULER_SLIDE_S
    first, last = (stop(s) for s in c.SHOT_RULER_STOPS)
    assert marker_x(BC, a - 0.1) == pytest.approx(first, abs=6)
    assert first + 20 < marker_x(BC, (a + b) / 2) < last - 20
    assert marker_x(BC, b + 0.1) == pytest.approx(last, abs=6)
    assert marker_x(BC, c.CRITIC_FRAME_AT * HOOK, HOOK) == pytest.approx(last, abs=6)


def test_the_marker_of_a_single_date_slides_to_the_middle() -> None:
    a, b = c.SHOT_RULER_SLIDE_S
    one = dates("sixty BC")
    assert marker_x(one, a - 0.1) == pytest.approx(stop(0), abs=6)
    assert marker_x(one, b + 0.1) == pytest.approx(stop(0.5), abs=6)


@pytest.mark.parametrize("shot", [BC, dates("12000 BC", "11999 BC"), dates("sixty BC"),
                                  dates("two hundred five", "eighty seven BC", "a")])
def test_each_year_stands_under_its_stop_clear_of_the_drawing(shot: TimelineShot) -> None:
    t = c.CRITIC_FRAME_AT * LONG
    boxes = list(labels(shot, t, LONG).values())
    stops = [stop(s) for s in (c.SHOT_RULER_STOPS if shot.end else (0.5,))]
    assert [(b[0] + b[2]) / 2 for b in boxes] == pytest.approx(stops, abs=2)
    front = moving.timeline(shot, t, ctx(["a"], tint="rock")).front
    for x0, y0, x1, y1 in boxes:
        assert x0 >= c.SAFE_LEFT_PX and x1 <= c.SAFE_RIGHT_PX and y1 <= c.TOON_FIT_BOTTOM
        assert front[int(y0) : int(y1) + 1, int(x0) : int(x1) + 1, 3].max() <= 127, "a year on empty ground"
    if len(boxes) == 2:
        assert boxes[0][2] < boxes[1][0], "the years stay apart"


@pytest.mark.parametrize("aspect", [0.3, 1.0, 1.8])
def test_the_subject_stands_over_the_ruler_and_its_marker(aspect: float) -> None:
    k = Ctx({"a": blob("a", aspect=aspect)}, {"a": "rock"}, LONG, [])
    shot = dates("two hundred five", "eighty seven BC", "a")
    for t in (c.CRITIC_FRAME_AT * LONG, LONG):
        front = moving.timeline(shot, t, k).front
        rows = runs((front[..., 3] > 127).any(axis=1))
        assert len(rows) == 2, "the subject, a gap, then the marker on its ruler"
        (top, bottom), (marker, last) = rows
        assert top >= c.SAFE_TOP_PX and bottom - top >= 0.3 * (c.SHOT_RULER_Y[1] - c.SAFE_TOP_PX)
        assert marker == pytest.approx(c.SHOT_RULER_Y[1] - c.SHOT_RULER_MARKER_PX, abs=20)
        assert last + c.LOOK_SHADOW_PX[1] < c.TOON_CAPTION_TOP
        above = front.copy()
        above[bottom:] = 0
        assert abs(centroid(above)[0] - c.SHOT_FOCUS[0]) < 5


@pytest.mark.parametrize("shot", [BC, dates("sixty BC"), dates("two hundred five", "eighty seven BC", "a")])
def test_the_whole_ruler_stays_inside_the_safe_edges(shot: TimelineShot) -> None:
    """Its outlined round end caps count too: they once ran past the right edge."""
    for t in (0.1, c.SHOT_ENTER_S, c.CRITIC_FRAME_AT * LONG, LONG):
        front = moving.timeline(shot, t, ctx(["a"], tint="rock")).front
        xs = np.nonzero((front[..., 3] > 0).any(axis=0))[0]
        assert xs[0] >= c.SAFE_LEFT_PX and xs[-1] < c.SAFE_RIGHT_PX, t


def test_a_bad_ruler_is_a_toon_error() -> None:
    for shot in (dates("long ago"), dates("2015", "1998")):
        with pytest.raises(ToonError):
            moving.timeline(shot, 1.0, ctx([]))
        with pytest.raises(ToonError):
            moving.timeline_texts(shot, 0.0, 3.0)
    with pytest.raises(ToonError):
        moving.timeline(dates("2021", subject="ghost"), 1.0, ctx([]))


# act


def sitting(t: float, words: list[WordTiming] | None = None) -> Layer:
    shot = ActShot(kind="act", outfit="detective", stage="lab", pose="sit", expression="calm")
    return act.act(shot, t, ctx([], words=words)).front


def test_the_stickman_does_not_mouth_the_narration() -> None:
    words = [WordTiming(word=f"w{i}", start=1.0 + i * 0.4, end=1.4 + i * 0.4) for i in range(3)]
    for t in (1.1, 1.2, 1.6, 2.0):
        assert np.array_equal(sitting(t, words), sitting(t))


def test_the_resting_mouth_and_the_blink_stay(monkeypatch: pytest.MonkeyPatch) -> None:
    still = sitting(1.5)
    assert np.array_equal(still, sitting(1.7)) and not np.array_equal(still, sitting(2.35)), "one blink"
    monkeypatch.setitem(act_figure.FACES, "calm", replace(act_figure.FACES["calm"], smile=-1.0))
    assert not np.array_equal(still, sitting(1.5)), "the expression's mouth is drawn"


# detail


def test_a_detail_does_not_blow_up_its_sprite() -> None:
    """A 1024 px Flux picture gives a sprite of 580 to 900 px. The edges of a smaller one are smoothed
    (test_render_qa.py)."""
    assert c.SHOT_SUBJECT_BOX[1] * c.SHOT_DETAIL_ZOOM <= 1.6 * 900
    assert look.fit(blob("a"), *c.SHOT_SUBJECT_BOX) * c.SHOT_DETAIL_ZOOM > c.WIDTH, "still a close crop"

"""Locked tests of pipeline/visuals/shots/posed.py (task p3h-shots-a): hero, many, versus, cause and
detail drawn with blob sprites, measured by where their pixels are.
"""

import numpy as np
import pytest

from pipeline import constants as c
from pipeline.schema import CauseShot, DetailShot, HeroShot, ManyShot, VersusShot
from pipeline.visuals.shots import posed
from pipeline.visuals.toon.types import ToonError
from tests.visuals.shots.kit import area, centroid, ctx, has_rgb

SETTLED = c.SHOT_ENTER_S + 0.2


def hero(mark: str = "none") -> HeroShot:
    return HeroShot(kind="hero", subject="a", mark=mark)  # type: ignore[arg-type]


def test_hero_draws_the_subject_centred_inside_the_box() -> None:
    front = posed.hero(hero(), SETTLED, ctx(["a"])).front
    x, _ = centroid(front)
    assert abs(x - c.TOON_FOCUS[0]) < 20
    ys, xs = np.nonzero(front[..., 3] > 0)
    grow = 1 + c.SHOT_PUSH * SETTLED + 0.1
    assert xs.max() - xs.min() <= c.SHOT_SUBJECT_BOX[0] * grow
    assert ys.max() - ys.min() <= c.SHOT_SUBJECT_BOX[1] * grow


def test_hero_enters_and_pushes_in() -> None:
    k = ctx(["a"])
    assert area(posed.hero(hero(), 0.0, k).front) < area(posed.hero(hero(), SETTLED, k).front)
    assert area(posed.hero(hero(), 1.0, k).front) < area(posed.hero(hero(), 3.0, k).front)


@pytest.mark.parametrize(("mark", "rgb"), [("question", c.LOOK_RGB["hot"]), ("cross", c.LOOK_RGB["alert"])])
def test_marks_pop_in_after_the_subject(mark: str, rgb: tuple[int, int, int]) -> None:
    k = ctx(["a"], tint="rock")
    before = posed.hero(hero(mark), c.SHOT_MARK_AT_S - 0.1, k).front
    after = posed.hero(hero(mark), c.SHOT_MARK_AT_S + 0.5, k).front
    assert not has_rgb(before, rgb) and has_rgb(after, rgb)
    assert area(after) > area(posed.hero(hero(), c.SHOT_MARK_AT_S + 0.5, k).front)


def test_a_missing_sprite_raises_toon_error() -> None:
    with pytest.raises(ToonError):
        posed.hero(hero(), 1.0, ctx(["b"]))


def test_many_draws_more_copies_for_a_bigger_count_up_to_the_cap() -> None:
    k = ctx(["a"])
    two, six = (posed.many(ManyShot(kind="many", subject="a", count=n), 2.0, k).front for n in (2, 6))
    assert area(two) < area(six)
    cap = posed.many(ManyShot(kind="many", subject="a", count=c.SHOT_MANY_MAX), 2.0, k).front
    over = posed.many(ManyShot(kind="many", subject="a", count=c.SHOT_MANY_MAX * 5), 2.0, k).front
    assert np.array_equal(cap, over)
    xs = np.nonzero(six[..., 3].any(axis=0))[0]
    assert xs.min() >= c.SAFE_LEFT_PX - 10 and xs.max() <= c.SAFE_RIGHT_PX + 10


def test_many_texts_show_the_number_escaped() -> None:
    shot = ManyShot(kind="many", subject="a", count=3, number="35")
    events = posed.many_texts(shot, 1.0, 4.0)
    assert len(events) == 1 and events[0].startswith("Dialogue:") and "35" in events[0]
    assert "0:00:01.00" in events[0] and "0:00:04.00" in events[0]
    assert posed.many_texts(ManyShot(kind="many", subject="a", count=3), 1.0, 4.0) == []
    sneaky = posed.many_texts(ManyShot(kind="many", subject="a", count=3, number="3{\\b1}5"), 0.0, 1.0)
    assert "{\\b1}" not in sneaky[0]


def test_versus_puts_each_side_in_its_half_and_strikes_one() -> None:
    k = ctx(["a", "b"], tint="rock")
    shot = VersusShot(kind="versus", left="a", right="b", struck="right")
    early = posed.versus(shot, c.SHOT_STRIKE_AT_S - 0.2, k).front
    late = posed.versus(shot, c.SHOT_STRIKE_AT_S + 0.5, k).front
    mid = c.WIDTH // 2
    assert early[:, :mid, 3].sum() > 0 and early[:, mid:, 3].sum() > 0
    assert not has_rgb(early, c.LOOK_RGB["alert"]) and has_rgb(late[:, mid:], c.LOOK_RGB["alert"])
    assert not has_rgb(late[:, :mid], c.LOOK_RGB["alert"])
    none = posed.versus(VersusShot(kind="versus", left="a", right="b", struck="none"), 2.0, k).front
    assert not has_rgb(none, c.LOOK_RGB["alert"])


def test_cause_shows_the_effect_only_after_the_arrow() -> None:
    sprites = ctx(["a", "b"])
    shot = CauseShot(kind="cause", cause="a", effect="b")
    first = posed.cause(shot, c.SHOT_CAUSE_ARROW_S[0] - 0.1, sprites).front
    last = posed.cause(shot, c.SHOT_CAUSE_ARROW_S[1] + c.SHOT_ENTER_S + 0.2, sprites).front
    assert area(first) < area(last)
    with pytest.raises(ToonError):
        posed.cause(shot, 2.0, ctx(["a"]))


def test_detail_is_bigger_than_hero_and_follows_its_focus() -> None:
    k = ctx(["a"])
    big = posed.detail(DetailShot(kind="detail", subject="a", focus="centre"), SETTLED, k).front
    assert area(big) > area(posed.hero(hero(), SETTLED, k).front)
    top = posed.detail(DetailShot(kind="detail", subject="a", focus="top"), SETTLED, k).front
    bottom = posed.detail(DetailShot(kind="detail", subject="a", focus="bottom"), SETTLED, k).front
    assert centroid(top)[1] > centroid(bottom)[1], "framing the top part puts the sprite low in frame"

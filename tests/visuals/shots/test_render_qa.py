"""Locked tests of task p3h-detail-xray: the visual QA findings on the antikythera test render. A detail
stays off the captions and has smooth edges, and an xray keeps its inner subject secret until the scan.
"""

import numpy as np
import pytest

from pipeline import constants as c
from pipeline.schema import DetailShot, HeroShot, XrayShot
from pipeline.visuals.shots import look, moving, posed
from pipeline.visuals.shots.types import Ctx, Layer
from pipeline.visuals.toon.sprites import Sprite
from tests.visuals.shots.kit import LONG, blob, ctx, opaque

HOOK = 1.26  # s, a beat of three words at TOON_DRY_WORD_S
FOCI = ("centre", "top", "bottom", "left", "right")


def detail(focus: str) -> DetailShot:
    return DetailShot(kind="detail", subject="a", focus=focus)  # type: ignore[arg-type]


# detail: the caption rows


@pytest.mark.parametrize("focus", FOCI)
@pytest.mark.parametrize("aspect", [0.3, 1.0, 1.8])
def test_acceptance(focus: str, aspect: float) -> None:
    """At no time does a detail or its hard shadow reach a two-line caption."""
    for length in (HOOK, 10.0):
        k = Ctx({"a": blob("a", aspect=aspect)}, {"a": "gold"}, length, [])
        for t in (0.1, 0.25, c.CRITIC_FRAME_AT * length, length):
            rows = np.nonzero((posed.detail(detail(focus), t, k).front[..., 3] > 0).any(axis=1))[0]
            assert len(rows) and rows[-1] + c.LOOK_SHADOW_PX[1] < c.TOON_CAPTION_TOP, (length, t)


@pytest.mark.parametrize("focus", ["centre", "top"])
def test_a_detail_is_cut_and_not_shrunk(focus: str) -> None:
    """Still a crop: it runs off both sides of the frame and down to an inked edge over the captions."""
    front = posed.detail(detail(focus), c.CRITIC_FRAME_AT * LONG, ctx(["a"])).front
    solid = opaque(front)
    assert solid[:, 0].any() and solid[:, -1].any()
    last = int(np.nonzero(solid.any(axis=1))[0][-1])
    assert last >= c.TOON_FIT_BOTTOM - 3
    edge = front[last - c.SHOT_LINE_PX // 2][solid[last - c.SHOT_LINE_PX // 2]][:, :3]
    assert len(edge) > c.WIDTH / 2 and np.abs(edge - np.array(c.LOOK_RGB["line"])).max() <= 3


# detail: smooth edges


def bar(slope: float) -> Sprite:
    """A slanted bar of 600 px, as hard edged as a keyed painting: a 14 px outline on its left side and a
    2 px line down its middle."""
    yy, xx = np.mgrid[0:600, 0:600]
    x = xx - 120 - slope * yy
    inside = (x >= 0) & (x < 300) & (yy >= 4) & (yy < 596)
    line = inside & ((x < 14) | ((x >= 150) & (x < 152)))
    return Sprite(inside.astype(np.float32), line, "a")


def wobble(plane: np.ndarray, level: float) -> float:
    """How far (px, standard deviation) the first rise through `level` of each row is off a straight line."""
    xs = []
    for row in plane:
        i = int(np.nonzero((row[1:] >= level) & (row[:-1] < level))[0][0])
        xs.append(i + (level - row[i]) / (row[i + 1] - row[i]))
    y = np.arange(len(xs))
    return float(np.std(np.array(xs) - np.polyval(np.polyfit(y, xs, 1), y)))


def bar_rows(slope: float) -> Layer:
    """Rows of a detail in the middle of the bar, away from its ends and the cut."""
    k = Ctx({"a": bar(slope)}, {"a": "gold"}, LONG, [])
    rows: Layer = posed.detail(detail("centre"), c.CRITIC_FRAME_AT * LONG, k).front[400:1000]
    return rows


@pytest.mark.parametrize("slope", [0.3, 0.45])
def test_the_edges_of_an_enlarged_sprite_are_not_stairs(slope: float) -> None:
    """The bilinear sampling of a hard mask at twice its size wobbles by about 0.5 px."""
    rows = bar_rows(slope)
    assert wobble(rows[..., 3], 127.5) < 0.35, "the outside of the outline"
    assert wobble(rows[..., 0], 127.5) < 0.35, "the inside of the outline"


def test_smooth_edges_keep_the_ink_dark() -> None:
    """Not a blur of the picture: the outline stays solid ink and a 2 px line stays a dark line."""
    ink, fill = c.LOOK_RGB["line"][0], c.LOOK_TINTS["gold"][1][0]
    for row in bar_rows(0.3)[::50]:
        solid = np.nonzero(row[:, 3] >= 254.5)[0]
        inside = row[solid[0] : solid[-1], 0]
        assert (np.abs(inside[:40] - ink) <= 1).sum() >= 15, "of about 29 px"
        assert inside[200:450].min() < (ink + fill) / 2


def test_a_detail_leaves_the_other_shots_of_its_sprite_alone() -> None:
    """The sprite's cached picture is shared by every shot of the video."""
    k = Ctx({"a": bar(0.3)}, {"a": "gold"}, LONG, [])
    hero = HeroShot(kind="hero", subject="a", mark="none")
    before = posed.hero(hero, 2.0, k).front
    posed.detail(detail("centre"), 2.0, k)
    assert np.array_equal(posed.hero(hero, 2.0, k).front, before)


# xray


@pytest.mark.parametrize("length", [HOOK, LONG])
@pytest.mark.parametrize(("outer", "inner"), [(1.0, 1.0), (3.0, 0.4), (0.4, 3.0)])
def test_an_xray_opens_closed(outer: float, inner: float, length: float) -> None:
    """Until the scan starts there is one whole shell and no trace of what is in it: the picture does not
    depend on the inner subject."""
    shell, core = blob("shell", aspect=outer), blob("core", aspect=inner)
    shot = XrayShot(kind="xray", shell="shell", inner="core")
    scan_at = c.SHOT_XRAY_SCAN_S[0] / look.shot_time(1.0, length)
    shell_w = look.fit(shell, *c.SHOT_SUBJECT_BOX)
    for share in (0.03, 0.08, 0.15, 0.25, 0.5, 0.95):
        t = share * scan_at
        front = moving.xray(shot, t, Ctx({"shell": shell, "core": core}, {"shell": "rock", "core": "red"},
                                         length, [])).front
        other = moving.xray(shot, t, Ctx({"shell": shell, "core": blob("core", aspect=1.7)},
                                         {"shell": "rock", "core": "ice"}, length, [])).front
        assert np.array_equal(front, other), f"the inner subject shows at {t:.2f} s"
        columns = np.nonzero((front[..., 3] > 127).any(axis=0))[0]
        assert len(columns) and len(columns) == columns[-1] - columns[0] + 1, f"one piece at {t:.2f} s"
        assert len(columns) <= 1.12 * shell_w, "no wider than the entrance's overshoot"
        assert abs(columns.mean() - c.SHOT_FOCUS[0]) < 5

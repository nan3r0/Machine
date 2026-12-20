"""Locked tests of pipeline/visuals/shots/act.py (task p3h-act): the stickman on a stage, measured, not
compared to images.
"""

import numpy as np

from pipeline import constants as c
from pipeline.schema import ActShot, WordTiming
from pipeline.visuals.shots import act
from tests.visuals.shots.kit import centroid, ctx


def shot(**kw: str) -> ActShot:
    fields = {"kind": "act", "outfit": "doctor", "stage": "street", "pose": "point", "expression": "calm"}
    return ActShot.model_validate(fields | kw)


def test_the_stage_is_an_opaque_back_and_the_figure_a_front() -> None:
    pic = act.act(shot(), 1.0, ctx([]))
    assert pic.back is not None and pic.back.shape == (c.HEIGHT, c.WIDTH, 4)
    assert (pic.back[..., 3] >= 254.5).all()
    x, y = centroid(pic.front)
    assert abs(x - c.ACT_CENTRE_X) < 200 and y < c.ACT_GROUND
    ys = np.nonzero(pic.front[..., 3].any(axis=1))[0]
    assert ys.max() <= c.ACT_GROUND + 40, "the figure stands on the ground"


def test_outfits_poses_expressions_and_stages_change_the_picture() -> None:
    k = ctx([])
    base = act.act(shot(), 1.0, k)
    for change in ({"outfit": "sailor"}, {"pose": "sit"}, {"expression": "shock"}):
        assert not np.array_equal(act.act(shot(**change), 1.0, k).front, base.front), change
    lab = act.act(shot(stage="lab"), 1.0, k)
    assert lab.back is not None and base.back is not None and not np.array_equal(lab.back, base.back)


def test_moving_poses_scroll_the_stage_and_still_ones_do_not() -> None:
    k = ctx([])
    walk = [act.act(shot(pose="walk"), t, k).back for t in (1.0, 2.0)]
    sit = [act.act(shot(pose="sit"), t, k).back for t in (1.0, 2.0)]
    assert walk[0] is not None and walk[1] is not None and not np.array_equal(walk[0], walk[1])
    assert sit[0] is not None and sit[1] is not None and np.array_equal(sit[0], sit[1])


def test_the_mouth_moves_while_a_word_is_spoken() -> None:
    words = [WordTiming(word="Look", start=1.0, end=1.6)]
    speaking = ctx([], words=words)
    quiet = ctx([])
    during = act.act(shot(), 1.3, speaking).front
    assert not np.array_equal(during, act.act(shot(), 1.3, quiet).front)


def test_the_look_has_no_glow_and_uses_the_palette_line() -> None:
    front = act.act(shot(), 1.0, ctx([])).front
    solid = front[front[..., 3] >= 254.5][:, :3]
    line = np.array(c.LOOK_RGB["line"], np.float32)
    assert (np.abs(solid - line) <= 8).all(axis=1).any(), "outlines in the look's line colour"

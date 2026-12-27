"""Locked tests of the shared parts of pipeline/visuals/board/types.py (p3i-library-contracts): the
reveal clock every library function draws on by. No task lists this file, so it always runs.
"""

import pytest

from pipeline import constants as c
from pipeline.visuals.board import figure
from pipeline.visuals.board.types import done_at, reveal
from pipeline.visuals.toon.types import ToonError


@pytest.mark.parametrize("length", [0.5, 1.0, 1.7, 3.0, 10.0])
def test_a_full_reveal_ends_by_the_critic_frame_and_never_late(length: float) -> None:
    done = done_at(length)
    assert done <= c.CRITIC_FRAME_AT * length + 1e-9 and done <= c.BOARD_REVEAL_S + 1e-9
    assert reveal(done, length) == pytest.approx(c.BOARD_REVEAL_S)


def test_a_long_beat_reveals_in_real_time() -> None:
    assert reveal(0.4, 20.0) == 0.4 and done_at(20.0) == c.BOARD_REVEAL_S


@pytest.mark.parametrize("length", [0.0, -1.0])
def test_a_beat_needs_a_length(length: float) -> None:
    with pytest.raises(ToonError):
        reveal(0.5, length)


def test_ik_reaches_inside_and_stretches_outside() -> None:
    joint, end = figure.ik((0, 0), (100, 0), 80, 80)
    assert end == pytest.approx((100, 0)) and joint[1] > 0  # bend 1: below a rightward ray, y down
    assert abs(joint[0] ** 2 + joint[1] ** 2 - 80**2) < 1e-6
    _, knee_end = figure.ik((0, 0), (100, 0), 80, 80, bend=-1)
    assert figure.ik((0, 0), (100, 0), 80, 80, bend=-1)[0][1] < 0 and knee_end == pytest.approx((100, 0))
    joint, end = figure.ik((0, 0), (0, 500), 80, 80)
    assert joint == pytest.approx((0, 80)) and end == pytest.approx((0, 160))


def test_rot_turns_clockwise_on_screen() -> None:
    assert figure.rot((10, 0), 1.5707963267948966) == pytest.approx((0, 10))

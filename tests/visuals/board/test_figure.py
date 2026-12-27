"""Locked tests of pipeline/visuals/board/figure.py (task p3i-figure): the one cartoon figure, read as
joints and points."""

import math
from dataclasses import replace
from typing import get_args

import numpy as np
import pytest

from pipeline import constants as c
from pipeline.visuals.board import figure
from pipeline.visuals.board.figure import JOINTS, Action, Actor, Outfit
from pipeline.visuals.board.types import done_at
from pipeline.visuals.toon.types import ToonError
from tests.visuals.board.kit import COLOURS, LENGTHS, inked, inside, points, seg_dist

ACTIONS: tuple[Action, ...] = get_args(Action)
OUTFITS: tuple[Outfit, ...] = get_args(Outfit)
H = 300.0
GROUND = 1000.0


def actor(action: Action = "point", outfit: Outfit = "detective", **more: object) -> Actor:
    return replace(Actor(outfit, action, 500.0, GROUND, H), **more)  # type: ignore[arg-type]


def times(start: float, end: float, step: float = 0.05) -> list[float]:
    return [float(v) for v in np.arange(start, end + 1e-9, step)]


def test_the_closed_lists() -> None:
    assert set(ACTIONS) == {"walk", "point", "react", "carry", "sit", "wave", "swim", "look"}
    assert set(OUTFITS) == {"detective", "sailor", "diver", "doctor", "plain"}


@pytest.mark.parametrize("action", ACTIONS)
def test_every_joint_is_there(action: Action) -> None:
    pose = figure.joints(actor(action), 0.5, 3.0)
    assert set(pose.joints) == set(JOINTS) and pose.head_r > 0 and pose.hand_r > 0


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("length", [1.0, 4.0])
def test_some_joint_moves_in_every_second(action: Action, length: float) -> None:
    """Also a second after the beat, when the camera comes back."""
    a = actor(action)
    for start in times(0.0, length + 1.0, 0.25):
        first = figure.joints(a, start, length).joints
        moved = max(math.dist(first[j], figure.joints(a, u, length).joints[j])
                    for u in times(start, start + 1.0, 0.1) for j in JOINTS)
        assert moved >= c.BOARD_MOVE_SHARE * H, (action, start, moved)


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("facing", [1, -1])
def test_no_hand_crosses_the_face(action: Action, facing: int) -> None:
    a = actor(action, facing=facing)
    for t in times(0.0, 5.0):
        pose = figure.joints(a, t, 4.0)
        room = pose.head_r + pose.hand_r
        for side in ("back", "front"):
            shoulder, elbow, hand = (pose.joints[f"{side}_{j}"] for j in ("shoulder", "elbow", "hand"))
            assert seg_dist(pose.head, elbow, hand) > room, (action, facing, side, t)
            assert seg_dist(pose.head, shoulder, elbow) > pose.head_r, (action, facing, side, t)


@pytest.mark.parametrize("action", [a for a in ACTIONS if a != "swim"])
def test_soles_stay_on_the_ground(action: Action) -> None:
    a = actor(action)
    for t in times(0.0, 5.0):
        pose = figure.joints(a, t, 4.0)
        feet = [pose.joints["back_foot"][1], pose.joints["front_foot"][1]]
        assert max(feet) <= GROUND + 1e-6
        if action != "react":
            assert max(feet) >= GROUND - 0.01 * H, (action, t)


def test_a_standing_figure_is_its_height() -> None:
    pose = figure.joints(actor("look"), 0.3, 3.0)
    top = pose.head[1] - pose.head_r
    assert GROUND - top == pytest.approx(H, rel=0.1)


def test_the_outfit_and_the_face_do_not_change_the_body() -> None:
    poses = {(o, f): figure.joints(actor("wave", o, face=f), 0.7, 3.0)
             for o in OUTFITS for f in ("calm", "smile", "shock")}
    first = next(iter(poses.values()))
    assert all(p == first for p in poses.values())


@pytest.mark.parametrize("action", ACTIONS)
def test_facing_left_mirrors_about_x(action: Action) -> None:
    right, left = (figure.joints(actor(action, facing=f), 0.9, 3.0) for f in (1, -1))
    for j in JOINTS:
        assert left.joints[j] == pytest.approx((1000 - right.joints[j][0], right.joints[j][1]))


@pytest.mark.parametrize("action", ["walk", "carry"])
def test_a_walk_crosses_its_span_then_stays(action: Action) -> None:
    a = actor(action)
    half = c.BOARD_WALK_SPAN * H / 2
    hips = [figure.joints(a, t, 8.0).joints["hip"][0] for t in times(0.0, 10.0, 0.1)]
    assert hips[0] == pytest.approx(500 - half, abs=0.1 * H)
    assert max(hips) <= 500 + half + 0.1 * H and min(hips) >= 500 - half - 0.1 * H
    at_one = figure.joints(a, 1.0, 8.0).joints["hip"][0]
    assert at_one - hips[0] == pytest.approx(c.BOARD_WALK_SPEED * H, rel=0.25)
    back = figure.joints(actor(action, facing=-1), 0.0, 8.0).joints["hip"][0]
    assert back == pytest.approx(500 + half, abs=0.1 * H)


def test_a_carry_holds_its_hands_in_front_of_the_chest() -> None:
    pose = figure.joints(actor("carry"), 3.0, 8.0)
    hip, neck = pose.joints["hip"], pose.joints["neck"]
    for side in ("back", "front"):
        x, y = pose.joints[f"{side}_hand"]
        assert x > hip[0] and neck[1] - 0.05 * H <= y <= hip[1]


@pytest.mark.parametrize("bad", [{"height": 0.0}, {"height": -5.0}])
def test_a_bad_actor_is_refused(bad: dict[str, float]) -> None:
    with pytest.raises(ToonError):
        figure.joints(actor(**bad), 0.5, 2.0)
    with pytest.raises(ToonError):
        figure.joints(actor(), 0.5, 0.0)


@pytest.mark.parametrize("outfit", OUTFITS)
@pytest.mark.parametrize("action", ACTIONS)
def test_the_drawing_sits_on_its_joints(outfit: Outfit, action: Action) -> None:
    a = actor(action, outfit)
    got = figure.figure(a, 2.0, 3.0)
    pose = figure.joints(a, 2.0, 3.0)
    pts = points(got.marks)
    assert inside(pts, got.box) and len(pts) <= c.BOARD_POINTS_MAX
    for side in ("back", "front"):  # a hand is drawn as a disc on its joint
        near = np.linalg.norm(pts - pose.joints[f"{side}_hand"], axis=1)
        assert near.min() <= pose.hand_r * 1.5
    rim = np.abs(np.linalg.norm(pts - pose.head, axis=1) - pose.head_r)
    assert rim.min() <= 0.1 * pose.head_r  # the head is drawn round its centre
    assert {m.rgb for m in got.marks} <= COLOURS and got.letterings == ()
    assert all(m.kind != "line" or m.width > 0 for m in got.marks)


def test_outfits_differ() -> None:
    colours = {o: frozenset(m.rgb for m in figure.figure(actor("look", o), 2.0, 3.0).marks) for o in OUTFITS}
    assert len(set(colours.values())) == len(OUTFITS)


@pytest.mark.parametrize("length", LENGTHS)
def test_the_figure_is_drawn_on_by_the_pen(length: float) -> None:
    a = actor("look")
    got = figure.figure(a, length, length)
    assert got.done == pytest.approx(done_at(length))
    assert figure.figure(a, 0.0, length).marks == () and figure.figure(a, -0.2, length).marks == ()
    half = figure.figure(a, got.done * 0.4, length).marks
    assert 0 < inked(half) < 0.8 * inked(figure.figure(a, got.done, length).marks)
    assert not any(m.kind == "fill" for m in figure.figure(a, got.done * 0.3, length).marks)
    assert any(m.kind == "fill" for m in figure.figure(a, got.done, length).marks)


def test_the_same_actor_draws_the_same() -> None:
    a = actor("wave")
    one, two = figure.figure(a, 1.3, 3.0), figure.figure(a, 1.3, 3.0)
    assert np.array_equal(points(one.marks), points(two.marks))


def test_acceptance() -> None:
    """A detective walks in and points, a diver swims: both keep moving, no hand on a face, drawn in
    time, in the palette, inside their boxes."""
    for a in (actor("walk"), actor("point"), actor("swim", "diver", facing=-1)):
        for t in times(0.0, 4.0, 0.25):
            got = figure.figure(a, t, 3.0)
            assert inside(points(got.marks), got.box)
            pose = figure.joints(a, t, 3.0)
            assert seg_dist(pose.head, pose.joints["front_elbow"], pose.joints["front_hand"]) > pose.head_r
        assert figure.figure(a, done_at(3.0), 3.0).done <= c.CRITIC_FRAME_AT * 3.0

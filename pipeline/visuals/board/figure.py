"""The cartoon figure (Phase 3i, task p3i-figure; port of `person` and its poses of spike/toon/b9/sample.py
on branch spike/b9-sample). One body for every person: a big round head, dot eyes and brows, a coat,
jointed arms and legs with an ink outline, a hat when the outfit has one, the same proportions in every
outfit. The mouth never talks. Colours come from BOARD_PALETTE and BOARD_INK; shape coordinates are drawing
data here, as the glyphs are in ink.py. `ik` and `rot` are ported from shots/act.py and act_figure.py
(git 6a1d63d). Contract: signatures and docstrings are the Architect's.
"""

import math
from dataclasses import dataclass
from typing import Literal

from pipeline.visuals.board.types import Drawn

Pt = tuple[float, float]
Outfit = Literal["detective", "sailor", "diver", "doctor", "plain"]
Action = Literal["walk", "point", "react", "carry", "sit", "wave", "swim", "look"]
Face = Literal["calm", "smile", "shock"]
JOINTS = ("neck", "hip", "back_shoulder", "back_elbow", "back_hand", "front_shoulder", "front_elbow",
          "front_hand", "back_knee", "back_foot", "front_knee", "front_foot")


def rot(p: Pt, a: float) -> Pt:
    """`p` turned `a` radians about (0, 0); with y down a positive angle turns clockwise on screen."""
    return (p[0] * math.cos(a) - p[1] * math.sin(a), p[0] * math.sin(a) + p[1] * math.cos(a))


def ik(root: Pt, target: Pt, l1: float, l2: float, bend: int = 1) -> tuple[Pt, Pt]:
    """Two-bone chain from `root`: (joint, end). Out of reach the chain stretches straight at `target`.
    `bend` +1 puts the joint clockwise of the root-to-target ray on screen, y down (an elbow below a
    forward arm), -1 on the other side (a knee in front of a downward leg)."""
    dx, dy = target[0] - root[0], target[1] - root[1]
    d = math.hypot(dx, dy)
    if d < 1e-9:
        dx, dy, d = 1.0, 0.0, 1.0
    ux, uy = dx / d, dy / d
    if d >= l1 + l2:
        return (root[0] + ux * l1, root[1] + uy * l1), (root[0] + ux * (l1 + l2), root[1] + uy * (l1 + l2))
    along = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
    off = math.sqrt(max(l1 * l1 - along * along, 0.0)) * bend
    return (root[0] + ux * along - uy * off, root[1] + uy * along + ux * off), (root[0] + dx, root[1] + dy)


@dataclass(frozen=True)
class Actor:
    """Who the figure is and what it does in one beat. It stands with its soles on `ground` at `x` (for a
    walk or carry, `x` is the middle of its path), `height` world px from sole to the top of the head
    (no hat), facing right for `facing` 1 and mirrored for -1. `seed` varies its blink."""

    outfit: Outfit
    action: Action
    x: float
    ground: float
    height: float
    face: Face = "calm"
    facing: Literal[1, -1] = 1
    seed: int = 0


@dataclass(frozen=True)
class Pose:
    """The figure's joints at one moment, world px: `joints` has every name in JOINTS; a foot is the
    sole under the ankle. `head` is the head's centre and `head_r` its radius, `hand_r` a hand's."""

    joints: dict[str, Pt]
    head: Pt
    head_r: float
    hand_r: float


def joints(actor: Actor, t: float, length: float) -> Pose:
    """Where the joints are `t` seconds after the cue in a beat of `length` seconds. The outfit and the
    face change nothing here: the same proportions in every outfit. Motion runs on plain `t`, also past
    `length`. Rules:
    - In every one second window of the beat some joint moves at least BOARD_MOVE_SHARE x height.
    - No hand, and no forearm (elbow to hand), comes within `head_r` + `hand_r` of the head's centre,
      and no upper arm (shoulder to elbow) within `head_r`.
    - Except in a swim, no sole is ever below `ground`, and except in a react's hop the lower sole is on
      it; a sit rests on a stool drawn with the figure.
    - The top of the head is about `height` above `ground` when the figure stands.
    - A walk or carry starts BOARD_WALK_SPAN x height / 2 behind `x` (against `facing`), moves forward at
      BOARD_WALK_SPEED x height a second, and acts on the spot once BOARD_WALK_SPAN / 2 x height past
      `x`. A carry's hands hold the load in front of the chest.
    - `facing` -1 mirrors every joint about `x`.
    Raises ToonError for a height or length that is not over 0."""
    raise NotImplementedError


def figure(actor: Actor, t: float, length: float) -> Drawn:
    """The figure drawn at `joints(actor, t, length)`: limbs as `body` marks (ink outline under the limb's
    colour), a hand a disc centred on its joint, the head a disc on `head`, coat, shoes, the outfit's
    hat and trim, the face (dot eyes and brows; "shock" opens the eyes; a blink now and then; the mouth
    rests and never moves on its own), the stool of a sit. Drawing on: the pen draws the outline over the
    reveal (ink.draw_on with kind "body") and the colours fill in from BOARD_TINT_SHARE of it; from
    `done` every part is whole. Colours from BOARD_PALETTE and BOARD_INK only, never BOARD_ACCENT, and no
    lettering: no outfit carries CHANNEL_PRINT. Different outfits give different colours."""
    raise NotImplementedError

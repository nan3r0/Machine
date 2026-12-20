"""Shots that pose cast sprites in frame (Phase 3h, task p3h-shots-a): hero, many, versus, cause, detail.

Each drawer follows shots.types.Drawer: one subject idea, its entrance over SHOT_ENTER_S (look.pop),
the slow push (look.push), sprites through look.put with the plan's tint, about TOON_FOCUS, inside
SHOT_SUBJECT_BOX. A cast id with no sprite raises ToonError. Contract: signatures and docstrings are
the Architect's.
"""

from pipeline.schema import CauseShot, DetailShot, HeroShot, ManyShot, VersusShot
from pipeline.visuals.shots.types import Ctx, Picture


def hero(shot: HeroShot, t: float, ctx: Ctx) -> Picture:
    """The subject drops in centred on TOON_FOCUS's x; its mark (question, check, cross; none draws
    nothing) pops in at SHOT_MARK_AT_S above and to the right of it: the question mark in
    LOOK_RGB["hot"], the check in a LOOK_TINTS["gold"] colour, the cross in LOOK_RGB["alert"], each
    outlined in LOOK_RGB["stroke"]. The mark never covers the subject's middle."""
    raise NotImplementedError


def many(shot: ManyShot, t: float, ctx: Ctx) -> Picture:
    """min(count, SHOT_MANY_MAX) copies of the subject, all between SAFE_LEFT_PX and SAFE_RIGHT_PX,
    entering in a quick stagger; more copies cover more of the frame. The number, if any, is text
    (`many_texts`)."""
    raise NotImplementedError


def many_texts(shot: ManyShot, start: float, end: float) -> list[str]:
    """One ASS Dialogue event from start to end showing `number` at SHOT_TEXT_SIZE in the upper third,
    ASS-escaped (no override braces or line breaks get through), or [] when `number` is empty."""
    raise NotImplementedError


def versus(shot: VersusShot, t: float, ctx: Ctx) -> Picture:
    """`left` in the left half and `right` in the right half, SHOT_PAIR_GAP apart; at SHOT_STRIKE_AT_S
    the struck side (none: neither) is crossed out in LOOK_RGB["alert"]. Nothing is drawn across the
    other side."""
    raise NotImplementedError


def cause(shot: CauseShot, t: float, ctx: Ctx) -> Picture:
    """`cause` enters (top or left), an arrow grows toward the effect over SHOT_CAUSE_ARROW_S, then
    `effect` enters (bottom or right); before SHOT_CAUSE_ARROW_S[0] only the cause shows."""
    raise NotImplementedError


def detail(shot: DetailShot, t: float, ctx: Ctx) -> Picture:
    """The subject at SHOT_DETAIL_ZOOM times its hero size, framed on its `focus` part (centre, top,
    bottom, left or right of the sprite), so it overflows the frame on the other sides."""
    raise NotImplementedError

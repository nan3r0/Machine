"""The act shot (Phase 3h, task p3h-act; port of spike/act): a code-drawn stickman in a closed-list
outfit on a flat cartoon stage. Same head, limbs and proportions in every outfit. Drawn with
shots.draw, coloured from LOOK_RGB and LOOK_TINTS, numbers in ACT_* constants. One pose per beat (no
cue list); the mouth opens on the beat's words (`ctx.words`). Outfits, stages, poses and expressions
are the schema's Literals; more are a contract change. Contract: signatures and docstrings are the
Architect's.
"""

from pipeline.schema import ActShot
from pipeline.visuals.shots.types import Ctx, Picture


def act(shot: ActShot, t: float, ctx: Ctx) -> Picture:
    """`back` is the stage, opaque over the whole frame, scrolling at ACT_SPEED[pose] for walk, carry
    and run (still for the others); `front` is the figure standing on ACT_GROUND about ACT_CENTRE_X,
    easing into `pose` over ACT_BLEND_S, with `expression` and `outfit`. Different outfits, poses or
    expressions give different pictures at the same time."""
    raise NotImplementedError

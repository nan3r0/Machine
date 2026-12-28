"""The owner's rules as checks on the built scene (Phase 3i, task p3i-checks; docs/DESIGN.md and
.harness/handoffs/p3i-plan.md, "Owner rules as checks"). They read marks, boxes, letterings and camera keys,
never pixels, and run before the first frame is drawn. Contract: signatures and docstrings are the
Architect's.
"""

from pipeline.visuals.board.types import Scene

RULES = ("camera", "stays", "stray", "date", "count", "figure", "name", "reveal")
"""Each problem's rule, the second part of its text:
- camera: from frame to frame (1 / FPS) the view's centre moves at most BOARD_STEP_MAX of seen(view)'s
  width and the zoom changes by at most a factor BOARD_ZOOM_STEP_MAX; the last frame's view is the
  first frame's.
- stays: a thing's marks never lose a point once drawn (a mark count or a mark's points never shrink)
  while any of its box is inside seen(view).
- stray: every mark lies inside the station of its thing (scenery: its set's box).
- date: every Lettering of a date lies inside its frame (the page).
- count: a finished count has exactly `count` x `cell` marks, or one Lettering whose text is the stated
  number when `cell` is 0; at its cue + done the box of every copy (or the lettering) lies inside
  seen(view).
- figure: in every whole second of its beat some joint of a figure moves at least BOARD_MOVE_SHARE of
  the figure's height.
- name: the CHANNEL_PRINT words, whole and in order, are lettered on at most BOARD_NAME_MAX_SURFACES
  things; each appears for at least BOARD_NAME_HOLD_S inside seen(view) with its letters at least
  BOARD_NAME_MIN_PX high on screen (size x zoom), and no mark of a later thing covers its box.
- reveal: every thing of a beat is done drawing by types.judged_at(scene, beat), which lies inside the
  beat."""


def problems(scene: Scene) -> list[str]:
    """Every broken rule of `scene`, as "beat <i>: <rule>: <what was measured>" (the beat the thing or the
    frame belongs to; a rule about the whole video says "video" for the beat), [] when it keeps them all.
    Samples the camera every frame from 0 to scene.duration. Never raises for a broken rule; the
    renderer refuses to draw a scene with problems."""
    raise NotImplementedError("p3i-checks")

"""The owner's rules as checks on the built scene (Phase 3i, task p3i-checks; docs/DESIGN.md and
.harness/handoffs/p3i-plan.md, "Owner rules as checks"). They read marks, boxes, letterings and camera keys,
never pixels, and run before the first frame is drawn. Contract: signatures and docstrings are the
Architect's.
"""

from pipeline.visuals.board.types import Scene

RULES = ("camera", "paper", "stays", "stray", "date", "count", "figure", "name", "reveal")
"""Each problem's rule, the second part of its text. A thing's done frame is the first frame (a
multiple of 1 / FPS) more than 1 ms after cue + draw(cue + BOARD_REVEAL_S).done, so float error never
catches a drawing on its last stroke (ink.draw_object swaps its ink outlines for one fill at share 1);
its box and focus are that frame's Drawn's.
- camera: from frame to frame (1 / FPS) the view's centre moves at most BOARD_STEP_MAX of seen(view)'s
  width and the zoom changes by at most a factor BOARD_ZOOM_STEP_MAX (the frames of `problems`, the
  last step from the last frame to scene.duration); the view at scene.duration, where the loop starts
  again, is the first frame's.
- paper: every frame's screen(view) lies inside the union of the scenery things' boxes.
- stays: from its done frame on, a date's, count's or object's mark count and each mark's points never
  shrink while any of its box is inside screen(view) (a globe turns, a figure blinks and scenery moves,
  so they are not held to it).
- stray: every mark lies inside the station of its thing (scenery: its set's box).
- date: every Lettering of a date lies inside its frame (the page).
- count: from its done frame a count has exactly `count` x `cell` marks, or, when `cell` is 0, one
  Lettering whose text with its commas dropped is `count` written in digits ("1,200" for 1200); at its
  done frame the box of every copy (the points of marks[i x cell : (i + 1) x cell]) or of the lettering
  lies inside seen(view).
- figure: in every whole second from a figure's cue to its beat's end, some joint (Thing.pose) is, at
  some frame of that second, at least BOARD_MOVE_SHARE of its Thing.height from where it was at the
  second's start (as tests/visuals/board/test_figure.py measures it, so a motion that comes back within
  the second still counts).
- name: Letterings whose text is a CHANNEL_PRINT word stand on scenery things only, at most
  BOARD_NAME_MAX_SURFACES of them, each with all three words in order; each surface is inside seen(view)
  for at least BOARD_NAME_HOLD_S in one run, its letters at least BOARD_NAME_MIN_PX high on screen (size x
  zoom), and no point of a later thing's mark lies inside its letterings' boxes, nor does a later fill
  cover any of their centres (even-odd).
- reveal: every thing but scenery has its focus when set, else its box, inside seen(view) at its done
  frame; types.judged_at(scene, beat) lies inside the beat, and at that time every thing of
  Scene.shows[beat] (focus when set, else box) is inside seen(view)."""


def problems(scene: Scene) -> list[str]:
    """Every broken rule of `scene`, as "beat <i>: <rule>: <what was measured>" (the beat the thing or the
    frame belongs to; a rule about the whole video says "video" for the beat), [] when it keeps them all.
    Samples the camera at every frame (k / FPS) from 0 up to scene.duration, then at scene.duration.
    Never raises for a broken rule; the renderer refuses to draw a scene with problems."""
    raise NotImplementedError("p3i-checks")

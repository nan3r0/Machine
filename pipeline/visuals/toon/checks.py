"""Toon checks: every rule a built toon video must meet, run on `scene.build`'s result and the captions
(contract; p3g-checks implements it).

The spike's render.py at e2c22e7 (secs, check_events, check_camera, check_cues, check_lines,
check_overlays, check_globe, check_calendars, caption_rects and their helpers, lines 1836 to 2237 and
2489), with every number from constants.py ("Checks" and the layout, effects and scene blocks). Shared
code is imported, never copied: layout's union, body_rect, silhouette, entering and moving, scene's
shown_subjects, text_of and text_rects, effects' frame_spans. Deltas from the spike:
- the build runs no checks (p3g-scene); p3g-wire calls `check` on the build;
- layers are TOON_UNDER_LAYER and TOON_OVER_LAYER keys; there is no trail, so no trail rule;
- a backdrop line is checked against the headline's full-width band, from the top of the frame down
  to the lowest headline text box drawn in over.ass, not only against the text boxes (owner T3); a
  subject is still checked against the headline's text boxes;
- a line meets a box only when their spans overlap by more than half a frame (the spike's strict
  overlap made the previous scene's boxes live in a scene's first frame, see check_lines);
- check_cues pairs `Scene.calendars` with `Scene.dates` (None entries skipped) and reads
  `Scene.beat_times` and `Scene.locate_t`;
- `check_shown` is new (M3 bar 2): every shot with a target, other than wide, shows that target;
- no fill check: `layout.fit` already refuses a scene under TOON_FILL_MIN.

Every failure raises ToonError naming where (the `where` argument, "scene <n>" from `check`), what
failed and the time; the fragments the tests match are given in each docstring. Nothing is skipped
silently. A drawing is a Dialogue whose text holds "\\p1}"; it is a line when it is on a line layer
(under: ground, ice_line, ring; over: part, ring) and its path has no "b" command or it is drawn with a
clear fill ("\\1a&HFF&", effects.outline): filled dots and filled curves are not lines.
"""

from pipeline.visuals.toon.scene import Build, Scene
from pipeline.visuals.toon.types import Rect

Box = tuple[float, float, Rect, str]  # start s, end s, screen box, name ("caption", "headline", ...)


def secs(stamp: str) -> float:
    """An ASS time ("H:MM:SS.cc") in seconds."""
    raise NotImplementedError("p3g-checks")


def caption_rects(ass: str) -> list[tuple[float, float, Rect]]:
    """(start, end, box) of each caption Dialogue: centred on its \\pos, its text's measured width
    (diagram's width table at CAPTION_FONT_SIZE) at most the safe width, one TOON_CAP_LINE x
    CAPTION_FONT_SIZE line high, two when wider than the safe width (libass wraps it). Raises ToonError
    ("no position") for a caption without \\pos."""
    raise NotImplementedError("p3g-checks")


def check_events(build: Build) -> None:
    """Every Dialogue of under.ass and over.ass starts and ends inside one scene's [a, b], 1 / FPS
    allowed ("event outside"), and holds no control character ("control character"). In each counter
    scene the numbers of `Scene.counter_events` (its events whose text is not the label), read as
    numbers in time order, never go down ("counter goes down")."""
    raise NotImplementedError("p3g-checks")


def check_camera(scene: Scene, where: str) -> None:
    """No shot lasts over TOON_SHOT_MAX_S ("shot ... s"). A pull_out or follow the beats asked for (not
    auto) has a target that moves (`layout.moving`) within TOON_STILL_LOOKBACK_S from the shot's start
    ("on a still subject"). Between consecutive frames of one shot (no shot starts within one frame
    of the second), when the camera moved (TOON_CAM_ZOOM_WEIGHT x |dz| + |dcx| + |dcy| over
    TOON_CAM_EPS), some member moved in the TOON_STILL_LOOKBACK_S before it, not before `a` ("camera
    moves ... no subject moving")."""
    raise NotImplementedError("p3g-checks")


def check_cues(scene: Scene, where: str) -> None:
    """Every beat gets a shot of its own (not auto, not the globe) starting within 1 / FPS of its cue
    time in `beat_times` ("gets no shot of its own"); each placed calendar's last reveal lands within
    1 / FPS of its date's spoken time ("calendar lands off"); with a locate, the globe lights its place
    (g0 + globe.highlight_at) within 1 / FPS of `locate_t` ("globe lights")."""
    raise NotImplementedError("p3g-checks")


def check_shown(scene: Scene, where: str) -> None:
    """New (M3 bar 2: no empty frame). In every frame of a shot with a target and a kind other than
    wide (auto shots too), outside the globe, some instance of the target that its shot does not leave
    out shows (`layout.state` not None, scale over 0.01) with its body's centre (`layout.body_rect`
    through the frame's camera) inside the frame ("shows no <member id>"). A frame is free while the
    target is entering (a fall, a rise) or inside the first TOON_APPEAR_S of an appear segment."""
    raise NotImplementedError("p3g-checks")


def check_lines(build: Build, boxes: list[Box], where: str) -> None:
    """No line drawing (see the module docstring) crosses a box of `boxes` live at the same time (their
    spans overlap by more than half a frame: ASS times are centiseconds and scene windows are floats, so
    a line from a scene's first frame must not meet the previous scene's boxes), each box shrunk
    TOON_LINE_ALLOW px a side (every edge of every subpath, beziers flattened to 8 steps)
    ("line crosses <name>"). Over water, in every frame outside the globe, the waterline (TOON_WATER_Y
    through the frame's camera) is not inside a live box shrunk the same way ("waterline crosses")."""
    raise NotImplementedError("p3g-checks")


def check_globe(scene: Scene, over: list[str], boxes: list[Box], where: str) -> None:
    """In every frame of the locate span, the globe's box (its globe layer drawings live then, trimmed to
    the mask's window padded TOON_LINE_PX; the mask's first subpath covers the frame) meets no box of
    `boxes` live then ("the globe ... meets")."""
    raise NotImplementedError("p3g-checks")


def check_calendars(scene: Scene, over: list[str], where: str) -> None:
    """For each placed calendar, in every frame it shows (frame_spans of its start and end), read from
    its drawn layers (cal to cal_rings): a text half covered by a page on a higher layer fails ("half
    covers"); the uncovered texts are exactly one year and, with a month, one month ("calendar <year>
    shows"); the globe is off ("over the globe"); no shown subject's silhouette meets it ("on
    <member id>"); and no box of `scene.cuts_at` meets it ("on a line gap"). Every message starts
    "calendar <year>"."""
    raise NotImplementedError("p3g-checks")


def check_overlays(build: Build, captions: str) -> None:
    """The text over the art never hides a subject, and nothing cuts the art inside the frame:
    - no drawing holds "\\clip(" ("a clip cuts");
    - every caption box ends at or over SAFE_BOTTOM_PX ("below the safe zone");
    - in every frame outside the globe, each shown subject's silhouette stays in TOON_X_RANGE (1 px
      allowed) or wholly over or under the frame ("leaves the safe frame"); a live caption covers no
      shown subject's centre box (the middle half each way) or, in a wide shot, no part of the
      silhouette of a subject that can move during its beat (a motion other than still at `t`, or a
      slider) ("caption ... covers <member id>"); no other live box meets any silhouette ("<name> ...
      hides behind");
    - the boxes, with their names: captions ("caption"); THEORY (its drawn events, "THEORY"); each
      scene's headline (over.ass text events whose text is one of `Scene.headline`'s, starting within
      1 / FPS of `a`, live over [a, b), "headline"); in a counter scene the label (text `Scene.label`,
      from `counter_t` - 1 / FPS) and the numbers (the scene's other count-up events), each named by
      its shown text for the subject rule ("TRAVELED AS FAR AS ... hides behind") and "label" or
      "number" for check_lines; a number never meets the label ("number ... meets its label");
    - then check_globe for a scene with a locate, check_calendars for every scene, and check_lines
      with the captions, THEORY, the label and numbers, and each headline as its full-width band
      (top of the frame to its lowest box, live over [a, b))."""
    raise NotImplementedError("p3g-checks")


def check(build: Build, captions: str) -> None:
    """Every check: check_events, then per scene ("scene <n>", from 1) check_camera, check_cues and
    check_shown, then check_overlays."""
    raise NotImplementedError("p3g-checks")

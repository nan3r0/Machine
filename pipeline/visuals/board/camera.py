"""The one-take camera (Phase 3i, task p3i-ink; port of `camera` of spike/toon/b9/sample.py on branch
spike/b9-sample). Contract: signatures and docstrings are the Architect's.
"""

from bisect import bisect_right
from collections.abc import Sequence

from pipeline.visuals.board.types import Key, View
from pipeline.visuals.toon.types import ToonError


def view_at(keys: Sequence[Key], t: float) -> View:
    """The view at video time `t`: exactly a key's view at its time, between two keys the centre eased
    by smoothstep (3u^2 - 2u^3) and the zoom eased the same way in log space, so the camera leaves and
    reaches every key at rest and never jumps. Before the first key its view, after the last the last
    one's. Raises ToonError for no keys, for times that do not rise from key to key, or for a zoom that
    is not over 0."""
    if not keys:
        raise ToonError("the camera needs at least one key")
    times = [k.t for k in keys]
    if any(b <= a for a, b in zip(times, times[1:], strict=False)):
        raise ToonError(f"camera key times must rise: {times}")
    if any(k.view.zoom <= 0 for k in keys):
        raise ToonError("camera zoom must be over 0")
    if t <= times[0]:
        return keys[0].view
    if t >= times[-1]:
        return keys[-1].view
    i = bisect_right(times, t) - 1
    (t0, a), (t1, b) = (keys[i].t, keys[i].view), (keys[i + 1].t, keys[i + 1].view)
    u = (t - t0) / (t1 - t0)
    ease = u * u * (3 - 2 * u)
    return View(a.x + (b.x - a.x) * ease, a.y + (b.y - a.y) * ease, a.zoom * (b.zoom / a.zoom) ** ease)

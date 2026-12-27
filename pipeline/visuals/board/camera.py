"""The one-take camera (Phase 3i, task p3i-ink; port of `camera` of spike/toon/b9/sample.py on branch
spike/b9-sample). Contract: signatures and docstrings are the Architect's.
"""

from collections.abc import Sequence

from pipeline.visuals.board.types import Key, View


def view_at(keys: Sequence[Key], t: float) -> View:
    """The view at video time `t`: exactly a key's view at its time, between two keys the centre eased
    by smoothstep (3u^2 - 2u^3) and the zoom eased the same way in log space, so the camera leaves and
    reaches every key at rest and never jumps. Before the first key its view, after the last the last
    one's. Raises ToonError for no keys, for times that do not rise from key to key, or for a zoom that
    is not over 0."""
    raise NotImplementedError

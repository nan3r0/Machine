"""The globe (Phase 3i, task p3i-globe; port of `globe` of spike/toon/b9/sample.py on branch
spike/b9-sample) on the places of toon/globe.py: states, countries and seas, world.json names only. It
may import `find`, `project`, `ocean_cap` and the private ring loaders `_rings`, `_land` and `_front` of
toon/globe.py, which stays for this. Contract: signatures and docstrings are the Architect's.
"""

from pipeline.visuals.board.types import Drawn


def globe(place: str, x: float, y: float, r: float, t: float, length: float) -> Drawn:
    """A globe of radius `r` centred on (x, y) that turns to `place` (toon.globe.find) and colours it.
    Its marks are only: the disc filled BOARD_PALETTE["globe_sea"], land filled
    BOARD_PALETTE["globe_land"] with thin BOARD_INK coasts, the place filled BOARD_ACCENT (a sea by its
    own world.json rings, under the land; `ocean_cap` only aims the turn), and the disc's BOARD_INK
    outline. Nothing else: no cross, pin, circle, arrow or lettering. The pen draws the outline, then the
    globe turns over the reveal to face the place (its target lon and lat at the disc's centre) and the
    place is coloured from `done`. Its radius never changes: the camera zooms. Only rings with a point on
    the front are drawn, and coasts are thinned in proportion to `r` (a point about every r / 110 px),
    so every place at any radius stays within BOARD_POINTS_MAX. The place's own rings are thinned no
    coarser than about r / 330 px, and a ring that thinning would leave under 3 points stays whole, so
    no place vanishes. Coasts and fills are the projected rings, thinned and never wobbled; only the
    disc's outline is drawn by the pen. From `done` the globe faces the place's lon and lat
    (toon.globe.find). `focus` is the box of the place's accent fill from `done`. Raises ToonError
    naming a place world.json does not have."""
    raise NotImplementedError

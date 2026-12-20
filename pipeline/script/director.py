"""The director (Phase 3h, task p3h-director): one shot from the closed library per narration beat, from
one Gemini request on DIRECTOR_MODEL (never the writer model). The answer is untrusted: it becomes a
ShotPlan only through `parse`, and only a plan that passes validate.shot_problems is returned. Gemini
is called through the module (`gemini.generate_json`), so tests can replace it. Logs counts and
script ids only, never prompts or answers. Contract: signatures and docstrings are the Architect's.
"""

from collections.abc import Sequence
from typing import Any

from pipeline.schema import BeatVerdict, Script, ShotPlan
from pipeline.script.validate import Beat


class DirectorError(Exception):
    """The director's answer was rejected: the message is the first reason, clipped to REASON_MAX_CHARS."""


def schema() -> dict[str, Any]:
    """The JSON schema sent to Gemini: an object with `setting` (enum of the schema's Setting), `tints`
    (an array of {id, tint}, tint an enum of Tint) and `shots` (an array of flat objects: `beat`, `kind`
    (enum of the 11 kinds) and every param of every kind, each optional, enums for the Literal ones)."""
    raise NotImplementedError


def build_prompt(script: Script, beats: Sequence[Beat]) -> str:
    """The request: the beats (index and text), the cast (id, kind, prompt), each kind with what it
    shows and its params, the allowed values of every closed list (marks, directions, foci, struck,
    outfits, stages, poses, expressions), the settings and the tints, and the rules: one shot per beat
    in order; subject fields are cast ids; never one kind twice in a row; every drawn cast id gets a
    tint, fixed for the video; numbers, years and places are written as in their beat; dust only on
    hero and xray with a plain subject, rarely; and the loop line, quoted, is not a beat: it closes the
    video on beat 0's shot, so beat 0's shot must also work as the last image."""
    raise NotImplementedError


def parse(answer: dict[str, Any], script: Script) -> ShotPlan:
    """The answer as a ShotPlan: shots sorted by `beat`, which must be exactly 0 to n - 1; each shot
    built from its kind's own fields only (fields of other kinds, null and "" are dropped); tints from
    the {id, tint} pairs. Raises DirectorError with the first reason when the answer does not build a
    ShotPlan, the script with it does not validate (schema.Script), or validate.shot_problems finds a
    problem."""
    raise NotImplementedError


def direct(script: Script) -> ShotPlan:
    """A plan for `script`: up to DIRECTOR_ATTEMPTS calls of gemini.generate_json(DIRECTOR_MODEL,
    prompt, schema()); the retry's prompt adds the first rejection's reason. Raises DirectorError when
    every attempt is rejected; GeminiError propagates at once."""
    raise NotImplementedError


def redo(script: Script, verdicts: Sequence[BeatVerdict]) -> ShotPlan:
    """One more call after a critic fail: the prompt adds the current plan (`script.shots`, which must
    be set) and each failed verdict's beat and reason. The new plan must pass `parse`; raises
    DirectorError otherwise (no retry). GeminiError propagates."""
    raise NotImplementedError

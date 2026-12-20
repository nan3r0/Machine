"""The director (Phase 3h, task p3h-director): one shot from the closed library per narration beat, from
one Gemini request on DIRECTOR_MODEL (never the writer model). The answer is untrusted: it becomes a
ShotPlan only through `parse`, and only a plan that passes validate.shot_problems is returned. Gemini
is called through the module (`gemini.generate_json`), so tests can replace it. Logs counts and
script ids only, never prompts or answers. Contract: signatures and docstrings are the Architect's.
"""

import json
import logging
from collections.abc import Sequence
from types import UnionType
from typing import Any, Literal, Union, get_args, get_origin

from pydantic import ValidationError

from pipeline import constants as c
from pipeline.schema import BeatVerdict, Script, Setting, Shot, ShotPlan, Tint
from pipeline.script import gemini
from pipeline.script.validate import Beat, beats, shot_problems

log = logging.getLogger(__name__)

_SHOT_CLASSES = {get_args(cls.model_fields["kind"].annotation)[0]: cls for cls in get_args(get_args(Shot)[0])}
_SHOWS = {
    "hero": "one subject centred, dropping in, with a mark (none, question, check or cross)",
    "locate": "a globe turning to a named place",
    "timeline": "a calendar from a start year or date to an optional end, as written in the beat",
    "many": "many copies of one subject; number is the figure when the beat names one",
    "xray": "a shell scanned to show what is inside: shell is the outer, inner the hidden one",
    "crack": "a subject breaking open; inner is what shows inside, optional",
    "versus": "myth against answer: left and right side by side, struck is the one crossed out",
    "cause": "cause then effect: cause leads to effect",
    "travel": "the camera follows one subject in a direction",
    "detail": "a close crop on one part of a subject",
    "act": "a stickman in an outfit acting on a flat stage",
}


class DirectorError(Exception):
    """The director's answer was rejected: the message is the first reason, clipped to REASON_MAX_CHARS."""


def _reject(reason: str) -> DirectorError:
    return DirectorError(reason[: c.REASON_MAX_CHARS])


def _json_type(annotation: Any) -> dict[str, Any]:
    if get_origin(annotation) in (Union, UnionType):
        annotation = next(a for a in get_args(annotation) if a is not type(None))
    if get_origin(annotation) is Literal:
        return {"type": "string", "enum": list(get_args(annotation))}
    return {"type": {int: "integer", bool: "boolean"}.get(annotation, "string")}


def _fields() -> dict[str, dict[str, Any]]:
    """Every param of every kind, by name; the kinds that share a name share its type."""
    return {
        name: _json_type(field.annotation)
        for cls in _SHOT_CLASSES.values()
        for name, field in cls.model_fields.items()
        if name != "kind"
    }


def schema() -> dict[str, Any]:
    """The JSON schema sent to Gemini: an object with `setting` (enum of the schema's Setting), `tints`
    (an array of {id, tint}, tint an enum of Tint) and `shots` (an array of flat objects: `beat`, `kind`
    (enum of the 11 kinds) and every param of every kind, each optional, enums for the Literal ones)."""
    tint = {"type": "object", "properties": {"id": {"type": "string"}, "tint": _json_type(Tint)},
            "required": ["id", "tint"]}
    shot = {"type": "object", "required": ["beat", "kind"], "properties": {
        "beat": {"type": "integer"}, "kind": {"type": "string", "enum": list(_SHOT_CLASSES)}, **_fields()}}
    return {"type": "object", "required": ["setting", "tints", "shots"], "properties": {
        "setting": _json_type(Setting), "tints": {"type": "array", "items": tint},
        "shots": {"type": "array", "items": shot}}}


def _kind_line(kind: str) -> str:
    params = [f"{n}{'' if f.is_required() else ' (optional)'} {_allowed(f.annotation)}".strip()
              for n, f in _SHOT_CLASSES[kind].model_fields.items() if n != "kind"]
    return f"- {kind}: {_SHOWS[kind]}. Params: {', '.join(params)}"


def _allowed(annotation: Any) -> str:
    values = _json_type(annotation).get("enum")
    return f"({'|'.join(values)})" if values else ""


def build_prompt(script: Script, beats: Sequence[Beat]) -> str:
    """The request: the beats (index and text), the cast (id, kind, prompt), each kind with what it
    shows and its params, the allowed values of every closed list (marks, directions, foci, struck,
    outfits, stages, poses, expressions), the settings and the tints, and the rules: one shot per beat
    in order; subject fields are cast ids; never one kind twice in a row; every drawn cast id gets a
    tint, fixed for the video; numbers, years and places are written as in their beat; dust only on
    hero and xray with a plain subject, rarely; and the loop line, quoted, is not a beat: it closes the
    video on beat 0's shot, so beat 0's shot must also work as the last image."""
    beat_lines = "\n".join(f"{i}: {b.text}" for i, b in enumerate(beats))
    cast_lines = "\n".join(f"- {m.id} ({m.kind}): {m.prompt}" for m in script.cast)
    return (
        "You direct a short explainer video. Pick one shot for each narration beat.\n\n"
        f"Beats (index: text):\n{beat_lines}\n\nCast (id, kind, look):\n{cast_lines}\n\n"
        "Shots:\n" + "\n".join(_kind_line(k) for k in _SHOT_CLASSES) + "\n\n"
        f"Answer with one shot per beat, in order, each with its beat index and kind, plus the setting "
        f"{_allowed(Setting)} and a tint {_allowed(Tint)} for every cast id you draw, fixed for the whole "
        "video. Fields that name a cast member must be cast ids from the list. Never use the same kind "
        "twice in a row. Each shot shows what its beat says; use only the params the shot lists. Numbers, "
        "years and places are written as they are in their beat. Dust only on hero and xray, with a plain "
        "subject, and rarely.\n"
        f'The loop line "{script.loop_line}" is not a beat: the video closes on beat 0\'s shot after it, '
        "so beat 0's shot must also work as the last image."
    )


def _build_shot(raw: Any, index: int) -> Shot:
    cls = _SHOT_CLASSES.get(raw.get("kind")) if isinstance(raw, dict) else None
    if cls is None:
        raise _reject(f"beat {index}: unknown kind")
    own = {k: v for k, v in raw.items() if k in cls.model_fields and v is not None and v != ""}
    try:
        return cls.model_validate(own)  # type: ignore[no-any-return]
    except ValidationError as error:
        first = error.errors()[0]
        raise _reject(f"beat {index} {'.'.join(str(p) for p in first['loc'])}: {first['msg']}") from None


def parse(answer: dict[str, Any], script: Script) -> ShotPlan:
    """The answer as a ShotPlan: shots sorted by `beat`, which must be exactly 0 to n - 1; each shot
    built from its kind's own fields only (fields of other kinds, null and "" are dropped); tints from
    the {id, tint} pairs. Raises DirectorError with the first reason when the answer does not build a
    ShotPlan, the script with it does not validate (schema.Script), or validate.shot_problems finds a
    problem."""
    raw = answer.get("shots")
    if not isinstance(raw, list) or not all(isinstance(s, dict) for s in raw):
        raise _reject("shots: not a list of objects")
    raw = sorted(raw, key=lambda s: s["beat"] if isinstance(s.get("beat"), int) else -1)
    if [s.get("beat") for s in raw] != list(range(len(raw))):
        raise _reject("shots: beat indexes must be exactly 0 to n - 1, once each")
    try:
        tints = {t["id"]: t["tint"] for t in answer.get("tints") or []}
        plan = ShotPlan(setting=answer.get("setting"), tints=tints,  # type: ignore[arg-type]
                        beats=[_build_shot(s, i) for i, s in enumerate(raw)])
        data = {**script.model_dump(mode="json"), "shots": plan.model_dump(mode="json")}
        full = Script.model_validate_json(json.dumps(data))
    except (ValidationError, KeyError, TypeError) as error:
        first = error.errors()[0] if isinstance(error, ValidationError) else None
        raise _reject(first["msg"] if first else f"tints: not a list of {{id, tint}} ({error!r})") from None
    if problems := shot_problems(full):
        raise _reject(problems[0])
    return plan


def _ask(script: Script, prompt: str) -> ShotPlan:
    return parse(gemini.generate_json(c.DIRECTOR_MODEL, prompt, schema()), script)


def direct(script: Script) -> ShotPlan:
    """A plan for `script`: up to DIRECTOR_ATTEMPTS calls of gemini.generate_json(DIRECTOR_MODEL,
    prompt, schema()); the retry's prompt adds the first rejection's reason. Raises DirectorError when
    every attempt is rejected; GeminiError propagates at once."""
    prompt = build_prompt(script, beats(script))
    reason = ""
    for attempt in range(1, c.DIRECTOR_ATTEMPTS + 1):
        retry = f"\n\nYour previous answer was rejected: {reason}. Fix it." if reason else ""
        try:
            return _ask(script, prompt + retry)
        except DirectorError as error:
            reason = reason or str(error)
            log.warning("director: %s attempt %d of %d rejected", script.id, attempt, c.DIRECTOR_ATTEMPTS)
    raise _reject(reason)


def redo(script: Script, verdicts: Sequence[BeatVerdict]) -> ShotPlan:
    """One more call after a critic fail: the prompt adds the current plan (`script.shots`, which must
    be set) and each failed verdict's beat and reason. The new plan must pass `parse`; raises
    DirectorError otherwise (no retry). GeminiError propagates."""
    if script.shots is None:
        raise _reject("redo needs a plan to fix")
    failed = "\n".join(f"- beat {v.beat}: {v.reason[: c.REASON_MAX_CHARS]}" for v in verdicts if not v.passed)
    prompt = (f"{build_prompt(script, beats(script))}\n\nThe current plan:\n"
              f"{json.dumps(script.shots.model_dump(mode='json'))}\n\n"
              f"A reviewer found these beats' pictures wrong. Change those shots:\n{failed}")
    return _ask(script, prompt)

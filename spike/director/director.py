"""Director spike: one shot per beat from one Gemini request, checked in code, one retry with the reason.

Shot table and params follow .harness/handoffs/p3h-plan.md. The model's answer is untrusted: it is
only parsed and checked here, never printed raw.
"""

from typing import Any

from pipeline import constants as c
from pipeline.schema import Script
from pipeline.script import gemini

MODEL = c.CHECKER_MODEL  # never the writer model (writer quota)
MARKS = ["none", "question", "check", "cross"]
DIRECTIONS = ["down", "up", "left", "right"]
FOCI = ["centre", "top", "bottom", "left", "right"]
STRUCK = ["none", "left", "right"]
OUTFITS = ["doctor", "sailor", "detective"]
STAGES = ["street", "lab"]
POSES = ["walk", "point", "carry", "react", "sit", "run"]
EXPRESSIONS = ["calm", "smirk", "shock", "grit", "strain"]
# kind: (what it shows, params it needs). subject and other are cast ids; the rest are plain values.
SHOTS: dict[str, tuple[str, tuple[str, ...]]] = {
    "hero": ("one subject centred, with a mark: none, question, check or cross", ("subject", "mark")),
    "locate": ("a globe turning to a named place", ("place",)),
    "timeline": (
        "a calendar from a start year or date to an optional end, as written in the beat",
        ("start",),
    ),
    "many": (
        "many copies of one subject; count is how many, number the figure shown if the beat names one",
        ("subject", "count"),
    ),
    "xray": (
        "a shell scanned to reveal what is inside: subject is the shell, other the hidden inner",
        ("subject", "other"),
    ),
    "crack": ("a subject breaking open; other is what shows inside, optional", ("subject",)),
    "versus": (
        "myth against answer: subject on the left, other on the right, struck is the one crossed out",
        ("subject", "other", "struck"),
    ),
    "cause": ("cause then effect: subject causes other", ("subject", "other")),
    "travel": (
        "the camera follows one subject in a direction: down, up, left or right",
        ("subject", "direction"),
    ),
    "detail": (
        "a close crop on one part of a subject; focus is centre, top, bottom, left or right",
        ("subject", "focus"),
    ),
    "act": ("a stickman in an outfit acts on a flat stage", ("outfit", "stage", "pose", "expression")),
}
SHOT_KINDS = tuple(SHOTS)
_CAST_FIELDS = ("subject", "other")
_STR = {"type": "string"}


def _enum(values: list[str]) -> dict[str, Any]:
    return {"type": "string", "enum": values}


SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "shots": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "beat": {"type": "integer"},
                    "kind": _enum(list(SHOT_KINDS)),
                    "subject": _STR,
                    "other": _STR,
                    "mark": _enum(MARKS),
                    "place": _STR,
                    "start": _STR,
                    "end": _STR,
                    "count": {"type": "integer"},
                    "number": _STR,
                    "struck": _enum(STRUCK),
                    "direction": _enum(DIRECTIONS),
                    "focus": _enum(FOCI),
                    "outfit": _enum(OUTFITS),
                    "stage": _enum(STAGES),
                    "pose": _enum(POSES),
                    "expression": _enum(EXPRESSIONS),
                },
                "required": ["beat", "kind"],
            },
        }
    },
    "required": ["shots"],
}


def build_prompt(script: Script, beats: list[str]) -> str:
    """The request text: beats, cast, the 11 shots with each param's meaning and the rules."""
    beat_lines = "\n".join(f"{i}: {text}" for i, text in enumerate(beats))
    cast_lines = "\n".join(f"- {m.id} ({m.kind}): {m.prompt}" for m in script.cast)
    shot_lines = "\n".join(
        f"- {kind}: {what}. Params: {', '.join(params)}" for kind, (what, params) in SHOTS.items()
    )
    return (
        "You direct a short explainer video. Pick one shot for each narration beat.\n\n"
        f"Beats (index: text):\n{beat_lines}\n\nCast (id, kind, look):\n{cast_lines}\n\n"
        f"Shots:\n{shot_lines}\n\n"
        "Answer with one shot per beat, in order, each with its beat index and kind. "
        "subject and other must be cast ids from the list. Never use the same kind in two beats in a row. "
        "Each shot shows what its beat says; use only the params the shot lists. "
        f"Allowed values: mark {MARKS}; struck {STRUCK}; direction {DIRECTIONS}; focus {FOCI}; "
        f"outfit {OUTFITS}; stage {STAGES}; pose {POSES}; expression {EXPRESSIONS}."
    )


def check(answer: dict[str, Any], script: Script, beats: list[str]) -> list[str]:
    """Every rejection reason, [] when the plan is good."""
    shots = answer.get("shots")
    if not isinstance(shots, list) or len(shots) != len(beats):
        return [f"expected {len(beats)} shots, got {len(shots) if isinstance(shots, list) else 'none'}"]
    cast_ids = {m.id for m in script.cast}
    problems: list[str] = []
    for i, shot in enumerate(shots):
        if not isinstance(shot, dict) or shot.get("kind") not in SHOTS:
            problems.append(f"beat {i}: unknown kind")
            continue
        if shot.get("beat") != i:
            problems.append(f"beat {i}: wrong beat index {shot.get('beat')!r}")
        for field in SHOTS[shot["kind"]][1]:
            if shot.get(field) in (None, ""):
                problems.append(f"beat {i}: {shot['kind']} needs {field}")
        problems += [
            f"beat {i}: {field} {shot[field]!r} is not a cast id"
            for field in _CAST_FIELDS
            if shot.get(field) not in (None, "") and shot[field] not in cast_ids
        ]
        if i and isinstance(shots[i - 1], dict) and shots[i - 1].get("kind") == shot["kind"]:
            problems.append(f"beat {i}: kind {shot['kind']} repeats")
    return problems


def direct(script: Script, beats: list[str]) -> dict[str, Any]:
    """Plan, problems of the first answer and of the retry (one retry, carrying the first reason).

    Raises gemini.GeminiError when a request fails. The retry answer is returned even when it
    still has problems, so the spike reports it.
    """
    prompt = build_prompt(script, beats)
    first = gemini.generate_json(MODEL, prompt, SCHEMA)
    first_problems = check(first, script, beats)
    if not first_problems:
        return {"plan": first, "first_problems": [], "retry_problems": None}
    retry_prompt = f"{prompt}\n\nYour previous answer was rejected: {first_problems[0]}. Fix it."
    second = gemini.generate_json(MODEL, retry_prompt, SCHEMA)
    return {"plan": second, "first_problems": first_problems, "retry_problems": check(second, script, beats)}

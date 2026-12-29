"""The reveal mark, the rules for the Gemini voice, and the new loop line (task p3i-voice-writer; plan
.harness/handoffs/p3i-voice-plan.md, "Reveal mark" and "Length model"; owner 2026-12-28 and 2026-12-29).

Contract, by the Architect (p3i-voice-contracts):
- `validate.predicted_seconds(script: Script) -> float` replaces the Kokoro model and takes the script:
  TTS_SECONDS_PER_SYLLABLE * syllables(script.narration_text()) + TTS_TAG_PAUSE_S *
  len(script.pause_points()). A tag pause counts at the 1.2 s the render lengthens it to. `problems`
  keeps its "narration: predicted ... seconds" line for a script outside TIKTOK_SECONDS.
- `validate.problems` also refuses:
  - an ellipsis ("..", or "…") in spoken text (hook, every scene's narration, loop_line):
    "<label>: contains an ellipsis", labels as `_fields` gives them. The TTS pauses long there.
  - a reveal with no question before it: no word before the reveal scene's first word (the hook
    included) ends a question as Script.pause_points finds them. "scene <n> reveal: no question before it".
  The schema already refuses more than one reveal and a reveal on the first scene.
- New scripts only (`problems` does not call these, so approved scripts still render):
  - `validate.reveal_problem(script) -> str | None`: "reveal: no scene is marked" when no scene has
    `reveal`, else None.
  - `validate.loop_line_problem(script) -> str | None`, the new rule: the loop line is a complete
    sentence that runs into the hook. A problem, starting "loop_line:", when after trailing whitespace,
    closing quotes and brackets it does not end in ".", "!" or "?", or ends in an ellipsis.
- The writer (`generate.write_script`) asks for a `reveal` boolean on each scene: the scene items of its
  response schema hold `"reveal": {"type": "boolean"}`. An answer scene without the key is not the
  reveal. The writer carries it into the Script; `rewrite_line` keeps it. The writer refuses
  a loop line the new rule finds a problem with (GenerateError), as it refuses a closed one today, so
  the batch asks once more and then leaves the script out. A flag would not do: the owner reviews only
  the finished video, and an unfinished loop line is what made the voice add "30" to antikythera. A
  missing reveal is not refused: the batch flags it with scene None, as it flags the hook cap. The
  prompt asks for the reveal mark, a complete loop line sentence, no ellipses, and a hook that never
  names the answer.
- queue/approved/: every script keeps the words of its hook and scenes (WORDS below, hashed with
  ellipses taken out). Their ellipses become a comma or a full stop. antikythera-mechanism, which gate
  G2 renders, gets its reveal, and its loop line becomes a complete sentence that runs into the hook
  (owner, 2026-12-29); that is the one loop line this task rewords. blood-falls predicts about 59 s
  under the new model: it is the owner's to decide, and the only approved script allowed to fail, and
  only on length.
"""

import hashlib
import re
from pathlib import Path
from typing import Any

import pytest

from pipeline import constants
from pipeline.schema import Script
from pipeline.script import generate, validate
from pipeline.script.generate import GenerateError
from tests.script.scripts import FILLER, make_script, scene
from tests.script.test_batch import run, setup, slug, writer_answer
from tests.script.test_generate import PUBLISH, SOURCE, answer, install, outside_block

ROOT = Path(__file__).resolve().parents[2]
APPROVED = sorted((ROOT / "queue" / "approved").glob("*.json"))
LOW_S, HIGH_S = constants.TIKTOK_SECONDS
PER_SYLLABLE_S = constants.TTS_SECONDS_PER_SYLLABLE
TAG_S = constants.TTS_TAG_PAUSE_S
# Hook and scene words of every approved script on 2026-12-29: (count, sha256 prefix).
WORDS = {
    "antikythera-mechanism": (156, "55d817614fd14b78"),
    "blood-falls": (138, "b048e1cd3a169e97"),
    "clever-hans": (162, "76942ccdf9c3bce4"),
    "face-on-mars": (130, "bdc7ac7c111e56b0"),
    "linear-b": (143, "c73273ce158eb706"),
    "mechanical-turk": (128, "944467c2e747989c"),
    "perytons": (139, "2b1f8563d6aa3cb1"),
    "sample-65s": (147, "dfddfbc884f27066"),
}
SHORT_ON_LENGTH = {"blood-falls"}
QUESTION = "Who made the sound?"


def load(path: Path) -> Script:
    return Script.model_validate_json(path.read_text(encoding="utf-8"))


def spoken(script: Script) -> tuple[int, str]:
    """The hook's and scenes' words; the loop line is left out, since the new loop rule may reword it."""
    text = " ".join([script.hook, *(s.narration for s in script.scenes)])
    text = text.replace("…", " ").replace("...", " ")
    words = [w for w in (re.sub(r"[^\w'-]", "", x.lower()) for x in text.split()) if w]
    return len(words), hashlib.sha256(" ".join(words).encode()).hexdigest()[:16]


def marked(reveal: int, first: str = FILLER) -> Script:
    """make_script with a question ending scene 2 (index 1) and scene `reveal` (0-based) marked."""
    texts = [first, f"{FILLER} {QUESTION}", *[FILLER] * 5]
    scenes = [{**scene(text, [101 + i]), "reveal": i == reveal} for i, text in enumerate(texts)]
    return make_script(scenes=scenes)


# ---- acceptance -----------------------------------------------------------------------------------


def test_acceptance() -> None:
    """G2's script carries its reveal, passes and ends on a full loop sentence, and no approved script
    lost a word."""
    g2 = load(ROOT / "queue" / "approved" / "antikythera-mechanism.json")
    assert [s.reveal for s in g2.scenes].count(True) == 1
    assert validate.problems(g2) == [] and validate.reveal_problem(g2) is None
    assert validate.loop_line_problem(g2) is None
    assert spoken(g2) == WORDS[g2.id]
    good = marked(2)
    assert validate.problems(good) == [] and validate.reveal_problem(good) is None
    assert validate.loop_line_problem(make_script(loop_line="And it all began like this.")) is None


# ---- the length model -----------------------------------------------------------------------------


def test_predicted_seconds_count_syllables_and_lengthened_tags() -> None:
    script = marked(2)
    want = PER_SYLLABLE_S * validate.syllables(script.narration_text()) + TAG_S * len(script.pause_points())
    assert len(script.pause_points()) == 2  # the hook, and the question right before the reveal
    assert validate.predicted_seconds(script) == pytest.approx(want)


def body_for(syllables: int) -> list[dict[str, Any]]:
    """Seven scenes of 150 words: "over" (2 syllables) with "word" (1) or "memory" (3) to make up
    `syllables`, short enough to stay under NARRATION_MAX_CHARS."""
    odd, other = (syllables - 300, "memory") if syllables >= 300 else (300 - syllables, "word")
    assert 0 <= odd <= 150, syllables
    pool = [other] * odd + ["over"] * (150 - odd)
    return [scene(" ".join(pool[i::7]), [101]) for i in range(7)]


def predicted_for(seconds: float) -> Script:
    """Hook "Listen." and loop line "Gone." (2 syllables each), one tag after the hook."""
    syllables = round((seconds - TAG_S) / PER_SYLLABLE_S) - 4
    return make_script(hook="Listen.", loop_line="Gone.", scenes=body_for(syllables))


def length_problems(script: Script) -> list[str]:
    return [m for m in validate.problems(script) if m.startswith("narration") and "seconds" in m]


@pytest.mark.parametrize("seconds", [LOW_S + 0.5, HIGH_S - 0.5])
def test_inside_the_new_bounds_passes(seconds: float) -> None:
    script = predicted_for(seconds)
    assert LOW_S < validate.predicted_seconds(script) < HIGH_S
    assert length_problems(script) == []


@pytest.mark.parametrize("seconds", [LOW_S - 0.5, HIGH_S + 0.5])
def test_outside_the_new_bounds_fails(seconds: float) -> None:
    assert length_problems(predicted_for(seconds))


def test_each_tag_adds_its_lengthened_pause() -> None:
    plain = make_script(scenes=[scene(FILLER, [101 + i]) for i in range(7)])
    asking = make_script(scenes=[scene(f"{FILLER}?", [101 + i]) for i in range(7)])
    assert len(asking.pause_points()) == len(plain.pause_points()) + 7
    gained = validate.predicted_seconds(asking) - validate.predicted_seconds(plain)
    assert gained == pytest.approx(7 * TAG_S)


# ---- ellipses and the reveal in problems ----------------------------------------------------------


@pytest.mark.parametrize(("field", "text", "label"), [
    ("hook", "It came back... again.", "hook"),
    ("hook", "It came back… again.", "hook"),
    ("loop_line", "And it all began.. like this.", "loop_line"),
])
def test_an_ellipsis_in_spoken_text_is_refused(field: str, text: str, label: str) -> None:
    found = validate.problems(make_script(**{field: text}))
    assert f"{label}: contains an ellipsis" in found, found


def test_an_ellipsis_in_a_narration_names_the_scene() -> None:
    scenes = [scene(FILLER, [101 + i]) for i in range(7)]
    scenes[3] = scene(f"{FILLER}... and then", [104])
    assert "scene 4 narration: contains an ellipsis" in validate.problems(make_script(scenes=scenes))


def test_a_decimal_or_a_single_full_stop_is_not_an_ellipsis() -> None:
    script = make_script(hook="It was 3.5 metres. Then quiet.")
    assert not any("ellipsis" in m for m in validate.problems(script))


def test_a_reveal_after_a_question_passes() -> None:
    assert validate.problems(marked(2)) == []
    assert validate.problems(marked(4)) == []


def test_a_reveal_with_no_question_before_it_is_refused() -> None:
    """The question sits in scene 2, so a reveal on scene 2 has none before it."""
    assert "scene 2 reveal: no question before it" in validate.problems(marked(1))


def test_a_question_in_the_hook_counts() -> None:
    scenes = [{**scene(FILLER, [101 + i]), "reveal": i == 1} for i in range(7)]
    assert validate.problems(make_script(hook="What made the sound?", scenes=scenes)) == []


# ---- new-script rules -----------------------------------------------------------------------------


def test_a_new_script_without_a_reveal_is_a_problem_only_for_new_scripts() -> None:
    plain = make_script()
    found = validate.reveal_problem(plain)
    assert found is not None and found.startswith("reveal:"), found
    assert validate.problems(plain) == []
    assert validate.reveal_problem(marked(2)) is None


@pytest.mark.parametrize("loop_line", [
    "And it all began like this.", "And it all began like this!", "Or did it?",
    'They called it "the Bloop."', "It all began here.)", "It ended in the U.S.",
])
def test_a_complete_loop_line_passes(loop_line: str) -> None:
    assert validate.loop_line_problem(make_script(loop_line=loop_line)) is None


@pytest.mark.parametrize("loop_line", [
    "Yet it all began when people believed that", "Which is why, even now,", "And it all began with:",
    "And it all began like this...", "And it all began like this…", "And then…)",
])
def test_an_unfinished_loop_line_is_a_problem(loop_line: str) -> None:
    found = validate.loop_line_problem(make_script(loop_line=loop_line))
    assert found is not None and found.startswith("loop_line:"), found


def test_problems_does_not_apply_the_loop_or_reveal_rules() -> None:
    assert validate.problems(make_script(loop_line="Yet it all began when people believed that")) == []


# ---- the writer -----------------------------------------------------------------------------------


def with_question(**overrides: Any) -> dict[str, Any]:
    """The writer answer of test_generate with scene 2 ending on a question."""
    data = answer(**overrides)
    data["scenes"][1] = {**data["scenes"][1], "narration": f"{FILLER} {QUESTION}"}
    return data


def test_the_prompt_asks_for_the_reveal_loop_and_pacing_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = install(monkeypatch, answer())
    generate.write_script(SOURCE, "the-bloop", PUBLISH)
    rules = outside_block(fake.calls[0][1]).lower()
    for phrase in ("reveal", "complete sentence", "ellips", "never name the answer"):
        assert phrase in rules, phrase
    assert "mid-sentence" not in rules, "the old loop rule is gone"


def test_the_schema_asks_each_scene_for_a_reveal(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = install(monkeypatch, answer())
    generate.write_script(SOURCE, "the-bloop", PUBLISH)
    scene_item = fake.calls[0][2]["properties"]["scenes"]["items"]
    assert scene_item["properties"]["reveal"] == {"type": "boolean"}


def test_the_writer_carries_the_reveal(monkeypatch: pytest.MonkeyPatch) -> None:
    data = with_question()
    data["scenes"] = [{**s, "reveal": i == 3} for i, s in enumerate(data["scenes"])]
    install(monkeypatch, data)
    script = generate.write_script(SOURCE, "the-bloop", PUBLISH)
    assert [s.reveal for s in script.scenes] == [i == 3 for i in range(len(script.scenes))]


def test_a_scene_without_the_key_is_not_the_reveal(monkeypatch: pytest.MonkeyPatch) -> None:
    install(monkeypatch, answer())
    assert not any(s.reveal for s in generate.write_script(SOURCE, "the-bloop", PUBLISH).scenes)


def test_the_writer_refuses_an_unfinished_loop_line(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = install(monkeypatch, answer(loop_line="Yet it all began when people believed that"))
    with pytest.raises(GenerateError, match="loop_line"):
        generate.write_script(SOURCE, "the-bloop", PUBLISH)
    assert len(fake.calls) == 1


def test_the_writer_accepts_a_complete_loop_line(monkeypatch: pytest.MonkeyPatch) -> None:
    install(monkeypatch, answer(loop_line="And it all began like this."))
    assert generate.write_script(SOURCE, "the-bloop", PUBLISH).loop_line == "And it all began like this."


def test_a_rewrite_keeps_the_reveal(monkeypatch: pytest.MonkeyPatch) -> None:
    install(monkeypatch, {"narration": FILLER})
    script = generate.rewrite_line(marked(3), 3, SOURCE, "not supported")
    assert [s.reveal for s in script.scenes] == [i == 3 for i in range(7)]


def test_a_rewrite_dropping_the_question_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    install(monkeypatch, {"narration": FILLER})
    with pytest.raises(GenerateError, match="reveal"):
        generate.rewrite_line(marked(2), 1, SOURCE, "not supported")


# ---- the batch ------------------------------------------------------------------------------------


def flag_lines(body: str, script_id: str) -> list[str]:
    return [line for line in body.splitlines() if line.startswith(f"- {script_id}")]


def writes(fake: Any, name: str) -> int:
    return sum(1 for _, slug_, kind in fake.calls if slug_ == name and kind == "write")


UNFINISHED = "Yet it all began when people believed that"


def test_the_batch_flags_a_missing_reveal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """writer_answer marks no scene."""
    dirs, fake = setup(tmp_path, monkeypatch, count=1)
    assert run(dirs) == 0
    assert list(dirs.written()) == [slug(1)]
    lines = flag_lines(dirs.body(), slug(1))
    assert any("reveal" in line for line in lines), lines
    assert writes(fake, slug(1)) == 1


def test_an_unfinished_loop_line_is_asked_again(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    dirs, fake = setup(tmp_path, monkeypatch, count=1)
    fake.write = lambda name, n: {**writer_answer(fake.sources[name]),
                                  **({"loop_line": UNFINISHED} if n == 0 else {})}
    assert run(dirs) == 0
    assert dirs.written()[slug(1)].loop_line == writer_answer(fake.sources[slug(1)])["loop_line"]
    assert writes(fake, slug(1)) == 2


def test_an_unfinished_loop_line_twice_is_left_out(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    dirs, fake = setup(tmp_path, monkeypatch, count=2)
    fake.write = lambda name, n: {**writer_answer(fake.sources[name]),
                                  **({"loop_line": UNFINISHED} if name == slug(1) else {})}
    assert run(dirs) == 0
    assert list(dirs.written()) == [slug(2)]
    assert writes(fake, slug(1)) == constants.SCRIPT_ATTEMPTS
    assert "loop_line" in dirs.body().split("## Left out", 1)[1]


# ---- queue/approved -------------------------------------------------------------------------------


@pytest.mark.parametrize("path", APPROVED, ids=lambda p: p.stem)
def test_no_approved_script_changed_a_spoken_word(path: Path) -> None:
    """Only the scripts approved on 2026-12-29 are pinned; later ones are new."""
    script = load(path)
    if script.id in WORDS:
        assert spoken(script) == WORDS[script.id]


@pytest.mark.parametrize("path", APPROVED, ids=lambda p: p.stem)
def test_approved_scripts_pass_the_new_rules(path: Path) -> None:
    script = load(path)
    found = validate.problems(script)
    if script.id in SHORT_ON_LENGTH:
        assert found == length_problems(script), found
    else:
        assert found == [], found
    assert not any("..." in t or "…" in t for t in (script.hook, script.loop_line,
                                                     *(s.narration for s in script.scenes)))

"""Loop line into the hook, and a short hook (task p4f-loop-line, owner 2026-12-07 and 2026-12-08).

The loop line stops mid-sentence and the hook's first words finish it, so the replay runs on with
no seam. A loop line that ends a sentence ("." "!" "?" or an ellipsis, also before closing quotes
or brackets) is rejected by the writer, so the batch asks once more and then leaves the script out.
A hook over `constants.HOOK_MAX_WORDS` spoken words (numbers counted as the voice reads them) is
not rejected: the batch flags it for the owner, at no Gemini call. Both rules are for new scripts
only: `validate.problems`, which render, upload and the queue check run on approved scripts, does
not apply them.
"""

from pathlib import Path
from typing import Any

import pytest

from pipeline import constants
from pipeline.schema import Flag
from pipeline.script import batch, generate, validate
from pipeline.script.generate import GenerateError
from tests.script.scripts import make_script
from tests.script.test_batch import (
    FakeGemini,
    capped_script,
    capped_source,
    run,
    setup,
    slug,
    without_reveal_flag,
    writer_answer,
)
from tests.script.test_generate import PUBLISH, SOURCE, answer, install, outside_block

CAP = constants.HOOK_MAX_WORDS
# p3i-voice-writer turns the loop rule around (owner, 2026-12-28): its tests are in
# tests/script/test_reveal.py. The hook cap cases here stay.
OLD_LOOP_RULE = pytest.mark.retired_by("p3i-voice-writer")


def words(count: int) -> str:
    return " ".join(["quiet"] * count) + "."


# --- validate: the loop line --------------------------------------------------------------------

@pytest.mark.parametrize("loop_line", [
    "Yet it all began when people believed that",
    "Yet it all began when people believed that,",
    "And the answer starts with one word:",
    "Which is why, even now,  ",
    "It ended in the U.S",
])
@OLD_LOOP_RULE
def test_loop_line_that_runs_on_passes(loop_line: str) -> None:
    assert validate.loop_line_problem(make_script(loop_line=loop_line)) is None


@pytest.mark.parametrize("loop_line", [
    "Still listening.", "Still listening!", "Still listening?", "Still listening...",
    "Still listening…", "Still listening.  ", 'They said "still listening."',
    "They were still listening.)", "They said “still listening?”",
])
@OLD_LOOP_RULE
def test_loop_line_that_ends_a_sentence_is_a_problem(loop_line: str) -> None:
    found = validate.loop_line_problem(make_script(loop_line=loop_line))
    assert found is not None and found.startswith("loop_line:"), found


# --- validate: the hook cap ---------------------------------------------------------------------

def test_hook_at_the_cap_passes() -> None:
    assert validate.hook_problem(make_script(hook=words(CAP))) is None


def test_hook_over_the_cap_names_count_and_cap() -> None:
    found = validate.hook_problem(make_script(hook=words(CAP + 1)))
    assert found is not None and found.startswith("hook:"), found
    assert str(CAP + 1) in found and str(CAP) in found.replace(str(CAP + 1), "", 1)


def test_hook_numbers_count_as_spoken() -> None:
    """"1976" is voiced "nineteen seventy-six", two words, so this written-at-the-cap hook is over."""
    hook = "In 1976 a " + " ".join(["quiet"] * (CAP - 3)) + "."
    assert len(hook.split()) == CAP
    assert validate.hook_problem(make_script(hook=hook)) is not None


def test_problems_does_not_apply_the_new_rules() -> None:
    """Approved scripts (five of six end their loop line with a full stop) must still render and
    upload, and validate.problems is what render_one, youtube and the queue check run."""
    script = make_script(hook=words(CAP + 4), loop_line="Still listening.")
    assert validate.problems(script) == []


# --- the writer -------------------------------------------------------------------------------

def test_prompt_carries_the_hook_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = install(monkeypatch, answer())
    generate.write_script(SOURCE, "the-bloop", PUBLISH)
    rules = outside_block(fake.calls[0][1]).lower()
    for phrase in (f"at most {CAP} spoken words", "first 4 words", "open on a date or a place",
                   "mood adjective", "contradiction", "direct question", "supposedly", "allegedly",
                   "scene 1 must not repeat"):
        assert phrase in rules, phrase


@OLD_LOOP_RULE
def test_prompt_carries_the_old_loop_rule(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = install(monkeypatch, answer())
    generate.write_script(SOURCE, "the-bloop", PUBLISH)
    rules = outside_block(fake.calls[0][1]).lower()
    assert "mid-sentence" in rules and "first words finish" in rules


@OLD_LOOP_RULE
def test_writer_rejects_a_closed_loop_line(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = install(monkeypatch, answer(loop_line="Still listening."))
    with pytest.raises(GenerateError, match="loop_line"):
        generate.write_script(SOURCE, "the-bloop", PUBLISH)
    assert len(fake.calls) == 1


def test_writer_keeps_a_long_hook(monkeypatch: pytest.MonkeyPatch) -> None:
    install(monkeypatch, answer(hook=words(CAP + 3)))
    assert generate.write_script(SOURCE, "the-bloop", PUBLISH).hook == words(CAP + 3)


# --- the batch --------------------------------------------------------------------------------

def flag_lines(body: str, script_id: str) -> list[str]:
    return without_reveal_flag([line for line in body.splitlines() if line.startswith(f"- {script_id}")])


def writes(fake: FakeGemini, name: str) -> int:
    return sum(1 for _, slug_, kind in fake.calls if slug_ == name and kind == "write")


def answer_with(fake: FakeGemini, name: str, **overrides: Any) -> dict[str, Any]:
    return {**writer_answer(fake.sources[name]), **overrides}


def test_long_hook_is_flagged_once_and_written(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    dirs, fake = setup(tmp_path, monkeypatch, count=1)
    fake.write = lambda name, n: answer_with(fake, name, hook=words(CAP + 2))
    assert run(dirs) == 0
    assert dirs.written()[slug(1)].hook == words(CAP + 2)
    [line] = flag_lines(dirs.body(), slug(1))
    assert "hook" in line and str(CAP + 2) in line
    assert writes(fake, slug(1)) == 1 and "rewrite" not in [kind for *_, kind in fake.calls]


@OLD_LOOP_RULE
def test_closed_loop_line_is_asked_again(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    dirs, fake = setup(tmp_path, monkeypatch, count=1)
    fake.write = lambda name, n: answer_with(fake, name, loop_line="Still listening." if n == 0
                                             else "Still listening,")
    assert run(dirs) == 0
    assert list(dirs.written()) == [slug(1)]
    assert writes(fake, slug(1)) == 2


@OLD_LOOP_RULE
def test_closed_loop_line_twice_is_left_out(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    dirs, fake = setup(tmp_path, monkeypatch, count=2)
    fake.write = lambda name, n: answer_with(
        fake, name, loop_line="Still listening." if name == slug(1) else "Still listening,")
    assert run(dirs) == 0
    assert list(dirs.written()) == [slug(2)]
    assert writes(fake, slug(1)) == constants.SCRIPT_ATTEMPTS
    body = dirs.body()
    assert "## Left out" in body
    assert "loop_line" in body.split("## Left out", 1)[1]


def test_body_with_three_script_flags_still_fits() -> None:
    """test_batch_hook.py sizes the body for a hook and a loop line flag per script; the hook cap
    adds a third."""
    written = [(capped_script(n, src), src) for n in range(1, constants.SCRIPTS_PER_BATCH + 1)
               for src in [capped_source(n)]]
    reason = "r" * constants.REASON_MAX_CHARS
    flags = [Flag(script_id=s.id, scene=i, reason=reason)
             for s, _ in written for i in range(constants.SCENES_MAX)]
    flags += [Flag(script_id=s.id, scene=None, reason=f"{label}: " + reason)
              for s, _ in written for label in ("hook", "loop line", "hook")]
    assert len(batch.pr_body(written, flags, [], exhausted=False)) <= constants.PR_BODY_MAX_CHARS


@OLD_LOOP_RULE
def test_acceptance(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    dirs, fake = setup(tmp_path, monkeypatch, count=2)

    def write(name: str, n: int) -> dict[str, Any]:
        if name == slug(1):
            return answer_with(fake, name, hook=words(CAP + 1),
                               loop_line="Still listening." if n == 0 else "Still listening,")
        return answer_with(fake, name, hook=words(CAP))

    fake.write = write
    assert run(dirs) == 0
    written = dirs.written()
    assert sorted(written) == [slug(1), slug(2)]
    assert written[slug(1)].loop_line == "Still listening,"
    [line] = flag_lines(dirs.body(), slug(1))
    assert "hook" in line and str(CAP + 1) in line
    assert flag_lines(dirs.body(), slug(2)) == []
    assert writes(fake, slug(1)) == 2 and writes(fake, slug(2)) == 1

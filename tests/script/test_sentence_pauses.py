"""Sentence ends and the pause after each (task p3e-pauses, .harness/handoffs/p3e-pauses-plan.md).

The voice and the length model share one rule, so the silence Kokoro's output gets is exactly the
silence validate predicts. Public function in pipeline/script/validate.py (kokoro.py imports it):

`sentence_pauses(text, sentence_s, question_s) -> list[tuple[str, float]]`
- A sentence ends at a run of `.`, `!` or `?`, plus any closing quotes or brackets right after it
  (`"`, `'`, `)`, U+201D, U+2019), that is followed by whitespace or the end of the text. So "3.5"
  and "U.S." inside a word do not end a sentence; "Wait..." before a space does.
- Each sentence comes back stripped, its inner text unchanged, in order. Text after the last end
  is one more sentence. Blank text gives [].
- The pause after a sentence is `question_s` if its end run holds `?` or `!`, else `sentence_s`.
  The last sentence always gets 0.0: no silence after the narration ends.
"""

import pytest

from pipeline.script import validate

S, Q = 1.0, 2.0  # distinct from the constants, so the arguments must be what is used


@pytest.mark.parametrize(("text", "expected"), [
    ("It ended.", [("It ended.", 0.0)]),
    ("What was it? Nobody knew. Gone.",
     [("What was it?", Q), ("Nobody knew.", S), ("Gone.", 0.0)]),
    ("Really?! Yes.", [("Really?!", Q), ("Yes.", 0.0)]),
    ("Stop! Now", [("Stop!", Q), ("Now", 0.0)]),
    ("Wait... and then?", [("Wait...", S), ("and then?", 0.0)]),
    ("about 3.5 million. Then more.", [("about 3.5 million.", S), ("Then more.", 0.0)]),
    ('He called it "Bloop." Then silence.', [('He called it "Bloop."', S), ("Then silence.", 0.0)]),
    ("It said “why?” Nobody knew.", [("It said “why?”", Q), ("Nobody knew.", 0.0)]),
    ("no stop at all", [("no stop at all", 0.0)]),
    ("  Listen.   The sea.  ", [("Listen.", S), ("The sea.", 0.0)]),
    ("Who?\nNobody.", [("Who?", Q), ("Nobody.", 0.0)]),
])
def test_sentences_and_their_pauses(text: str, expected: list[tuple[str, float]]) -> None:
    assert validate.sentence_pauses(text, S, Q) == expected


@pytest.mark.parametrize("text", ["", "   ", "\n\t"])
def test_blank_text_has_no_sentences(text: str) -> None:
    assert validate.sentence_pauses(text, S, Q) == []


def test_no_text_is_lost() -> None:
    text = "The sea went quiet. Then what? A sound. Louder! It was ice, 3.5 km away... Gone"
    parts = validate.sentence_pauses(text, S, Q)
    assert " ".join(sentence for sentence, _ in parts) == text
    assert [pause for _, pause in parts] == [S, Q, S, Q, S, 0.0]

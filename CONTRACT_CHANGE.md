# CONTRACT_CHANGE: p3g-validate

**Test:** `tests/script/test_validate_toon.py::test_a_cue_that_matches_a_word_still_gets_the_text_check`, the three `counter_cue` cases.

**Why it is wrong:** the test body builds `{"beat": ..., "counter_cue": item, "locate": item["locate"]}` before picking by `kind`. The `counter_cue` cases use scene index 1, which has no `locate`, so they raise `KeyError: 'locate'` before validate runs. No implementation can pass them. PLAN.md is not involved.

Introduced in d200158 (the mypy typing pass). The 5d0f23b form used one setter lambda per kind, so the `counter_cue` cases never touched `locate`.

**What it should say:** look the target up only for the chosen kind, for example

```python
target = item if kind == "counter_cue" else item["locate"] if kind == "locate" else item["beats"][0]
```

**Checked:** calling `problems()` with the same three `counter_cue` inputs gives a `scene 2 counter_cue` problem for each (markup, bidi mark, URL).

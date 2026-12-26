# Handoff: p3h-writer-slim-tests (Architect, before p3h-writer-slim)

## Goal
Narrow the locked p3g cases that make the writer, batch or validate produce or check a toon spec for new
scripts, keep the cast, sprite and respec cases, and check that YAML 17 is ready.

## Status
done. Five test files and this file; no pipeline code. YAML 17 is **not** ready as written: see "Gaps in YAML 17".

## What changed (and why)
All five files belong to done tasks, so they always run. Every case passes on today's code and on the slim writer.
`write_spec` (the respec dispatch) keeps the same schema fields, prompt rules and cleaning until p3h-retire, so the
spec cases moved to it instead of being deleted.

`tests/script/test_generate_toon.py`
| Case | Change | Reason |
|---|---|---|
| helpers | new `Asked` fake (answers only the scene fields the schema asks for), `ask_writer`, `fill` (write_spec on the old sample-65s), `spec_rules` | the writer cases get a spec answer today and a slim one after |
| `test_acceptance` | writer: cast and narration only; specs through `write_spec` | new scripts have no spec |
| `test_schema_asks_for_a_cast_and_flat_scene_specs` | split: `test_schema_asks_for_a_cast` (writer), `test_write_spec_schema_asks_for_flat_scene_specs` | same |
| `test_prompt_carries_the_spec_rules` | split: `test_prompt_carries_the_cast_rules` (writer), `test_write_spec_prompt_carries_the_spec_rules` | same |
| `test_a_field_validate_would_reject_is_dropped` (17) | runs on `write_spec` | the cleaning lives on there |
| bad cast member (4), repeated id, cast past its cap | cast checked in both calls, spec in `write_spec` | cast rules stay. The cap case's extra member had no `kind`, so it was dropped for that and never tested the cap; it has one now |
| `test_a_cast_member_no_scene_uses_is_dropped` | `write_spec` only, renamed | a slim scene names no member, so the writer cannot know |
| `test_an_unusable_scene_raises_after_one_call` (4) | removed; its cases joined `test_write_spec_rejects_after_one_call` | the writer has no scene spec |
| `test_a_cast_with_no_usable_member_raises_after_one_call` | new | the removed case also covered this: a cast the cleaning empties must stay a rejected answer, not a script with no cast |
| two `rewrite_line` cases | start from the old fixture script | the writer no longer makes one with a spec |
| `test_write_spec_cleans_like_the_writer` | removed | same as the "cue not said" case above |

`tests/script/test_spec_writer.py`
| Case | Change | Reason |
|---|---|---|
| `test_prompt_carries_the_t8_rules` | split: kind and sprite wording in both prompts; accent, order, camera, year and label in `write_spec`'s | new scripts have no spec |
| missing kind (3), `test_kinds_are_kept` | cast in both calls, spec in `write_spec` | same |
| accent, beat order, hook word, still camera (2), moving camera, year, label (2), theory (2) | run on `write_spec` | same |
| `test_write_spec_cleans_by_the_t8_rules` | removed | the cases above now run on `write_spec` |

The other three have no case removed or narrowed:
- `test_validate_toon.py`: docstring, and the id `empty` is now `empty beside specs`. It stays a problem.
- `test_spec_rules.py`, `test_batch_toon.py`: docstrings only. Their specs are what respec still sends through
  `validate.problems`, `batch._check_toon` and `batch.pr_body`.

## Decisions made
1. Empty means the whole script. A cast script skips the ToonScene rules only when **every** scene's
   `visual.data` is empty. A mix is a damaged old file and would crash the toon renderer, so it stays a problem.
   YAML 17 reads as if the skip were per scene; the locked case rejects that.
2. The cast rules (`_cast_problems`) apply to a slim script as before.
3. An empty or missing cast still gives a script with no cast (until retire). A cast that cleaning empties is an error.
4. The batch still checks the headline's numbers on a slim script and shows "Text:" lines. Nothing in the shots look
   draws the headline, so this is only a false flag at worst; p3h-retire decides.

### Rulings on today's three findings
All three are prompt wording, so they are one contract change to YAML 17. The Flux prefix stays as it is. No model call
was made, so none of this is proven on the real models; the first weekly run after the merge shows it.
1. **Undrawable cast** (`pixel-grid`, `sun-beam`): approved. The cast rules, shared by the writer and `write_spec`, get
   "It is one solid thing with a clear outline: never light, a shadow, a pattern, a grid or an idea."
   No word filter in code: it would refuse a lighthouse or a light bulb.
2. **Cut-off figure** (`teacher`): approved, same line for characters: "A character is one whole figure, head to feet, in
   a plain standing or sitting pose." The prefix already asks for a fully visible subject, and the key check's
   `border` check is meant to catch a subject that touches the image edge, so this only lowers how often it happens.
3. **Refused harmless prompt** ("subtle posture shift"): approved, covered by the plain pose. Which words set the filter
   off is unknown. A refusal is flagged as today.

The rule does not repair prompts already in the queue, and a repaint sends the same words again: backlog row 1.

## Gaps in YAML 17 (outside this task's paths, to apply before launch)
Both crashes below come from running the scratch version; neither is caught by a locked test today.
- **G1, blocks: the key check crashes on a slim script.** `preflight.dry_flags` calls `scene.build`, which raises
  pydantic's `ValidationError` on `{}`; only `ToonError` is caught, so `main` dies. Today the PR then opens without its
  "Sprite keys" section; with p3h-workflow-a a failed key-check means no PR, so every weekly run with a slim script
  whose sprites all key is lost. `preflight.py` is not in YAML 17's paths. Fix: skip a script with no visual.data.
- **G2, blocks: the PR body crashes on a slim script.** `batch._spec_line({})` raises `KeyError: 'ground'` before any script
  is written, so the whole batch is lost after its Gemini calls. In YAML 17's paths, but untested.
- **G3: `test_writer_slim.py` is weak.** Its writer case checks only the schema, so a prompt that keeps every spec rule
  passes. Its validate case already passes on today's code: the message is "scene 1: not a toon scene", which it does
  not look for. The cases below close both.
- **G4: merge order.** YAML 17 may be built beside p3h-workflow-a but must merge after it and p3h-shots-job: before
  that, a weekly run (Wednesday and Saturday, the workflow is active) opens a PR with scripts that have neither specs nor
  shots, which cannot render. `depends_on` lacks it.

YAML 17 changes:
- `depends_on: [p3h-writer-slim-tests, p3h-workflow-a]` (or keep it and hold the merge).
- `paths_allowed`: add `pipeline/visuals/toon/preflight.py`. No open task has it (p3h-shots-polish has `sprites.py`).
- `context_files`: add `pipeline/visuals/toon/preflight.py`, `tests/script/test_generate_toon.py`.
- `notes`, replace "validate and batch stop requiring ... Old files with specs still parse." with:
  > When every scene's visual.data is empty, validate applies the cast rules only, batch writes no "Spec:" line and
  > preflight.dry_flags skips the script; one empty scene beside specs stays a problem. Split the cast rules from
  > _SPEC_RULES: the writer gets the cast rules, write_spec both. Add to the cast rules the two sentences in the handoff's
  > rulings 1 and 2. A cast the cleaning empties is a GenerateError. write_spec, its schema and its cleaning stay for
  > respec. Do not touch SPRITE_STYLE_PREFIX.

Add to `tests/script/test_writer_slim.py`. All of them belong there, also the preflight one: any other file would be red
on main until p3h-writer-slim is done. They pass on the scratch version with the preflight fix.
```python
from pathlib import Path

from pipeline.visuals import toon
from pipeline.visuals.toon import preflight
from tests.script.test_batch_toon import CAST, run_one, slug
from tests.script.test_batch_toon import toon as toon_script
from tests.script.test_generate_toon import rules, sentences, spec_rules, toon_answer, write
from tests.visuals.toon.toon_kit import blob
from tests.visuals.toon.toon_kit import script as fixture


def emptied(found: Script) -> Script:
    scenes = [s.model_copy(update={"visual": s.visual.model_copy(update={"data": {}})}) for s in found.scenes]
    return found.model_copy(update={"scenes": scenes})


def test_the_writer_keeps_the_whole_cast_and_leaves_visual_data_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    data = toon_answer()
    data["cast"][-1] = {"id": "lighthouse", "prompt": "a tall lighthouse, side view", "kind": "object"}
    script = write(monkeypatch, data)
    assert [m.model_dump() for m in script.cast] == data["cast"], "no scene names its cast any more"
    assert all(s.visual.data == {} for s in script.scenes)


def test_the_writer_prompt_has_no_spec_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    text = rules(monkeypatch).lower()
    assert not [w for w in ("pull_out", "counter", "particles", "locate", "accent", " cue") if w in text]


def test_both_prompts_ask_for_a_cast_the_image_model_can_draw(monkeypatch: pytest.MonkeyPatch) -> None:
    for text in (rules(monkeypatch), spec_rules(monkeypatch)):
        lines = sentences(text)
        assert any("outline" in s for s in lines) and any("light" in s and "pattern" in s for s in lines)
        assert any("whole" in s and "feet" in s for s in lines) and any("pose" in s for s in lines)


def test_a_slim_script_still_gets_the_cast_rules() -> None:
    found = emptied(fixture("sample-65s"))
    assert validate.problems(found) == []
    bad = found.cast[0].model_copy(update={"kind": None})
    assert any(p.startswith("cast 1") for p in validate.problems(found.model_copy(update={"cast": [bad]})))


def test_the_batch_writes_a_slim_script_and_its_body(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    dirs, _ = run_one(tmp_path, monkeypatch, emptied(toon_script({})))
    body = dirs.body()
    assert "Spec:" not in body and body.count("Text: ") == 7
    assert all(m["id"] in body and m["prompt"] in body for m in CAST)
    assert all(s.visual.data == {} for s in dirs.written()[slug(1)].scenes)


def test_the_dry_build_skips_a_cast_script_with_no_spec(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(toon, "load_sprites", lambda sc, images: {m.id: blob(m.id) for m in sc.cast})
    assert preflight.dry_flags([emptied(fixture("sample-65s"))], tmp_path) == []
```

Backlog rows to add:
- medium: three queue prompts need rewording in a scripts PR before the next repaint, which sends the same words
  again: clever-hans `audience-member` (refused), face-on-mars `pixel-grid` and `sun-beam` (undrawable). `teacher` (clever-hans) gets
  "whole figure, head to feet".
- medium: `shots` loads every cast sprite, and one that fails its key check drops the script even when no shot draws it.
  The slim writer keeps cast members nobody uses, so this gets likelier. Load only `schema.shot_cast_ids`.
- medium: p3h-retire's paths lack `generate.py`, `batch.py` and `respec.py` and the workflow's respec mode, so `write_spec`,
  `_check_spec`, `_spec_line` and `_keep_cues` would outlive ToonScene. Widen YAML 20 when p3h-retire-tests is planned.

## Tried and abandoned
- Deleting the spec cases: it would leave respec's cleaning with almost no test.
- Slim batch and prompt cases in the five files: they fail on main until p3h-writer-slim is done; only
  `test_writer_slim.py` waits for its task.

## Known risks
- `rewrite_line`'s cue rule is now only reached by old scripts, which nothing rewrites. Dead until p3h-retire.
- The prompt lines are untested on Gemini and Flux.

## Next step
Merge this, apply the YAML 17 and `test_writer_slim.py` changes above in one Architect PR, then launch p3h-writer-slim.

## Docs
- At p3h-writer-slim's close-out: PRD.md R23 (new scripts carry a cast and no spec; respec still writes one), spec.md
  Script row, architecture.md section on `weekly_scripts.yml`, workflow.md status row.
- `.harness/status.yaml`: add p3h-writer-slim-tests; `.harness/backlog.md`: the three rows above.
- lessons.md: when a producer stops filling a field, run every later job on its new output, not only the tests of the
  files that change (G1 sat two jobs downstream).

## Evidence
- Today's code, rebased on origin/main (PR #421 in): full suite 3306 passed, 433 skipped (heavy, Linux shell, tasks not
  done). `ruff check .`, `python tests/docs_check.py` and `.harness/tests` green.
- Scratch slim writer, `LOOM_TASK=p3h-writer-slim`: `test_writer_slim.py` and the five files together 233 passed; all of
  `tests/script` green; toon, shots, render_one and queue tests 407 passed, 62 skipped (before the preflight fix; after it
  `test_wire.py` and `test_preflight.py` pass). `mypy --strict pipeline/` and ruff clean. Patch, with the preflight fix, in
  `out/scratch/p3h-writer-slim.patch` of this worktree (uncommitted).
- The cases above, in a copy of `test_writer_slim.py`: 8 passed on the scratch version, 7 of the 8 fail on today's code.
- Six wrong variants. Caught by the edited files: an emptied cast accepted, an uncleaned cast, a per-scene skip, no cast
  rules. Caught only by the proposed cases: the "Spec:" line on empty data (G2), the spec rules left in the prompt (G3).
- No FFmpeg, torch, heavy test or model call.

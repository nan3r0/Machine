# p4f-loop-line plan (Architect, 2026-12-08)

## Goal

New scripts get a loop line that stops mid-sentence so the hook's first words finish it (owner, 2026-12-07, backlog), and a short, concrete hook with no hedge (owner, 2026-12-08). Scope A: writer prompt plus a validate check on the loop line ending. Scope B: hook prompt rules plus a hook word cap. Both apply to new scripts only; scripts already in `queue/approved/` are untouched. Out of scope: hook style rotation and `hook_stats.json` (Phase 5 analytics), and fixing the approved scripts (a separate scripts PR).

## Status

Planned. Contracts and locked tests are on `plan/p4f-loop-line`; one implementer task, `.harness/tasks/phase4f/00_loop_line.yaml`.

## What changed (and why)

- `pipeline/constants.py`: `HOOK_MAX_WORDS = 8`. The hook is heard in the first 2 to 3 s (PLAN.md section 4); 8 short spoken words are about 11 syllables, about 2.7 s at `SPEECH_SYLLABLES_PER_MIN`.
- `tests/script/test_loop_hook.py` (new, locked by `tests/**`): loop line ending cases, hook cap at and over the cap, numbers counted as spoken, the split from `validate.problems`, the prompt phrases, the writer rejection, the batch flag, the retry and left-out paths, a PR body size check with three script flags, and the acceptance test.
- Writer fakes in `tests/script/test_generate.py`, `test_batch.py`, `test_prompt_data.py` and `test_batch_hook.py` end their loop line with a comma instead of a full stop, so they pass before and after the change. `test_batch_hook.py::test_hook_flag_is_clipped_like_any_flag` (an 18-word hook) now picks its fact-check flag line by "cited facts", since the hook may also carry the cap flag.
- Docs: PLAN.md section 4 (two tone rules), PRD.md R10.6 and R10.7 plus a section 7 decision, workflow.md criterion map row, backlog row status.

## Decisions made

- New scripts only: the rules live in two new functions, `validate.loop_line_problem` and `validate.hook_problem`, not in `validate.problems`. `problems()` is what render_one, the YouTube upload and `tests/test_queue_scripts.py` (also the weekly workflow's validate job) run on approved scripts, five of six of which end their loop line with a full stop. A locked test pins this split. The writer and the batch only ever see new scripts, so calling the new functions there is the whole enforcement.
- Loop line ending is a drop (writer GenerateError, the batch asks once more, then leaves the script out, R10.4). It is binary, trivial for the model to meet, and a full stop puts a sentence pause right at the loop seam (`sentence_pauses`). Ellipsis ("..." and U+2026) counts as an ending too; it gets the same pause. Closing quotes and brackets are looked through. A comma, colon or bare word passes.
- Hook cap is a flag, not a drop. validate.py has no soft limits (every `problems()` entry is a hard reject), but the batch's precedent for a count-based quality limit is the "paintings: N image prompts, at least M needed" flag. A drop would spend writer calls against `WRITER_MAX_CALLS_PER_BATCH` under the free 20-a-day Gemini limit (M2 already lost 1 of 4 scripts) and lose a video over a judgement call the owner can fix by editing the hook in the approval PR. Flag text "hook: N spoken words, at most 8", scene None, next to the `_check_spoken_extras` flags.
- Words are spoken words: `len(spell_numbers(hook).split())`, so "1976" counts as "nineteen seventy-six" (2 words). The face-on-mars hook spells its year out; counting as written would let a digit hook through that the voice reads longer.
- Hook and loop rules agree as follows: the hook states the claim flatly with no hedge; the loop line ends on a connector and may carry the framing ("Yet it all began when people believed that"), so on first play the hook is a bold claim and on replay it reads as the belief. Clever-hans with "supposedly" removed meets both rules.
- Prompt rules taken from the orchestrator's Opus hook review (2026-12-08): at most 8 spoken words with the strange part in the first 4; never open on a date or a place; one concrete thing plus what is wrong about it; no mood adjective; one lever (contradiction, question, "you", or one number), with no schema field for it; every number and name in the facts (already enforced by `_check_spoken_extras`); no hedge; scene 1 does not repeat the hook's key noun and verb. Only the word cap and the loop ending are checked in code; the rest is prompt guidance (a hedge or adjective word list would be brittle).
- PR body size: one more short flag per script. `test_body_with_three_script_flags_still_fits` sizes it with three full-length script flags per script, a stricter case than the real cap flag.
- Locks: `tests/**` and `pipeline/constants.py` are already in `.harness/locks.yaml`; no change there.

## Tried and abandoned

- Putting both rules into `validate.problems`: breaks render and upload of five approved scripts (go-live).
- A hard drop for the hook cap: see the flag decision above.
- Applying the loop check in `generate._checked`: `rewrite_line` uses it too and its tests rewrite scripts whose loop line ends with a full stop; the rewrite never touches the loop line, so the check belongs in `write_script` only. Found with a throwaway draft implementation, reverted before commit.

## Known risks

- A flat, unhedged claim must still be one the sources report as believed at the time (PLAN.md section 4: no claim the sources do not support). The exact check only catches numbers and names, so the owner reads the hook in the PR.
- The writer may answer a cap request with a terse but vague hook; the prompt asks for a concrete picture, which only review catches.
- Approved scripts found by the hook review (no fix here, a separate scripts PR): clever-hans's hook fails `exact.unsupported` ("Berlin" is not backed by a cited fact); linear-b's hook says "stone" though the tablets are clay; several hooks run 9 to 18 words.
- A mid-sentence loop line ends the video without a final full stop. The voice adds no pause after the last sentence anyway; the visual QA of the first new render should still listen to the end.
- Local pytest needs the `tests` package shim (lessons.md 2026-11-27).

## Next step

Orchestrator: review and merge the plan branch, then launch p4f-loop-line (implementer, Sonnet). Security review alongside Gate 2 (batch.py trigger). After merge, the next Workflow A run is the real check: read the hooks and loop lines in its PR.

## Docs

- PLAN.md section 4: two tone rules (hook, loop line) added on the plan branch.
- PRD.md: R10.6, R10.7 and the 2026-12-08 decision added on the plan branch.
- workflow.md: criterion map row R10.6, R10.7 added; the task status row is added at close-out.
- spec.md: none (no schema change; the constant is described in PRD and PLAN).
- `.harness/backlog.md`: the loop line row names the planned task.
- CLAUDE.md Status: add p4f-loop-line at close-out.

## Evidence

- On main code with the task active (`LOOM_TASK=p4f-loop-line`, tests shim): `tests/script/test_loop_hook.py` 23 failed, 3 passed. Failures are `AttributeError: module 'pipeline.script.validate' has no attribute 'loop_line_problem'` / `hook_problem`, the missing prompt phrases, and the batch writing a closed loop line ("Still listening." == "Still listening,"). The 3 passes are the `problems()` split and the two tests that hold on main by design (long hook kept, body size).
- Throwaway draft implementation (reverted): `tests/script` plus `tests/test_queue_scripts.py` 1174 passed, 1 failed (the prompt phrase test, which the draft did not write); the tests are passable as written.
- Without `LOOM_TASK` on the plan branch: `tests/script` plus `tests/test_queue_scripts.py` 1149 passed, 26 skipped.
- `ruff check` clean; `.harness/tests` 90 passed; `python tests/docs_check.py` passed; full `tests/` on the plan branch 2380 passed, 171 skipped.

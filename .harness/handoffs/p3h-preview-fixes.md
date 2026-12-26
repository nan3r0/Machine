# Handoff: p3h-preview-fixes (Architect)

## Goal
Contracts, locked tests and two parallel tasks for the owner's findings on the antikythera preview (render
51983399240) and the first director run (51982977914).

## Status
Done. Nothing is implemented except the constants, the schema field and the year parser (Decisions 1, 4, 8, 9).

## What changed (and why)
- `.harness/tasks/phase3h/23_shots_fix.yaml` (p3h-shots-fix, renderer) and `24_director_fix.yaml`
  (p3h-director-fix, beats, validation, director, critic). No shared path, so they run in parallel.
- New locked tests: `tests/visuals/shots/test_preview_fixes.py`, `tests/script/test_director_fixes.py` (each
  owned by its task, skipped until then) and `tests/script/test_timeline_years.py` (always runs).
- `constants.py`: `SHOT_MANY_MAX` 40, `SHOT_XRAY_CLOSE_S` (0, 0.5), `SHOT_DETAIL_ZOOM` 1.6, new `SHOT_RULER_*`,
  `SHOT_YEAR_RANGE`, `DIRECTOR_PROBLEMS_MAX`.
- `schema.py`: `TimelineShot.subject`, optional. The cast and tint checks, the director's params and
  `shot_cast_ids` already go by field name, so they cover it.
- `validate.timeline_years`: the shared parser, implemented here.
- Existing tests that would contradict the finished code: the mouth test, the calendar page and flip tests and
  the 12-copy clamp are deleted; the heavy ink test reads light or dark ink on grey; the critic's test rows
  carry the new answer.
- `19_retire_tests.yaml`, `20_retire.yaml`: `SHOT_FLIP_S` and `Ctx.words` go there.

## Decisions made
1. **many.** The renderer already draws `count` copies up to the constant, so 35 gears show once this PR is
   in. Validation refuses a number that is not the count, part of a number ("thirty" for "thirty-five"), and
   an empty number when the beat states a figure up to 40 that is not the count. A figure over 40 with no
   number is left to the prompt and the critic, since 1901 or 1,500 may not count things. 40 copies in a 5 to 7 column grid pass every size and spacing test; a frame takes 0.07 s.
2. **Beats.** Every hook sentence is a beat. An ellipsis inside a hook does not end a sentence. One hook in
   the queue gives a very short beat: "Twice." (face-on-mars), 0.42 s dry, under a second with the voice's
   pause. The rule was "never join", so it stays a beat. If it looks like a flash, reword the hook.
3. **Short reveals** need no code. `look.shot_time` already speeds every reveal up to end at 0.7 of the beat.
   Locked at 1.26 s for xray, crack, many and the ruler.
4. **Dates.** `timeline_years` inverts `validate.spell_numbers` instead of using `factcheck.normalise.numbers`,
   which drops "five" and reads "nineteen-o-four" as 19 and "nineteen fifties" as 19. Both tasks need it,
   so neither could own it. A month is accepted and left out ("July 1976" shows 1976). Decades, centuries,
   durations and full dates are refused. A year under 1000 needs BC or AD ("two hundred five" alone would show
   205 for 205 BC; "eighty-four" is mostly a count).
5. **Ruler.** Two dates sit at a quarter and three quarters, one date in the middle, with the marker coming
   from the left end. The ticks are not to scale and carry no years.
6. **Director.** The prompt never listed the places; the schema let any string be a cast id and any integer a
   count. With DIRECTOR_ATTEMPTS at 2 the "first reason" bug had not bitten yet: the loss was that `parse`
   stops at the first problem, so one retry could fix only one beat. It now collects them. Attempts stay 2,
   so the Gemini budget is unchanged. The place list adds about 5,000 characters to a prompt.
7. **Critic.** A separate `contradicts` answer, so the check is explicit and testable. A small model cannot
   be trusted to count 35 things, so validation carries the exact count and the critic the clear mismatch.
   One request per script whatever its beats: CRITIC_MAX_CALLS_PER_BATCH still covers it.
8. **The lone gear at 40 s** is the opening of the xray shot (beat 7): the inner subject stood alone until the
   shell closed at 1.4 s. The shell now closes by 0.5 s.
9. **Jagged detail.** 2.4 drew a sprite of about 900 px at up to twice its size, and its ink mask has hard
   edges. 1.6 is still a crop. Judge it on a painted sprite.

## Beats of the queue
| Script | Before | After | First beats after |
|---|---|---|---|
| antikythera-mechanism | 14 | 15 | "Thirty-five bronze gears." 1.3 s, "Inside a lump of rock." 2.1 s |
| blood-falls | 12 | 12 | unchanged |
| clever-hans | 19 | 20 | "A horse solved sums." 1.7 s, "Experts found no tricks." 1.7 s |
| face-on-mars | 14 | 15 | "NASA photographed a face on Mars." 2.5 s, "Twice." 0.4 s |
| linear-b | 13 | 14 | "Nobody could read these tablets." 2.1 s, "Who wrote them?" 1.3 s |
| mechanical-turk | 8 | 8 | unchanged |
| perytons | 16 | 16 | unchanged |
| sample-65s | 19 | 19 | unchanged |
Seconds are dry (0.42 s a word). In the queue only the hooks change.

## Checking each beat's frame
`python -m pipeline.visuals.shots SCRIPTS_DIR IMAGES_DIR OUT_DIR` writes one frame a beat, at 0.7 of it, with
dry timings. It has no option for other times. For mid and end frames use the rendered mp4: its beat starts are
`shots.windows(script, timings, voice_s)`, so take start + 0.5 and start + 0.95 of each length with
`ffmpeg -ss <t> -i final.mp4 -frames:v 1`. That also shows the captions and the real voice timing. Look at the
start of a beat too: the lone gear was only there.

## Tried and abandoned
- Lowering BEAT_MIN_S: it would split scene beats as well.
- A floor for one-word hook sentences: it contradicts the rule (Decision 2).
- Storing digits in the plan: the plan stays checkable word by word against the beat.
- An enum of 491 places in the response schema.

## Known risks
- The shot plan on `origin/scripts/shots-2026-12-26-51982977914` has 14 beats; the script has 15 once
  p3h-director-fix is in. Do not merge it: direct the script again.
- Until both tasks merge, the timeline is still the calendar and ignores `subject`.
- The Interactions API is assumed to honour `minimum` and `maximum`; if it ignores them, `parse` still refuses.
- The ruler was looked at with blobs only, its labels as boxes.
- FFmpeg did not run here; the changed heavy test waits for CI.

## Next step
Gate 2 of this PR (it holds real code: `timeline_years`), merge, then both tasks. After both: a new `shots`
dispatch for the four cast scripts, render antikythera, visual QA of every beat, then the owner.

## Docs
- Done here: spec.md section 3 (ShotPlan) and the numbers table, PRD.md R24.2, lessons.md.
- At close-out: rows for both tasks in workflow.md, status.yaml ids, CLAUDE.md Status.

## Evidence
- Full suite without `LOOM_TASK`: 3419 passed, 473 skipped (heavy, Linux only, unbuilt tasks). `.harness/tests`:
  90 passed. ruff, `mypy --strict pipeline/` and `tests/docs_check.py` clean.
- On today's code, with these constants: `test_preview_fixes.py` 26 of 43 fail; the rest are guards.
- With an uncommitted scratch version of both tasks: both new files pass and so does the full suite (3479 passed, 430
  skipped with `LOOM_TASK=p3h-director-fix`). The scratch code was thrown away. Stills of the four ruler cases and 35 copies looked at.

# Handoff: p3g-writer-retry-plan (Architect)

## Goal
Plan the fix for the weekly writer length bug (weekly-scripts run 48794407872, 2026-12-11: 0 of 4 written, 80 to 129 words against a 137 floor), the respec quota-day guard, and the T8 go folded in by the coordinator on 2026-12-12 (writer and validate rules, key check in the scripts PR, wave 6 renderer tasks, owner gate M3). This handoff is only a plan. Nothing is built until the owner approves it.

## Status
done (plan). Waiting for owner approval. No code, no contracts and no locked tests yet.

## Root cause of the length bug
The per-scene budget adds up to less than the floor even when the writer follows it exactly.
- The prompt asks for 7 scenes of 16 words, which is 112. `(143 - 8 - 20) // 7` drops 3 words to floor division.
- The budget assumes a 20-word loop line (`LOOP_LINE_WORDS = 20`). Since p4f-loop-line (2026-12-08) a loop line stops mid-sentence. The prompt's own example is 8 words, and the approved scripts run 2 to 11 (sample-65s is 20, but it is a locked fixture that predates the rule).
- An answer that follows the prompt exactly comes to about 112 + a 7-word hook + an 8-word loop line = 127, under 137. perytons (129) and mechanical-turk (123) are compliant answers. blc1 (80) and hubble-mirror (96) fall short on top of that.
- The timeline agrees. Run 47451416305 (2026-12-05, before the hook cap and loop rule, aim 160 against floor 153) wrote 3 of 4. Runs 48398431452 (2026-12-09: 87 to 126) and 48794407872 (2026-12-11, with the per-scene budget) wrote none. The run at 13:40 UTC started 37 s after PR #340 merged, and its requests were 6,417 bytes against 4,901 on 2026-12-05. So it ran the p3g-writer prompt (the run's SHA is no longer on GitHub).
- The locked test `test_prompt_gives_a_word_budget_per_scene` locks in this sum (TARGET_WORDS - HOOK_MAX_WORDS - LOOP_LINE_WORDS). It is wrong against PLAN.md section 4, whose 137-word floor a compliant answer must clear. Changing it is a contract fix, not a test that is hard to pass.
- The retry cannot fix any of this. `batch._write` sends the identical prompt a second time and logs no reason ("writer answer rejected for blc1, asking again"), so the first rejection is not even visible.

The 503s and the one 120 s timeout are a separate matter. Each cost one extra request (12 requests, against 8 calls), and the client retry recovered every one. Successful writer calls took up to 114 s for 2,200 to 2,700 output tokens, close to `GEMINI_TIMEOUT_S` (120 s). See risks.

## Options considered (requests per 4-script batch, writer model, limit 20 a day)
| Option | Requests | Verdict |
|---|---|---|
| A. Keep the blind retry | 8 calls, up to 16 | Proven useless: same prompt, same result |
| B. Fix the budget arithmetic: scenes alone carry the floor (about 20 words a scene, LOOP_LINE_WORDS 8, ceiling division) | +0 | Fixes the root cause. On its own it does not help a writer that undershoots anyway (blc1) |
| C. Retry with feedback: the second `write_script` gets the first rejection reason ("narration: 96 words, must be 137 to 198") and is told to add the shortfall across the scenes | +0 (still SCRIPT_ATTEMPTS = 2) | Fixes the second half of lessons 2026-12-10. Generic, so it also helps a loop-line or fact-id rejection |
| D. Expand call: on a length-only failure, send the draft's narrations back and ask for longer lines with the same cue words (small schema) | +0 | Faster second call (small output, fewer timeouts), but a new prompt, schema and cue-keeping path. Upgrade if C still falls short |
| E. Two calls per script: narration first, then `write_spec` | 8 base + 8 retries, up to 32 | Over the limit. Rejected |
| F. Lower the floor or pad in code | 0 | The floor is PLAN's over-a-minute rule. Rejected |

## Recommendation: B + C, plus the reason in the log
1. **Budget (B).** The prompt asks for `TARGET_SCENES` scenes of `SCENE_WORDS = 20` words each. `LOOP_LINE_WORDS` becomes 8, the prompt's own example. The total sentence says "about 155 words" (7 x 20 + hook cap 8 + loop 8 = 156, derived in code), with the accepted range kept. A compliant answer then lands near 155 words, about 70 s.
   - Owner decision O1: this aims above PLAN's "about 65 s, about 143 words". It stays inside the accepted 62 to 90 s, and it matches the approved queue (about 20 words a scene, 150 to 165 words). Aiming at 143 leaves a 4% margin, which no writer run has hit since 2026-12-08. If O1 is no, the fallback is 19 a scene (133 + 16 = 149), which keeps a smaller margin.
2. **Feedback retry (C).** `write_script(source, script_id, publish_after, problem: str | None = None)`. When `problem` is given, the prompt adds a line: "Your previous draft was rejected: <problem>. Write a new script that fixes it; if it was too short, make every scene longer." The problem text is `clean()`ed and clipped to `REASON_MAX_CHARS`, because it can quote model text. `batch._write` passes the first GenerateError's text. There are still 2 calls a script, a cap of 8 calls and at most 16 requests.
3. **Log.** "writer answer rejected for <id>: <reason>, asking again". The rejection reason then shows the word count and scene count of attempt 1.

**Respec quota guard.** Gemini's daily quota resets at midnight Pacific (08:00 UTC in winter, 07:00 in summer). The crons at 06:00 UTC on Wednesday and Saturday therefore land on Pacific Tuesday and Friday. Late starts happen too: the 2026-12-09 schedule began at 20:30 UTC, which is Pacific Wednesday. So:
- Respec blocks Pacific Tuesday, Wednesday, Friday and Saturday, and runs on Pacific Sunday, Monday and Thursday.
- The Pacific date is read at both fixed offsets, `now_utc - 7 h` and `now_utc - 8 h`, and respec refuses if either lands on a blocked day. There is no `zoneinfo`: tzdata is only in the render requirements, so this adds no dependency. Checking both offsets makes the guard cautious by one hour in both winter and summer (one offset alone would allow the hour after a summer midnight).
- `respec.run` takes the UTC datetime in place of a date, and `RESPEC_BLOCKED_WEEKDAYS` becomes `(1, 2, 4, 5)` on those Pacific dates. Both are contract changes.
- Why it matters: a full batch (16 requests) plus a respec of 4 (8) is 24, over 20. That already happened on Friday 2026-12-11: the 13:40 UTC dispatch (12 requests) and the 19:48 UTC respec (run 48862082701) shared one Pacific day. It only passed because both were small.

**Optional rider, owner decision O2.** `GEMINI_TIMEOUT_S` goes from 120 to 180 s. A timeout costs a request and the whole call, and the toon spec doubled the output. The worst case of 8 calls x 2 x 190 s is about 50 minutes, so the generate job's `timeout-minutes` (30) would rise to 60 too. Public-repo minutes are not metered. Recommended: yes.

## T8 decision folded in (owner, 2026-12-12)
The owner decided: go. Match the Bloop video's theme, not its structure. Every story differs, so animations are picked per story and not copied. There is no more back and forth before M3. The rules come from `.harness/handoffs/p3g-gen-check.md`, "What T8 needs". The art style stays the same and there is no Blender. The motions are the Architect's call. The decision is recorded in `p3g-toon-port-plan.md`.

**Writer and validate rules (task p3g-spec-rules).** The writer cleans in code wherever it can, so no extra calls. Validate rejects the rest:
- Beats in spoken order. The writer keeps the beats in order and drops any out of order.
- `pull_out` and `follow` only when the subject moves in that scene. The writer drops the beat otherwise.
- No year counters: a year goes to the calendar element, and the writer drops a year counter. Counter labels use narrated words only. A counter never repeats the headline.
- Accent only on objects, never on people or animals. This needs `CastMember.kind` (`object` or `character`), a schema contract change. The writer forces `accent` false on a character.
- A cast prompt is one isolated object on a plain ground: never a landscape, stream or rays, never a green subject. It names the visible feature the line needs (a face, writing, an X-ray). These rules sit in the prompt, and a failed key check catches what the prompt misses.
- THEORY only for a theory the narration names (already in the prompt). Validate checks the word "theory" or a hedge in the scene.
- Respec candidates widen to approved scripts whose spec fails current validate, so the 4 respecced scripts get a new spec. That costs 5 calls (up to 10 requests) on a Pacific Sunday, Monday or Thursday, plus about 40 Flux sprite calls.

**Key check in the scripts PR (task p3g-key-check).** This moves the `key-check` job out of p3g-wire. It runs after paint in `weekly_scripts.yml`, with no secrets, and uses `toon/sprites.py` (p3g-sprites). A script with a failed sprite is flagged in the PR body (T2 option a). `weekly_scripts.yml` leaves p3g-wire's `paths_allowed`.

**Wave 6 renderer additions.** These go into p3g-contracts-render, and their implementations go into the listed port tasks:
- Subject in every frame: a check that every detail and pull-out shot holds its subject, and a minimum fill for the subject region under the headline (p3g-checks, p3g-layout).
- No slide wedge: the slide trail is deleted, with no flag to keep it (p3g-layout).
- Tap motion and knock sound: `tap` in the motion enum, and one knock per count at the cue time. The knock is synthesised with FFmpeg `aevalsrc` (a short decaying thud), so there is no licence and no asset. It is mixed under the voice, and the final mix stays at LOUDNESS_LUFS (p3g-effects for the motion, p3g-compose-toon for the mix).
- An edge-strip check on a real mp4 (p3g-compose-toon).
- Extra motions, ranked by need in the queued scripts: `spin` (antikythera gears, rear dial) and `colour` (blood-falls clear to red) first, beside `tap` (clever-hans). Blur to sharp (face-on-mars) and text on props (clever-hans sums) come after M3. Each new motion is one enum value plus one layout state, to keep the port small.

**Owner gate M3, pass bar (written).** One real render.yml mp4 of a writer-filled script, plus the sample-65s parity mp4. It passes when:
1. every shot shows what its narration line says;
2. no frame is empty, meaning every detail and pull-out shot shows its subject;
3. no orange on a person or an animal;
4. the mp4 plays end to end with the tap knock where a line counts.

One fail sends the named shot back to its task. M3 is not reopened for taste.

## Tasks (order; no two in one wave share a path)
| # | Task | Role | paths_allowed | Depends on |
|---|---|---|---|---|
| 1 | p3g-writer-retry-contracts: SCENE_WORDS, LOOP_LINE_WORDS 8, RESPEC_BLOCKED_WEEKDAYS on the Pacific date (and O2 numbers); rewrite the budget test; new tests below; `write_script` and `respec.run` docstrings | test_author | n/a | owner approval |
| 2 | p3g-writer-retry: prompt budget and feedback line in generate.py, `_write` passes the reason and logs it | implementer | `pipeline/script/generate.py`, `pipeline/script/batch.py` | 1 |
| 2 | p3g-respec-guard: Pacific-date guard, datetime in `main` | implementer | `pipeline/script/respec.py` | 1 |
| 3 | Real run (owner dispatch, below) | owner | n/a | 2 |
| 4 | p3g-spec-rules-contracts: `CastMember.kind`, validate and writer rule tests, respec candidate test | test_author | n/a | 3 green |
| 5 | p3g-spec-rules: validate checks | implementer | `pipeline/script/validate.py` | 4 |
| 6 | p3g-spec-writer: prompt rules and cleaning, respec candidates | implementer | `pipeline/script/generate.py`, `pipeline/script/respec.py` | 5 |
| 7 | p3g-contracts-render (wave 6, with the additions above) | architect | n/a | 4 |
| 8 | p3g-sprites, then p3g-key-check (`weekly_scripts.yml` job) | implementer | `pipeline/visuals/toon/sprites.py`; `.github/workflows/weekly_scripts.yml` | 7 |
| 9 | Waves 8 to 11 as in the port plan, then the re-respec, then **M3** | | | 8, 6 |

The length fix ships alone, before the T8 rules, so a failed real run points at one change. The T8 rules grow the prompt again, and the feedback retry is what covers that.

## Tests that fail today (all locked, written by the test author)
- `test_generate_toon.py::test_scene_budget_carries_the_floor`: the per-scene number in the prompt x TARGET_SCENES must be at least `TIKTOK_WORDS[0] - HOOK_MAX_WORDS`. Today it is 112 against 129. The current `test_prompt_gives_a_word_budget_per_scene` is replaced: its sum is the bug.
- `test_batch*.py::test_retry_prompt_carries_the_first_reason`: a fake writer answers with a 100-word script first. The second prompt differs from the first and contains "100 words". Today the prompts are identical.
- `test_batch*.py::test_rejection_reason_is_logged`: caplog holds the reason on "asking again". Today it holds no reason.
- `test_generate*.py::test_problem_text_is_cleaned`: a problem holding the data-block end marker and 500 characters reaches the prompt cleaned and clipped. Today there is no parameter.
- `test_respec.py::test_pacific_quota_days_make_no_call`, with a fake Gemini that counts calls:
  - Tuesday 10:00 UTC, Wednesday 10:00 UTC and Saturday 07:30 UTC (Pacific Friday) are refused with no call. Today Tuesday is allowed.
  - Thursday 12:00 UTC and Monday 12:00 UTC are allowed. Tuesday 07:30 UTC is refused (Pacific Tuesday in summer).

## How to verify with a real run
1. The owner enables weekly-scripts by hand (a disabled workflow cannot be dispatched) and dispatches it once, without respec. The day must be a Pacific Sunday, Monday or Thursday (safe UTC windows: Sunday 08:00 to Tuesday 07:00, and Thursday 08:00 to Friday 07:00) with no respec that day.
2. Read the log with grep only: the "asking again" reasons, the "left out" lines, and the final "N of 4 scripts written, M Gemini requests".
3. The run passes when at least 3 of 4 scripts are written, every written script is 137 words or more with predicted seconds at 62 or more, and the run sent 16 Gemini requests or fewer.
4. The owner reviews the scripts PR as usual. A pass closes the backlog row "Weekly length bug not fixed". A fail, with reasons in the log, decides between option D and the O1 fallback.

## Known risks
- Gemini may still undershoot a 20-word budget by more than 15%. The feedback retry is the backstop, and option D is next.
- The writer prompt grows again with the T8 rules. The run in step 3 measures the length fix before that.
- The output size of about 2,500 tokens keeps calls near the 120 s timeout until O2 is decided.
- The two-offset guard also refuses one harmless hour on each side of a blocked day. That is accepted.

## Decisions made
- The root cause is the budget arithmetic plus a blind retry, not Gemini capacity. The 503s were recovered by the client retry.
- B + C over D: the smallest change, at no extra request.
- The knock sound is synthesised in FFmpeg, not a CC0 file. If it sounds wrong at M3, a CC0 file with a licence row replaces it.
- `CastMember.kind` is added, because "no orange on people or animals" cannot be checked without it.

## Tried and abandoned
- Reading attempt 1's rejection reasons from the run: the batch never logged them. Only the final reasons are known.
- Confirming the run's commit by SHA: GitHub no longer has b8a594e. Confirmed by timing and request size instead.

## Next step
The owner approves or changes O1 and O2 and the task order. A fresh Architect session then writes task 1's contracts and tests and the task YAMLs in `.harness/tasks/phase3g/`.

## Docs
- Applied here: this handoff; the T8 decision in `.harness/handoffs/p3g-toon-port-plan.md`.
- Owed after approval:
  - `.harness/backlog.md`: rows 101 and 103 point at this plan; the respec weekday row.
  - lessons.md (orchestrator applies): "2026-12-12: the per-scene budget summed below the floor. Cause: it was derived from TARGET_WORDS minus maximums (hook cap, a 20-word loop line), not from the floor and real line lengths. Rule: a length budget is checked against the floor for an answer that follows it exactly, using real queue lengths."
  - spec.md: numbers (SCENE_WORDS, LOOP_LINE_WORDS, the Pacific quota day).
  - PRD.md: writer row; respec row.
  - docs/runbook.md: respec days in Pacific time.
  - PLAN.md section 4: the aim of about 155 words, if O1 is yes.
  - CLAUDE.md: Status.

## Evidence
- `gh run view 48794407872 --log`, grepped: 12 Gemini requests; 503 on 3 first attempts; 1 timeout at 120.1 s; successful calls 58 to 114 s with 2,119 to 2,692 output tokens; left out at 80, 96, 123 and 129 words.
- Runs 47451416305 (3 of 4, floor 153), 48398431452 (0 of 4, 87 to 126) and respec 48862082701 (Friday 19:48 UTC, 4 respecced), grepped.
- `git show` of the prompt and constants before 2d9ecae and 44b30b8: aim 160 and floor 153 on 2026-12-05; aim 143 and floor 137 since 2026-12-07.
- Word shapes of `queue/approved/*.json`: hook 6 to 8, loop line 2 to 20 (median 8), scenes 15 to 25 words.
- No tests run (no code changed).

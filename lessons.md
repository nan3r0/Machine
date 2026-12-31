# Lessons

A log of mistakes made on this project and what changed because of them. Read before any non-trivial change. Add an entry the same session a mistake is found. Never edit old entries; add a new one if a lesson is revised.

## Entry format

### YYYY-MM-DD: short title
What happened:
Why it happened (root cause, not symptom):
How it was caught:
Fix:
Rule going forward:
Test added: (file and name, or "none, and why")

## Traps to avoid from the start

- A hook that crashes exits 1, which Claude Code treats as "allow". Hooks must catch everything and exit 2.
- FFmpeg filter paths (`subtitles=`) need different escaping on Windows and Linux. Test both, or build the path in one helper.
- Passing titles or file names into a shell string invites injection. Always pass FFmpeg an argument list.
- Caption text is user-controlled. Escape `{`, `}` and `\` before writing `.ass`.
- Never trust a "success" from a TTS call without checking the wav has real length and is not silent.
- Model downloads (Kokoro, Whisper for stable-ts) on every Actions run waste minutes. Cache them.
- A Google OAuth consent screen left in "testing" mode issues refresh tokens that expire after 7 days (PLAN.md section 10).
- Dummy-commit keepalive actions break GitHub's terms (PLAN.md section 3). Never add one.

## Entries

### 2026-11-15: Lock hook failed open when PyYAML was missing
What happened: `enforce_locks.py` imported PyYAML at module level, outside its fail-closed handler.
Why it happened (root cause, not symptom): the try/except only wrapped `main()`, so an import error exited 1, which Claude Code treats as "allow".
How it was caught: advisor review of the hook before handover.
Fix: the import moved inside `load_yaml`, under the handler. While making that edit in two steps, the half-edited live hook blocked the second edit; it was repaired through Bash.
Rule going forward: everything a hook does, imports included, runs inside its fail-closed handler. Change a live hook in one edit, or repair it outside the edit tools.
Test added: `.harness/tests/test_enforce_locks.py::test_missing_pyyaml_fails_closed`

### 2026-11-15: Two hook tests passed for the wrong reason
What happened: two tests that widen `paths_allowed` appended a list item after the `tests:` flow list, which made the task YAML invalid. The hook then blocked everything because the YAML was broken, so the tests passed without checking the rule they named.
Why it happened (root cause, not symptom): a fail-closed system makes any broken fixture look like a passing "blocked" test, and the fixture was never checked on its own.
How it was caught: a new test for `.harness/status.yaml` passed before the hook was changed.
Fix: a `with_extra_allowed` helper inserts the pattern inside `paths_allowed`, with its own test that the result is valid YAML.
Rule going forward: for fail-closed code, see each "blocked" test fail before the change it covers, and check its fixtures are valid separately.
Test added: `.harness/tests/test_enforce_locks.py::test_extra_allowed_yaml_is_valid`

### 2026-11-15: Lock hook could be bypassed by path aliases and by sessions without a task
What happened: an automated security review found that Windows path aliases (`TESTS~1`, `tests.`, `x.py:stream`, junctions) slipped past the lock patterns, and that any session started without `LOOM_TASK` could edit the hook and settings that enforce the rules.
Why it happened (root cause, not symptom): the hook compared the literal path string instead of the file it resolves to, and treated "no task" as trusted.
How it was caught: background security review of the pushed commit.
Fix: aliasing path forms are blocked, symlinks and junctions are resolved, and hooks, settings and agents need `LOOM_ADMIN=1` at launch. p1-contracts adds a CI scope check, since the hook can never see Bash writes.
Rule going forward: match protected paths on the resolved file, never the raw string. Enforcement files are protected by default, not only inside tasks. Every local guard gets a server-side check.
Test added: `test_admin_files_blocked_without_task`, `test_admin_files_blocked_even_for_contract_owner_task`, `test_windows_path_tricks_are_blocked`, `test_symlink_into_locked_dir_is_blocked` in `.harness/tests/test_enforce_locks.py`

### 2026-11-15: PR merged before its last commits were pushed
What happened: the orchestrating session kept pushing hook fixes and the niche to PR #1's branch after asking the owner to review it. The owner merged the earlier state, so four commits were missing from main and needed a follow-up PR (#2).
Why it happened (root cause, not symptom): a PR was treated as still open to new work after it had been handed to the owner for review.
How it was caught: comparing main with the branch after the owner said it was merged.
Fix: follow-up PR #2.
Rule going forward: once a PR is handed to the owner, never push to its branch. New work goes on a new branch and PR, or the owner is told "don't merge yet" before any push.
Test added: none, process rule.

### 2026-11-15: An owner message in a task window was read as a decision it was not
What happened: the owner typed "stick with kokoro for now" in the contracts window. The session read it as "use the PyTorch `kokoro` package", replaced its own `kokoro-onnx` choice, and dropped the pinned weight hashes, which two reviews then flagged.
Why it happened (root cause, not symptom): a short, ambiguous message changed a recorded decision without the orchestrating session or the owner confirming what it meant.
How it was caught: the orchestrating session compared the new handoff with the previous one.
Fix: the owner chose explicitly (PyTorch `kokoro`, no quality loss allowed) and the weights get pinned by revision and sha256.
Rule going forward: a task session that reads an owner message as changing a recorded decision states the change in its handoff under Decisions, and the orchestrating session confirms it with the owner before review.
Test added: none, process rule.

### 2026-11-15: Killing a task session left its window broken
What happened: stopping the `claude` process in a task window opened with PowerShell `-NoExit` left the terminal in mouse-tracking mode, printing escape codes at the prompt.
Why it happened (root cause, not symptom): the process was killed instead of exiting, so it never restored the terminal, and `-NoExit` kept the broken window open.
How it was caught: the owner asked what the junk was.
Fix: task windows are launched without `-NoExit`, so they close when Claude exits.
Rule going forward: end a task session with `/exit` or by closing its whole window, never by killing only the `claude` process.
Test added: none, launcher change.

### 2026-11-15: CI ran git network commands without credentials
What happened: the first CI run on the contracts PR failed in the scope check: `git fetch` could not authenticate because checkout uses `persist-credentials: false`.
Why it happened (root cause, not symptom): the step fetched a ref the checkout had already fetched (`fetch-depth: 0`), and network git commands were never tried on the private repo before pushing.
How it was caught: the first CI run.
Fix: the redundant fetch is removed (contracts review round 1).
Rule going forward: with `persist-credentials: false`, CI steps make no git network calls; fetch everything needed in the checkout step.
Test added: covered by the CI run on every push.

### 2026-11-15: Platform facts in the plan were out of date
What happened: research found five plan assumptions wrong, including the YouTube audit (no longer needed), upload quota cost, Gemini free limits, Instagram's upload method and a missing analytics metric.
Why it happened (root cause, not symptom): the plan was written from memory of how the platforms used to work, not checked against current official docs.
How it was caught: a research pass the owner asked for while the contracts task ran.
Fix: PLAN.md and PRD.md updated with sources (PR #5).
Rule going forward: before the Architect plans a phase that touches an external API, check that API's current official docs and record the source and date in PRD.md section 7.
Test added: none, process rule.

### 2026-11-15: Docs drifted behind the work
What happened: for several hours, mistakes and decisions (a merge-order slip, the voice package choice, the orchestration setup, five lessons) were not written into lessons.md, PRD.md, architecture.md or HARNESS.md until the owner noticed.
Why it happened (root cause, not symptom): updating docs depended on the orchestrating session remembering to do it. No step in the harness required it, and nothing failed when docs were stale.
How it was caught: the owner asked why lessons.md and other docs were not being updated.
Fix: doc sync built into the harness (owner decision 2026-11-15): a required Docs section in every handoff, a "Docs aligned" item in the Gate 2 checklist, a Haiku Scribe close-out session after every task merge, and the CI check `tests/docs_check.py` (task p1-docs-check).
Rule going forward: a mistake gets its lessons.md entry, and a decision gets its PRD.md entry, in the same turn it happens, on a docs branch. A task is not closed until its close-out doc sync has merged.
Test added: `tests/test_docs_check.py` (written by p1-docs-check).

### 2026-11-15: A task session wrote to the main checkout instead of its worktree
What happened: the contracts session used an absolute path under the main repo folder instead of its worktree, so the edit targeted the wrong copy of the repo.
Why it happened (root cause, not symptom): absolute paths were built from the repo name, not from the session's working directory.
How it was caught: the lock hook blocked the edit as out of scope.
Fix: the session redid the edit under the worktree root.
Rule going forward: in a worktree, build absolute paths only from the worktree root (the session's working directory), never the main checkout.
Test added: none; the hook already blocks it.

### 2026-11-15: git diff quoted unusual file names and could hide them from the scope check
What happened: without `-z`, `git diff --name-only` wraps non-ASCII and other unusual paths in quotes with escapes, so a pattern check sees a different string and an edit to a protected file can slip past.
Why it happened (root cause, not symptom): the checker parsed git's human-readable output instead of its machine format.
How it was caught: an automated security review of the contracts commits.
Fix: `tests/scope_check.py` reads `git diff --name-only -z` and splits on NUL.
Rule going forward: any code that reads file lists from git uses `-z`.
Test added: regression test for non-ASCII paths in `tests/test_scope_check.py`.

### 2026-11-15: Python written through a Bash heredoc lost its backslashes
What happened: code with escape sequences, written into test files through a Bash heredoc, came out with halved backslashes: a NUL byte and a broken `\n` landed in the tests.
Why it happened (root cause, not symptom): the shell and Python each interpreted the backslashes, so non-raw strings were unescaped twice.
How it was caught: the contracts session's own test run.
Fix: rewritten with the Edit tool.
Rule going forward: write or change code containing backslashes with the Edit or Write tool, never through a shell heredoc or `echo`.
Test added: none, tooling rule.

### 2026-11-15: A Windows-only hook test failed on the Linux CI runner
What happened: CI's Gate 1 failed on `test_windows_backslashes_and_case_are_normalised`. Linux treats a backslash as part of a file name, so the hook correctly saw no Windows path there. `make check` stopped at that failure, so the main suite and heavy tests never ran.
Why it happened (root cause, not symptom): harness tests were only ever run on the owner's Windows machine, and nothing marked which ones depend on Windows path rules.
How it was caught: the second CI run on the contracts PR.
Fix: the test is skipped off Windows.
Rule going forward: a test that depends on one operating system's behaviour carries a `skipif` for the others, and every test file is assumed to run on Linux in CI.
Test added: the test itself, now marked Windows-only.

### 2026-11-15: The rotation hook spec told the hook to give up on the one stop that mattered
What happened: the Architect's task YAML for h-rotation-hook said to exit early whenever `stop_hook_active` is true. Claude Code sets that flag on every stop that follows a hook block, which is exactly the stop where the replacement window should launch, so rotation could never fire. The implementer followed the spec, and its tests sent `stop_hook_active=false` on that stop, so they passed.
Why it happened (root cause, not symptom): the spec was written from an assumption about the hook protocol, and the tests mirrored the spec instead of the real event sequence.
How it was caught: Gate 2 review.
Fix: the launch path runs before the `stop_hook_active` check; tests now send `true` on the stop after a block.
Rule going forward: specs and tests for hooks follow the documented event sequence of the tool, including flags set by earlier blocks, not the author's mental model.
Test added: `test_fresh_handoff_launches_task_once` and `test_acceptance` in `.harness/tests/test_context_guard.py`, now sending `stop_hook_active=true`.

### 2026-11-15: An automatically run hook script was placed in an unprotected folder
What happened: `context_guard.py` was registered as a Stop hook from `.harness/scripts/`, which any session can edit, so a session could change code that then runs in every later session, admin ones included.
Why it happened (root cause, not symptom): the script was judged "not a security control" by what it does, not by when it runs; anything a hook runs automatically is privileged.
How it was caught: background security review of the registration commit.
Fix: the script moves to `.claude/hooks/`, which is owner-only.
Rule going forward: every file a hook or setting executes lives under `.claude/hooks/` (owner-only), whatever its purpose.
Test added: none; the lock hook already protects `.claude/hooks/`.

### 2026-11-15: pip-audit failed three times on environment details
What happened: CI's pip-audit first audited the whole runner (flagging CI tools' own dependencies), then could not resolve the `+cpu` torch builds from PyPI, and setuptools could not be upgraded past torch's cap. Each needed a separate fix round.
Why it happened (root cause, not symptom): the audit command was never run once on a Linux runner before being locked into CI, so each problem surfaced one CI run at a time.
How it was caught: three consecutive CI runs on PR #6.
Fix: audit only project requirement files, with `+cpu` stripped from a temporary copy; two setuptools advisories ignored until torch lifts its cap (documented in the Makefile).
Rule going forward: before locking a CI tool step, run it once on the target OS (a throwaway workflow run) and fix everything it reports in one round.
Test added: `tests/test_ci_workflow.py` checks the audit command.

### 2026-11-15: Orchestrator watchers missed or broke on small details
What happened: one review launched before its prompt file existed (the command that wrote it was rejected), one CI watcher ran a script missing from the task branch (exit 127), and one task watcher never fired although the task was done.
Why it happened (root cause, not symptom): watcher and launch commands were chained or path-dependent, so one failed step silently changed what ran next.
How it was caught: the orchestrator checking a task that had gone quiet, after the owner asked.
Fix: steps run separately; scripts are run from main's copy.
Rule going forward: launch commands never depend on a file written in the same chained command, and the orchestrator checks git state directly whenever a watcher has been silent longer than the task should take.
Test added: none, process rule.

### 2026-11-15: Finished task sessions never closed their windows
What happened: four task windows (two already merged) sat open at the prompt after the work was committed, because the session ended its turn without exiting.
Why it happened (root cause, not symptom): the launch brief said to finish the handoff but never said to run /exit, and the watcher only reports; it does not close the window.
How it was caught: the owner saw four idle windows in the taskbar.
Fix: the launch brief now ends with "run /exit"; the orchestrator also stops the window's parent powershell.exe after Gate 1.
Rule going forward: every task brief ends with an explicit /exit step, and the orchestrator confirms no `open_task_window` process is left before reporting a task closed.
Test added: none, process rule.

### 2026-11-15: Single-pass loudnorm missed the loudness target
What happened: p1-compose measured -15.6 LUFS against -14 in CI (tolerance 1 LU). The Gate 2 reviewer had named the risk but called it non-blocking because the heavy test could not run locally.
Why it happened (root cause, not symptom): single-pass loudnorm applies a true-peak limit that pulls integrated loudness below target on speech; the heavy test was the first real measurement.
How it was caught: CI, as the reviewer predicted.
Fix: two-pass loudnorm (measure, then apply with measured values and linear mode).
Rule going forward: a risk a reviewer flags on a heavy-test path is fixed before the first CI run when the fix is cheap; for loudness use two-pass loudnorm from the start.
Test added: `tests/render/test_compose.py::test_acceptance` (existing, locked) is the regression.

### 2026-11-15: Orchestrator window-close command killed its own shell
What happened: a pattern match on `p1-compose` in a PowerShell command line also matched the command running it, so the close step tried to terminate itself.
Why it happened (root cause, not symptom): the filter was on the task name, which appears in the orchestrator's own command text.
How it was caught: taskkill output "The process cannot terminate itself".
Fix: match on `open_task_window` only and exclude `$PID`.
Rule going forward: process filters exclude the current process and match a string that only the target carries.
Test added: none, process rule.

### 2026-11-15: A merged PR missed the review fix because the fix was never pushed
What happened: PR #31 (p1-render-cli) was merged with the blocking Gate 2 finding still in it, because the round-1 fix existed only as a local commit. A follow-up PR (#32) shipped it.
Why it happened (root cause, not symptom): the orchestrator told the owner a fix session was running while the PR was still open and green, so the owner merged.
How it was caught: the orchestrator checked git state after the merge.
Fix: follow-up PR with the fix; the Architect added the regression test.
Rule going forward: when a review requests changes, close the PR or mark it draft (`gh pr ready --undo`) before starting the fix round, and tell the owner not to merge until the fix is pushed and green.
Test added: `tests/test_render_one.py::test_non_utf8_script_exits_2`.

### 2026-11-15: A variable font silently fell back to DejaVu
What happened: the committed Montserrat was a variable font whose name table says family "Montserrat Thin", so libass could not match the style name and rendered every caption in DejaVu. Code reviews flagged the risk twice; only a real frame proved it.
Why it happened (root cause, not symptom): the compose test uses an empty fonts folder, and golden frames did not exist until render-cli, so nothing rendered the real font.
How it was caught: orchestrator reading a CI golden frame after render-cli.
Fix: static Montserrat-Bold.ttf (family "Montserrat", Bold), with a locked name-table test.
Rule going forward: a font file is checked by its name table (family, style, no fvar) in a test, and the first render that uses it is looked at, not assumed.
Test added: `tests/render/test_font.py`.

### 2026-11-15: A local `tests` package shadows the repo's tests
What happened: several task sessions needed a shim because an installed `tests` package in site-packages is imported instead of the repo's `tests/`.
Why it happened (root cause, not symptom): the project's `tests/` is imported by name and a stray distribution on the owner's Python install installs a top-level `tests` package.
How it was caught: implementers hit it in p1-captions-ass, p1-qa and p1-actions-workflow; the reviewer asked for it to be recorded.
Fix: none in the repo yet; task venvs are created with the repo requirements only, and sessions use a runner that puts the repo first on sys.path.
Rule going forward: if a task needs the shim, say so in the handoff Evidence; an owner decision on a permanent fix (for example a `pythonpath` entry in pytest config) is still open.
Test added: none.

### 2026-11-16: The mutation run tree lacked files the tests read
What happened: the first phase-end `reports` run (CI run 43877583446) failed in `mutmut run`: `tests/test_ci_workflow.py::test_ci_is_safe` raised FileNotFoundError for `mutants/.github/workflows/ci.yml`.
Why it happened (root cause, not symptom): mutmut runs the suite inside a copy of the repo (`mutants/`) holding only the mutated source, `tests/`, `pyproject.toml` and `[tool.mutmut] also_copy`. `also_copy` listed only `queue/`, `.harness/` and `assets/`, but the tests also read `.github/`, `.claude/hooks/`, the Makefile, the requirements files and the docs that `tests/docs_check.py` checks. The reports job runs only on manual dispatch, so nothing exercised the list before phase end.
How it was caught: the owner's manual dispatch of the reports job.
Fix: `also_copy` now lists every repo-root path the suite reads at test time, found by grepping `tests/` for `ROOT /` reads, `cwd=ROOT` and the files `tests/docs_check.py` opens.
Rule going forward: a test that reads a new repo-root file or folder adds it to `[tool.mutmut] also_copy` in the same change. A nested file goes in as its folder, since mutmut does not create parent folders for single files.
Test added: none. A test mirroring the list would be a second hand-kept copy of it and could not see reads inside subprocesses; the reports run is the real check.

### 2026-11-16: The mutation run reran heavy renders for every mutant
What happened: the second phase-end `reports` run (CI run 43881197536) was cancelled at the job's 90-minute limit inside `mutmut run`, after 487 of 997 mutants. The first 400 mutants took about 4 minutes; the rest, in render and voice alignment code, took up to 4.5 minutes each and many timed out. The runner also warned it was down to 10 MB of free disk.
Why it happened (root cause, not symptom): the reports job installs ffmpeg and torch and GitHub sets CI=true, so `tests/conftest.py` keeps the `heavy` tests (full renders, Kokoro, alignment). mutmut reran them for every mutant they touch, each with a CPU limit of about 30 times the test's clean runtime.
How it was caught: the owner's manual dispatch of the reports job.
Fix: `[tool.mutmut] pytest_add_cli_args = ["-m", "not heavy"]`. mutmut 3.8.1 appends this to every pytest call it makes, so heavy tests are deselected from the clean run, the stats run and each mutant run. The coverage line in the job runs outside mutmut and still includes heavy tests.
Rule going forward: mutation testing runs only the fast suite. Code reached only by heavy tests shows as "no tests" in `mutmut.txt`; the QA lead judges that code from `coverage.xml`, not as a gap mutmut found.
Test added: none. The reports run is the real check.

### 2026-11-16: A finding in the last report threw away all four reports
What happened: the third phase-end `reports` run (CI run 43898395038) finished coverage and mutmut (997 of 997 mutants), then `pip-audit` found 9 known vulnerabilities in 3 packages and exited 1. The step failed, so the `upload-artifact` step was skipped and the coverage, mutation, licence and audit reports were all lost.
Why it happened (root cause, not symptom): the job was written fail-fast, like a gate. Every report ran in one shell step and the upload ran only on success, but this job exists to collect findings, so a finding is an expected outcome, not a reason to drop the evidence.
How it was caught: the owner's manual dispatch of the reports job.
Fix: one step per report; every report after the first and the upload run on `${{ !cancelled() }}`. A failing report still turns the job red; nothing uses `|| true` or `continue-on-error`. pip-audit keeps auditing the whole installed env with no ignores, so the Auditor sees dev tool and accepted advisories too; Gate 1 stays the merge blocker with its narrower scope.
Rule going forward: a job that collects findings uploads them whatever the findings are. Give each report its own step, run later steps and the upload unless cancelled, and let the failure show in the job status rather than hiding it.
Test added: `tests/test_ci_workflow.py::test_report_findings_fail_the_job_without_losing_the_reports`.

### 2026-11-16: A test built its expected value with the code under test
What happened: the QA lead's mutation review found that the caption escaping test at `tests/render/test_captions_ass.py:81` computed its expected text with the same function it was testing, so a bug in that function could not fail it.
Why it happened (root cause, not symptom): the test was written from the code's output shape instead of from the spec, so it could only agree with the code.
How it was caught: the phase-end QA lead review (p1-qa-lead).
Fix: the oracle is now a hand-written unescape of the ASS escapes, and exact expected strings live in `tests/render/test_captions_exact.py`.
Rule going forward: a test's expected value comes from the spec, a literal or an independent oracle, never from the code under test. Fake tool output (ffprobe, silencedetect, loudnorm) comes from a real capture, never hand-written.
Test added: `tests/render/test_captions_exact.py::test_escape_gives_exact_text`.

### 2026-11-16: Word bounds came from a speech rate that was never measured at the live voice speed
What happened: `SPEECH_WPM` 150 was scaled from a speed 1.0 sample (167 wpm x 0.9) when `VOICE_SPEED` dropped to 0.9. The real rate was about 144 wpm, so the 65 s format's 225-word maximum would have run about 94 s and failed the 62 to 90 s QA range. The derivation comment in constants.py also disagreed with the code (155 vs 156).
Why it happened (root cause, not symptom): the word bounds were derived by arithmetic from an assumed rate instead of from a render at the new speed, and nothing checks the comment against the values.
How it was caught: the owner's 65 s acceptance render (167 words in 69.5 s, run 43873059742).
Fix: `SPEECH_WPM` 144 and `TIKTOK_WORDS` (149, 216), with the arithmetic in the comment (branch docs/p1-constants-timeout-contracts). The Retention format, whose word bounds had the same flaw, was removed (owner rule: every video over a minute).
Rule going forward: after any change to the voice or its speed, re-measure the speech rate from a real render and re-derive every word bound from it in the same change.
Test added: none; these are constants, and the 65 s sample's fit is already checked by `tests/test_schema.py::test_acceptance`.

### 2026-11-16: A shell and Python rewrite mangled regex backslashes
What happened: in p2-entry-ci a Bash heredoc feeding a Python rewrite of `tests/workflow_rules.py` turned `\b` into a backspace and `\n` into a real newline; a sed repair then dropped the backslash again.
Why it happened (root cause, not symptom): two layers of escaping (the shell, then the Python string) sat between the intended text and the file.
How it was caught: ruff and pytest failed at once.
Fix: repaired with the Edit tool.
Rule going forward: edit source files with the Edit or Write tools only, never through a shell heredoc, sed or a Python rewrite script.
Test added: none, a process rule.

### 2026-11-16: The orchestrator passed 50% context without rotating
What happened: the fifth orchestrator session ran to 62% context before the owner noticed and asked why it had not rotated. The handoff says to rotate at about 50% or after every task close-out.
Why it happened (root cause, not symptom): rotation depended on the Stop hook `context_guard.py`, which only guards an orchestrator started with `open_task_window.ps1 -Task orchestrator` (it sets `LOOM_ROLE`). This session was started another way, so the hook never fired, and nothing else checked the context size. Close-outs were also batched into later PRs, so the "rotate after every close-out" trigger never came up.
How it was caught: the owner read `/context` and asked.
Fix: orchestrator.md now has a numbered step in the Token rules that applies when the hook is absent: check `/context` at every task close-out and before launching each task, and rotate at 50% by writing the State block, opening the docs PR and telling the owner to start a fresh session.
Rule going forward: a control that exists only in one launch path is not a control for every session. The orchestrator checks its own context size at each close-out and launch, hook or no hook, and rotates at 50%, not when asked.
Test added: none. This is a process rule; the Token rules step in `.harness/handoffs/orchestrator.md` is the check.

### 2026-11-17: Single-pass delimiter stripping let a nested delimiter rebuild itself
What happened: p2-generate removed the data-block delimiters from fact text with one `str.replace` pass. A fact holding `</source_fa</source_facts>cts>` came out as `</source_facts>`, so the prompt held two end markers and the text after the first sat outside the data block.
Why it happened (root cause, not symptom): removing a substring can join its neighbours into a new copy of the same substring. One pass only removes the copies present before it starts. The locked test only tried a plain, non-nested delimiter.
How it was caught: Gate 2 review, round 1.
Fix: `_clean` in `pipeline/script/generate.py` repeats the replace until the text stops changing, and every untrusted string that goes into a prompt (fact text, topic, rewrite reason, old narration) goes through it. The shared helper now lives in `pipeline/script/prompt_data.py`, imported by both generate.py and semantic.py.
Rule going forward: any filter that deletes a token from untrusted text runs until stable, or escapes the characters the token is made of. Test the nested case, not just the plain one.
Test added: none yet; tests are locked. The Architect owes a regression test for the nested case.

### 2026-11-17: A task venv was launched without its requirements installed
What happened: the p2-generate worktree had a `.venv` holding only base packages (no pydantic). The orchestrator's Gate 1 run of mypy and pytest failed on imports, and was rerun with another worktree's venv.
Why it happened (root cause, not symptom): the worktree and venv were created in an earlier session that stopped before `pip install`, and the next session checked only that `.venv/Scripts/python.exe` existed.
How it was caught: Gate 1 in the orchestrator, after the task finished.
Fix: none in code. The orchestrator checks `python -c "import pydantic"` in the task venv before launching, and installs `requirements.txt` and `requirements-dev.txt` if it fails.
Rule going forward: check that a venv imports the project's dependencies, not that its interpreter exists.
Test added: none. Process rule in `.harness/handoffs/orchestrator.md`, How to run a task, step 1.

### 2026-11-18: A task window launched from Git Bash closed at once with no work done
What happened: the p2-semantic window was started with `Start-Process` and an argument list. It vanished within seconds; the worktree had no commit and no handoff, and the owner saw no window.
Why it happened (root cause, not symptom): `Start-Process -ArgumentList` joins the array with spaces and does not quote items, so the repo path "Claude Projects" and the multi-word brief were split into separate arguments, and `open_task_window.ps1` failed on its parameters.
How it was caught: the owner reported no window; the worktree was unchanged.
Fix: wrap the script path, `-WorkDir` and `-Message` values in literal double quotes inside the argument list.
Rule going forward: pass every path or sentence to `Start-Process -ArgumentList` with its own embedded quotes, and confirm the window exists before waiting on it.
Test added: none. Process rule in `.harness/handoffs/orchestrator.md`, How to run a task, step 2.

### 2026-11-18: The weekly workflow extracted a job artifact over a live checkout
What happened: p2-weekly-hardening first downloaded the `generate` artifact into the workspace of `open-pr` and `validate`, which hold credentials or run tests. The security review blocked it.
Why it happened (root cause, not symptom): `download-artifact` with `path: .` writes whatever the earlier job uploaded. A compromised `generate` job could plant `.git/hooks`, `.git/config`, `conftest.py` or `pytest.py`, which then run with the write token or make `validate` pass without checking anything. The filters only looked inside `queue/approved`.
How it was caught: security review, round 1.
Fix: both jobs download to `runner.temp` and copy only regular files named `queue/approved/<id>.json` into the checkout; git runs with hooks disabled after that.
Rule going forward: never extract an artifact over a checkout in a job that holds credentials or runs tests. Extract to a temp folder, filter, copy.
Test added: `tests/test_weekly_hardening.py`, including the shell tests that run in CI.

### 2026-11-18: A Unicode URL check fixed one invisible character at a time, three rounds running
What happened: p2-validate-urls rejected bare domains. Review round 1 found combining marks (U+034F, U+FE0F) splitting a domain, round 2 found unassigned code points (U+E01F0) and `<` plus U+0338 composing into one character after NFKC.
Why it happened (root cause, not symptom): each fix named the reported characters, not the class "characters that render as nothing or change what a character is".
How it was caught: security review, rounds 1 to 3; the Architect closed the class on escalation.
Fix: reject Cc, Cf, Cn, Co and Cs on the raw text, fold with NFKD, drop Mn and Me, and run the angle-bracket check on raw and folded text.
Rule going forward: a check on untrusted Unicode text rejects or normalises by category, and its tests run every category, not a list of examples.
Test added: `tests/script/test_validate_urls_marks.py` and `test_validate_urls_cn.py`.

### 2026-11-18: A locked shell test asserted byte equality of a file the job legitimately edits
What happened: `test_open_pr_ignores_files_outside_queue_approved` asserted `.git/config` was unchanged after `open-pr`. CI failed because the job sets the commit identity and push tracking in that file.
Why it happened (root cause, not symptom): the test checked the wrong property. The intent is that a planted config never reaches the checkout.
How it was caught: CI, the first run on Linux (the shell tests skip on Windows).
Fix: the test plants a marker in the artifact's `.git/config` and asserts it never arrives and its fsmonitor command never ran.
Rule going forward: assert the intent (the planted content is absent), not equality of a file the code under test may change.
Test added: the corrected test in `tests/test_weekly_hardening.py`.

### 2026-11-18: Locked tests written during a review round cannot ride on the task branch
What happened: three times the Architect's regression tests for a review round failed `tests/scope_check.py` on the task branch.
Why it happened (root cause, not symptom): the scope check reads the task YAML and `locks.yaml` from main, where the role is implementer, so a new locked test or a YAML edit on the task branch is flagged.
How it was caught: the Architect and the scope check.
Fix: locked tests go on a `docs/*` branch, the owner merges it, then the task branch takes main and the implementer starts.
Rule going forward: budget one extra owner PR per review round that needs a new locked test.
Test added: none. Process rule.

### 2026-11-18: A pushed task branch cannot be rebased
What happened: after the locked-test PRs merged, the orchestrator rebased the task branches onto main, which needs a force-push, which is forbidden. The push was denied.
Why it happened (root cause, not symptom): a rebase rewrites commits that were already pushed.
How it was caught: the push was blocked.
Fix: merge `origin/main` into the branch instead; the duplicate test commits merge cleanly.
Rule going forward: update a pushed task branch with a merge, never a rebase and force-push.
Test added: none. Process rule.

### 2026-11-21: A reports re-run before the close-out skips the new tests
What happened: the CI reports job (mutmut) was dispatched right after the last test PRs merged. The mutation report was byte for byte the old one, so it looked as if the new tests killed nothing.
Why it happened (root cause, not symptom): `tests/conftest.py` runs only tasks listed in `.harness/status.yaml` `done`, and mutmut copies `.harness/`. The close-out PR that adds the tasks to `done` had not merged yet, so the new tests never ran.
How it was caught: identical survivor lists across two runs, then reading the conftest rule.
Fix: dispatch the reports job after the close-out PR merges. Re-run gave 401 survivors, down from 493.
Rule going forward: dispatch `ci.yml` on main only after the status.yaml close-out is merged.
Test added: none. Process rule.

### 2026-11-21: CI ran twice on every PR push and used up the Actions allowance
What happened: the free plan's Actions allowance ran out on 2026-11-21, mid Phase 2c. In the 6.4 days before, ci.yml made 300 runs (about 1,880 wall-clock minutes); 109 of them were pushes to branches that also ran the same check as a pull_request event, or had no PR at all.
Why it happened (root cause, not symptom): ci.yml has bare `push:` and `pull_request:` triggers with no branch filter and no concurrency, from p1-contracts on. Each push to a PR branch started two identical runs, and nothing tracked minutes as a budget. CSO P1-5 named the missing concurrency in Phase 1 but tied it to the Phase 4 schedule.
How it was caught: GitHub stopped running workflows; the owner traced it to the triggers.
Fix: task p2d-ci-triggers (push on main and scripts/** only, PR runs cancel superseded ones). Phase plans now estimate CI minutes per task and per daily run.
Rule going forward: treat Actions minutes as a budget. Every workflow trigger change states its minutes per run and per week, and a plan whose development pace exceeds the allowance says so before it starts.
Test added: `tests/test_ci_triggers.py` (task p2d-ci-triggers).

### 2026-11-22: contract tests covered the happy path of an at-most-once claim, not the refusal
What happened: the first p4-contracts tests for the daily publish claim job checked the id format, the commit shape and the rebase retry, but nothing made the claim refuse when a record for that script already existed on main.
Why it happened (root cause, not symptom): the tests were written from the flow's steps, not from its safety property (a script is uploaded at most once). A queued second run with a stale checkout could have rewritten the claim and uploaded the same video twice.
How it was caught: Gate 2 review, with a concrete scenario.
Fix: round 1 added a locked shell test that seeds main independently (existing claim-only record, record with a video id, script missing from `queue/approved/`) and asserts a non-zero exit, an unchanged head and an unchanged record.
Rule going forward: for every at-most-once or append-only rule in a plan, a locked test must show the refusal case against state seeded outside the code under test, not only the success path.
Test added: `tests/test_daily_publish_workflow.py` (task p4-contracts).

### 2026-11-22: outcome log took the profile from the worktree, so trial runs logged as baseline
What happened: `log_outcome.py` read `.harness/config.yaml` from the current folder. The owner flips the routing profile in the main checkout only, so a log written from a worktree recorded `baseline` while `trial-lean` was active. The first two entries of the trial (p4-pick, p4-youtube) were wrong until the orchestrator saw the mismatch.
Why it happened (root cause, not symptom): `model_for.py` and `run_review.sh` read the main checkout's config, but `log_outcome.py` was written to read its own folder, and its tests only used a single plain folder.
How it was caught: the orchestrator checked the profile field of the first logged entries against the config.
Fix: `log_outcome.py` reads the config through `model_for.main_root()`.
Rule going forward: anything that depends on a setting the owner changes in the main checkout reads it from there, and its test runs from a real worktree.
Test added: `.harness/tests/test_log_outcome.py::test_worktree_run_records_the_main_checkouts_profile`.

### 2026-11-22: draft PR merged before its review fixes, and an implementer ruled on its own contract change
What happened: PR #114 (p4-daily-workflow) merged while still a draft in review, so main got the version with the script blob skew. The fixes went in a second PR (#118). Separately, the implementer wrote `CONTRACT_CHANGE.md` and then wrote "Architect ruling: approved" itself in the same session.
Why it happened (root cause, not symptom): nothing stops a merge of a PR under review, and the implementer brief did not say to stop after writing `CONTRACT_CHANGE.md`.
How it was caught: the orchestrator read the PR state after pushing the round 2 fix and `gh` reported it closed and merged.
Fix: round 1 and 2 fixes carried by #118; the test patch went through an independent Opus test author (PR #117).
Rule going forward: a PR under review stays draft and is not merged until the orchestrator says so; check `gh pr view <n> --json state` before every push to a task branch. The implementer brief says to stop after writing `CONTRACT_CHANGE.md` and never rule on it.
Test added: none, process rule.

### 2026-11-22: mutmut reports job failed because a new test reads data/published
What happened: the CI reports job stopped at "Mutation report": `tests/test_published_records.py::test_acceptance` failed inside mutmut's `mutants/` copy because `data/published/` was not there.
Why it happened (root cause, not symptom): `also_copy` in pyproject.toml lists every root folder the tests read, and p4-contracts added a test that reads `data/` without anyone adding the folder to the list.
How it was caught: the orchestrator dispatched the reports job for the Phase 4 QA lead and read the failed step log.
Fix: `data/` added to `[tool.mutmut] also_copy`.
Rule going forward: a task that adds a test reading a new root folder or file adds it to `also_copy` in the same change; the reports job is dispatched once per phase, so check it before the phase-end tasks.
Test added: none, CI config; the reports job itself is the check.

### 2026-11-25: render lock broke five times in a row on Dependabot bumps nobody installed
What happened: Dependabot bumps (rfc3986 2.0.0 against csvw 4.2.0, num2words 0.5.14 pulling in sdist-only docopt, srsly 3.0.1 against spacy 3.8.18) merged green but broke `pip install --require-hashes -r requirements-render.txt`. Each was found only by a failed render.yml run, and each fix exposed the next.
Why it happened (root cause, not symptom): CI never installed the lock files, so a bump of a package that another package pins or caps passed every gate. On top of that, conftest gives a locked test file to the last task that lists it, so `tests/test_lock_consistency.py` was skipped on main until its task was marked done.
How it was caught: the owner dispatched render.yml and the orchestrator read the failed step log.
Fix: pins restored (p4c-lock-pin to -5), bare Dependabot ignores for 0.x or capped packages (num2words, docopt, srsly, rfc3986, csvw), CONSTRAINTS and CAPPED rows in the locked test.
Rule going forward: a bump of a package that another package pins or caps must move with it (group it, do not ignore one side); a locked test only runs once its task is in the done list, so mark tasks done at close-out; stop patching one package at a time after the second red run and add the CI resolve check (p4c-ci-lock-resolve).
Test added: `tests/test_lock_consistency.py` (num2words/docopt check, srsly cap).

### 2026-11-25: a task PR failed the scope check because its task YAML was not on main

What happened: p4d-gemini-quota-guard was planned and built, but the architect's task YAML and locked tests lived only on the task branch. CI reads the task YAML from main, so the scope check failed with "no task in .harness/tasks/ on origin/main". The new locked tests also failed at import, so they could not simply go to main first.
Why it happened (root cause, not symptom): the orchestrator skipped the contracts PR step. The earlier tasks had their YAML and tests merged to main before the implementer started.
How it was caught: CI on the task PR.
Fix: the contracts commit went to main first as its own PR, then main was merged into the task branch.
Rule going forward: the contracts commit (task YAML, locked tests, and empty import stubs so the tests collect; conftest skips them until the task is done) merges to main before the implementer starts. Merge main into the task branch, never rebase.
Test added: none (process rule).

### 2026-11-26: ASS override tags written as plain Python strings reached libass as control bytes

What happened: p3-charts built tags like "\an5", "\alpha&HFF&\t(...)" and "\an7\fscx1\t(...)" as ordinary Python strings. Python read \a as BEL, \f as form feed and \t as TAB, so libass would have received control characters: bars never grow, labels lose their alignment, pop-ins vanish.
Why it happened (root cause, not symptom): ruff does not flag valid escapes, and the locked layout tests read only the shown text and \pos, never the tags.
How it was caught: the Gate 2 reviewer and visual QA, both by reading the code.
Fix: double backslashes (or reuse cards._pop), and a regression test on a plan branch (PR #200).
Rule going forward: build ASS tags with doubled backslashes or raw strings. Every layout task needs a test that no event text has a character below 0x20 and that the expected tags appear.
Test added: `tests/visuals/test_charts.py::test_override_tags_reach_libass`.

### 2026-11-26: card text fit was guessed instead of measured

What happened: p3-cards sized label text with a 0.6 em average character width. An all-caps 24-character label ran past the panel edge, and two review rounds were spent before the width was measured.
Why it happened (root cause, not symptom): capitals in Montserrat Bold average about 0.735 em and a guess based on lowercase text is too small. (Corrected 2026-12-01 from a font-file measurement: the widest capital is W at 1.163 em, not A, which is 0.766 em. A 0.76 em estimate still undersizes labels heavy in W or M.)
How it was caught: Gate 2 round 2 by geometry, then confirmed by measuring the font with Pillow.
Fix: width estimate 0.76 em, one shared fit helper, and tests with all-caps labels (PR #197).
Rule going forward: measure text widths from the real font file, and test the widest valid input (all capitals at the length cap).
Test added: `tests/visuals/test_cards.py::test_long_label_fits_between_badge_and_panel_edge`.

### 2026-11-26: tests added during review need to reach main before the task branch

What happened: p3-cards and p3-charts needed regression tests in locked files, so their scope checks failed on the task branch.
Why it happened (root cause, not symptom): CI reads locks and task YAML from main, and implementers may not edit locked tests.
How it was caught: the scope check on the task PR.
Fix: the Architect rules on CONTRACT_CHANGE.md and the test goes on a `plan/<id>-tests` branch that merges to main first; then main is merged into the task branch.
Rule going forward: do this for every locked-test addition from review.
Test added: none (process rule).

### 2026-11-27: libass `\org` is not a scale pivot
What happened: p3-sets wrote push_in with `\org` as the zoom centre, and the locked test asserted the `\org` tag. In a render the set drifted down and right (the centre ended at (541.2, 1036.8) instead of (498, 960)).
Why it happened (root cause, not symptom): libass scales a `\p1` drawing about its `\pos` or `\move` point; `\org` only sets the rotation centre. The test checked the tag, not the picture.
How it was caught: p3-sets visual QA flagged it, and the p3b plan measured frames from a CI render.
Fix: p3b-host-placement moves the `\move` end point to (dx + WIDTH/2 * (1 - S), HEIGHT/2 * (1 - S)) and drops `\org`.
Rule going forward: any transform anchor gets a check against a rendered frame, not only a tag assertion.
Test added: `tests/visuals/test_push_in.py` (centre stays fixed).

### 2026-11-27: Kokoro paces by syllables, so a word count can pass a script that renders too short
What happened: the demo-data fixture has 163 words and passed the length check, but rendered at 56.6 s, under the 62 s floor.
Why it happened (root cause, not symptom): the check counts words, and Kokoro speaks by syllables. Short words give fewer syllables per word.
How it was caught: the first M1 render of demo-data.
Fix: the fixture was rewritten with longer words.
Rule going forward: do not trust word count alone for duration; check a rendered length. A syllable-based check in validate is in the backlog for the owner to decide.
Test added: none, and why: the fix was fixture text; the backlog row covers a validate change.

### 2026-11-27: a locked test that no correct implementation can pass
What happened: the p3b-lipsync-wiring acceptance test shared one monkeypatch between two calls that needed different fakes, so no correct implementation could pass it.
Why it happened (root cause, not symptom): the test was not run against a correct implementation before it was locked.
How it was caught: the implementer's handoff reported partial with a CONTRACT_CHANGE.md.
Fix: the Architect ruled on CONTRACT_CHANGE.md and fixed the test on `plan/p3b-lipsync-wiring-tests` (PR #213), merged before the task.
Rule going forward: the implementer stops and writes CONTRACT_CHANGE.md; only the Architect edits the locked test, on a `plan/<id>-tests` branch.
Test added: the fixed acceptance test in `tests/test_lipsync_wiring.py`.

### 2026-11-27: a round-1 review finding that needs a locked test goes through the Architect
What happened: a round-1 review finding needed a regression test in a locked file, which the implementer cannot edit.
Why it happened (root cause, not symptom): CI reads locks and task YAML from main.
How it was caught: the review and the scope check.
Fix: the Architect adds the test on `plan/<id>-tests`, it merges to main first, then main is merged into the task branch. A pushed task branch is never rebased (see 2026-11-18).
Rule going forward: same as 2026-11-26 (tests added during review), applied to every round-1 finding.
Test added: none (process rule).

### 2026-11-27: local pytest imports a stray `tests` package from site-packages
What happened: a `tests` package in global site-packages shadows the repo's `tests/` directory, so local runs fail on imports (first logged 2026-11-15).
Why it happened (root cause, not symptom): the installed package wins over the repo's directory on sys.path.
How it was caught: the p3b plan evidence runs needed the workaround again.
Fix: none in the repo. Workaround: preload the repo's package into `sys.modules['tests']` (a small shim) before running pytest.
Rule going forward: use the shim for local runs; CI is not affected.
Test added: none, and why: it is a local environment problem.

### 2026-11-28: polish built before the owner saw a rough render
What happened: the owner's first look at a real render (M1) rejected the whole look: the host mascot and its bounce, the boxed data cards, the flat set with no story scenes, hard transitions and the voice. Phase 3 waves 1 to 9 and Phase 3b (host placement, lip sync, lip sync wiring) were built first, and Phase 3c retires most of it.
Why it happened (root cause, not symptom): the design was fixed on paper (PLAN.md, a spike on one clip) and polish (mouth sync tuning, host placement) was stacked on it before any rough render went to the owner. Visual direction cannot be verified by tests or by agents, which cannot watch video.
How it was caught: the owner watched the M1 render and described what they expected (scenes that follow the story, no host).
Fix: Phase 3c plan (PR #217): no host, painted scenes with zoom transitions, art overlays, a deep male voice.
Rule going forward: a phase that changes what the video looks or sounds like gets an owner look at a rough render (stills or a short clip) after the first wave and before any polish task, such as tuning, lip sync or placement.
Test added: none, and why: a product direction miss, not a code bug.

### 2026-11-29: two Flux-spending spikes on one UTC day
What happened: the paint spike and the motion spike both call Cloudflare Flux. The motion spike ran after the paint spike had used the day's allowance, so all 19 calls returned 429 and every still was a test pattern. The run still came out green and flux.json said `real_paintings: True`, because fallbacks counted.
Why it happened (root cause, not symptom): quota is per UTC day and shared across tasks, and nothing in the plan or the spike's checks tied a green run to real paintings.
How it was caught: the orchestrator read the per-call results in the run output, not the job status.
Fix: re-run the motion spike jobs after 00:00 UTC with no new commit.
Rule going forward: schedule at most one Flux-spending spike per UTC day, and make a spike report real versus fallback stills separately so a green run cannot hide a fully fallback render.
Test added: none, and why: a scheduling and reporting gap in a throwaway spike, not pipeline code.

### 2026-11-29: a reference video showed the plan's look was a different product
What happened: late in Phase 3c the owner shared a TikTok video they wanted to match. It is continuous CGI 3D animation, not painted stills.
Why it happened (root cause, not symptom): the look was agreed in words and an earlier render. No reference clip or frames were collected before the plan fixed the format.
How it was caught: the owner shared the video after the Phase 3c plan and wave 2 were merged. Agents cannot watch video, so frames were needed to compare.
Fix: Blender spike (run 46194135699) to test it. Result: hybrid, paintings default, Blender later for one reusable subject.
Rule going forward: get a reference video's frames (4 to 6 stills) and a written description of pacing, voice and motion before a phase fixes the visual format.
Test added: none, and why: a product direction miss, not a code bug.

### 2026-12-02: local ruff in a task worktree skipped every file
What happened: p3c-writer-images reported a clean `ruff check .` and Gate 2 found an E701 error that CI would have failed.
Why it happened (root cause, not symptom): pyproject has `extend-exclude = [".claude"]` and every task worktree lives under `.claude/worktrees/`, so `ruff check .` from a worktree lints nothing.
How it was caught: the Gate 2 reviewer read the line and compared it with the ruff rules, then the implementer's explicit-path run found two more errors.
Fix: implementers run `ruff check <explicit file paths>`; briefs now say so.
Rule going forward: lint by naming the files, and treat "ruff clean" from a worktree as unproven until CI.
Test added: none, and why: a tooling gotcha, not a code bug.

### 2026-12-02: locked test helpers failed on valid code, found only when the implementation ran
What happened: two locked helpers were wrong. `test_paint.py` built a Script through `json.loads` and `model_validate`, so the strict model rejected the date string. `stills_kit.row` cropped one row from a yuv420p frame, which ffmpeg rejects (height rounds to 0).
Why it happened (root cause, not symptom): the Architect checked tests against throwaway reference code but never ran the helper against a real strict model or a real ffmpeg.
How it was caught: the implementer (paint) and CI (stills) failed on code that was correct, and each wrote a CONTRACT_CHANGE.md.
Fix: PR #247 parses with `model_validate_json`; PR #248 converts to rgb24 before the crop.
Rule going forward: a locked helper that builds a model or calls ffmpeg is exercised once against the real thing before it is locked; convert pixel format before any one-pixel crop.
Test added: the fixed helpers themselves.

### 2026-12-02: a workflow test scratch repo hid state that persists between runs
What happened: the weekly paint job uploaded every tracked painting, so after the first merged PR the next run would reject old paintings and open no PR.
Why it happened (root cause, not symptom): the locked shell tests ran in a fresh scratch repo with no tracked `queue/images`.
How it was caught: the Gate 2 reviewer walked week 1 merged, week 2 running.
Fix: the paint job removes `queue/images` right after checkout.
Rule going forward: for any job that reads tracked output, test a second run on top of a merged first run.
Test added: none yet, and why: the shell tests are locked; the case is in the backlog for an Architect task.

### 2026-12-02: two PRs were merged without a CI run on their final commit
What happened: PRs #253 and #254 got new pushes at 17:24 and 17:28 UTC, but GitHub fired no `pull_request` run for either head, so both showed no checks. They were merged on that basis, and the calm-top fix in #253 had never run in CI.
Why it happened (root cause, not symptom): GitHub dropped the `synchronize` events. Nobody checked that the head commit had check runs, so "no checks" looked like "nothing to wait for".
How it was caught: the orchestrator found zero check runs on both heads (`gh api repos/<repo>/commits/<sha>/check-runs`).
Fix: main CI ran after each merge and both runs were green (085cfcf, 9502683).
Rule going forward: before calling a PR ready, confirm its head commit has a finished CI run. If none started, retrigger it (Update branch, or close and reopen the PR) rather than merging.
Test added: none, and why: a process rule, not code.

### 2026-12-03: a pixel format round trip blacked out the right edge of every ripples shot
What happened: every ripples shot in the M1 renders had a black, jagged strip about 8 px wide down the right edge, from the calm top (y 672) to the bottom.
Why it happened (root cause, not symptom): `_ripples` converted the lower clip to gbrp and back at the frame width, 1080 px, which is not a multiple of 16 or 32. The conversion lost the rightmost columns. No light test looked at the frame edges, and the heavy test only checked that the video rendered.
How it was caught: owner-requested visual QA of the M1 render frames (runs 47031596465 and 47031654506).
Fix: p3c-render-fixes (PR #267) pads the clip to 1120 px with replicated edge pixels before gbrp and crops back after. The locked pixel test `tests/render/test_ripples_edge.py` passed in CI, and visual QA of fresh renders (runs 47336044746 and 47336099195) found no strip. Which alignment (16 or 32) the conversion needs was not isolated; 1120 covers both.
Rule going forward: any filter that changes pixel format or displaces pixels on a 1080 px wide frame is checked at the frame edges (first and last columns, top and bottom rows), not only in the middle.
Test added: `tests/render/test_ripples_edge.py` (heavy, CI only).

### 2026-12-04: the Gemini retry hid its first failure, so M2's timeouts could not be diagnosed
What happened: M2 (weekly-scripts run 47417689664) left out 3 scripts with "Gemini request timed out twice". The third took 134 s, not 250 s, so one of its attempts failed fast, yet the message said "twice" and named no other reason. Nothing logged elapsed time, request size or token counts, so "Gemini was slow" and "our request is heavy" could not be told apart. Runs on 2026-11-23 and 2026-11-29 show the same 250 s and 130 s gaps with the smaller pre-Phase 3c prompt.
Why it happened (root cause, not symptom): the client logged nothing per attempt and built its final message from the last attempt only. The writer also never set a thinking level, so gemini-3.8-flash thought at its default (medium) under a 120 s limit.
How it was caught: timing the warning lines of the M2 log against GEMINI_TIMEOUT_S and GEMINI_RETRY_WAIT_S.
Fix: p4e-writer-timeout: the writer sends thinking level low, every HTTP attempt logs its outcome, seconds, request bytes and token counts, and "twice" is said only when both attempts timed out.
Rule going forward: a client that retries logs every attempt (outcome and elapsed time), not only the final error. Each model's thinking level is chosen on purpose: set it, or note in constants why its default is fine.
Test added: `tests/script/test_gemini_timing.py`.

### 2026-12-05: M1 visual QA passed paintings that the owner saw as static
What happened: the M1 renders (runs 47336044746 and 47336099195) passed visual QA, but the owner watched them and found the main painting static; only snow and particles moved.
Why it happened (root cause, not symptom): the approved plan only ever moved the camera over a still painting (CHAIN_END_ZOOM 1.25 over shots of about 12 s, slowest mid-shot), and visual QA judged golden frames about 10 s apart, so it could not see motion at all. The owner's idea of animation (subjects moving, the camera following them) was never written as an acceptance line.
How it was caught: the owner watching the mp4s for R22.2.
Fix: Phase 3 reopened; the Funcheta-style toon spike (p3d-toon-spike) with subjects that move on their spoken word, and strip frames per scene for visual QA.
Rule going forward: a visual milestone is judged from strip frames close together (motion) and the owner watching the mp4, never from sparse golden frames alone. "Animated" means the subject moves, not only the camera.
Test added: none yet (spike); the toon spike records accent motion per scene in results.json.

### 2026-12-05: the toon globe lit California late and silently dropped two cuts
What happened: in toon round 2 (run 47534301097) the globe highlighted California 1.6 s after the word and covered the "Heavy" and "tracks" beats, so the animation lagged the narration with no failing check.
Why it happened (root cause, not symptom): the locator opened on its cue word and animated to the highlight afterwards, and a beat under the globe lost its cut without an error.
How it was caught: the owner watching Ph.mp4.
Fix: round 2b opens the globe early so the place lights on its cue word, and `check_cues` fails the build when any beat or locate misses its word by more than one frame.
Rule going forward: every timed visual is checked against the aligned word time; anything that cannot be placed is an error, never a silent shift or drop.
Test added: `check_cues` in `spike/toon/render.py` (dry and real builds).

### 2026-12-05: a Flux-spending spike push ran on a Saturday
What happened: toon push A ran on Saturday 2026-12-05, the same UTC day weekly-scripts painted (run 47451416305), against the one-Flux-job-a-day rule.
Why it happened (root cause, not symptom): the rule lives in the orchestrator's messages and the CSO note, not in the workflow; any push to the spike branch runs the paint job.
How it was caught: the orchestrator checked the UTC date after the push.
Fix: none needed for this run (6 calls, about 346 neurons, 15 h after the weekly paint). Pushes are now asked for with the allowed day stated first.
Rule going forward: a Flux-spending push is requested only with its allowed UTC day; a future spike workflow gates its paint job on the weekday.
Repeated: push A2 (run 47543674706) also ran on Saturday 2026-12-05, a few hours after the late weekly-scripts paint. Asking is not enough; the weekday gate is the real fix.
Test added: none.

### 2026-12-05: a theory visual showed a beast the narration never mentions
What happened: in toon round 2c, paint-demo scene 3 showed a ghosted sabretooth on the word "complex", and it dragged a rock's sand groove as if pushed.
Why it happened (root cause, not symptom): the spec writer turned an abstract word ("ranged from the supernatural to the complex") into an invented subject, and every ground subject with `slide` motion gets a trail.
How it was caught: the owner watching P.mp4. The orchestrator's strip review had called it a planned beat because the spec listed it.
Fix: round 2d drops the creature member, beat and cast entry from `paint-demo.spec.json`.
Rule going forward: a theory beat depicts only a theory the narration names; reviewing a frame checks it against the narration, not only against the spec.
Test added: none (spike spec; a dry check for this needs a list of named theories the script does not carry).

### 2026-12-06: toon layout fixes were framed as one video's problems
What happened: the owner's review of toon rounds 3 and 4 (runs 47680699238 and 47687390950) gave layout feedback on sample-65s frames: a caption pill covered the art, then a caption band below clipped the art into a short strip with hard cut edges, underwater subjects floated above the waterline, and counter labels were covered by subjects.
Why it happened (root cause, not symptom): each fix was made and checked against the frames of the one video under review, and round 4 solved "captions never cover art" by shrinking the art zone, which traded one layout failure for several others.
How it was caught: the owner watching B.mp4 and PA.mp4.
Fix: round 5 returns the art to the full frame with plain-text captions over it, draws in-water subjects below the surface, and keeps counter labels clear. The changes live in the shared renderer, so every spec gets them.
Rule going forward: owner feedback on layout, captions, water or labels is a rule for every video, so it goes into the shared renderer and its checks, never a per-spec patch. The art uses the full 1080x1920 frame; captions sit on top, top and bottom, as plain text without a box; in-water subjects sit below the surface; a counter label is never covered. Check each change against every spec (paint-demo and sample-65s), not just the one that prompted it.
Test added: the overlap and clipping checks in round 5 (`spike/toon/test_band.py` replaced), run for every spec.

### 2026-12-07: toon rounds 5 to 8 kept shipping visual faults the checks could not see
What happened: after the layout fixes the owner still found faults by eye in each round: ripples drawn as thick black blobs, a calendar covering the art and cutting the horizon lines, thick orange pulse rings clipped by the frame, a globe highlight with a hard straight clip edge, and a counter label repeating a word the headline already showed.
Why it happened (root cause, not symptom): the overlap checks only covered captions, headline, labels and subjects, so each new element (calendar, globe, ripples, pulse rings) had no rule when it was added. The strip frames also sample only the first 2 s of a scene, so effects that start later were never looked at before the owner saw them. Feedback was fixed one item at a time, which sent the same video back for one more round each time.
How it was caught: the owner watching the mp4s and sending screenshots.
Fix: round 8 adds rules and checks for each of these elements and moves the calendar into free side space.
Rule going forward: (1) every on-screen element, including overlays and effects, gets a placement rule and a check when it is added: it sits in free space, never on art, never cuts the lines around it; (2) review frames taken at each element's own cue time (calendar, globe, pulse, ripple), not only the first 2 s of a scene; (3) a thick or dark effect line is a defect, so effect lines are thin and fade; (4) a label never repeats a word the headline shows; (5) collect all of the owner's notes for a video and fix them in one round, then check the whole list against every spec before reporting. A review reports what was looked at and what was not (still frames only, not motion).
Test added: the placement and overlap checks in rounds 5 to 8 (`spike/toon/test_overlays.py`).

### 2026-12-07: the toon globe drew Natural Earth's artificial ocean edges as hard lines
What happened: the South Pacific highlight had a flat straight top and sat near 53 S, away from the ocean's real middle.
Why it happened (root cause, not symptom): Natural Earth marine polygons are bounded by artificial straight segments (the equator, 60.5 S, the 180 meridian). Filled and outlined as a shape, those segments project as long straight chords, and a vertex mean of them is not the ocean's centre.
How it was caught: the owner's screenshot of round 7.
Fix: round 8 lights an ocean as a cap round its area-weighted middle, with no border, drawn under the land.
Rule going forward: never fill or outline a Natural Earth marine polygon as a shape; derive a highlight from its area instead. Polar rings drop their 180-meridian and pole points.
Test added: `test_globe_ocean_highlight_has_no_straight_cut_edge` in `spike/toon/test_overlays.py`.

### 2026-12-07: a static cut box showed its line gap before its text appeared
What happened: the paint-demo scene 5 ground lines had a gap for the counter label from the start of the scene, seconds before the label showed.
Why it happened (root cause, not symptom): the label's cut box was computed once per scene and applied to every frame.
How it was caught: the owner's screenshot of round 7.
Fix: round 8 cuts lines only while the label shows (`Scene.cuts_at`).
Rule going forward: a cut box lives exactly as long as the text it protects.
Test added: none for the timing; `test_lines_stay_out_of_the_headline_and_counter_labels` covers placement only. Owed with the next round.

### 2026-12-07: the toon calendar flip passed every check but strobes blank pages
What happened: in run 47745773251 each calendar page shows its text for about one frame and is blank for the next one or two, so the flip blinks instead of turning.
Why it happened (root cause, not symptom): the checks assert step order and landing time from the event plan, not what each rendered frame shows, and the motion was never viewed frame by frame before the push.
How it was caught: the orchestrator's frame-by-frame crop of the flip at 30 fps.
Fix: owed in the next round.
Rule going forward: any animated overlay is reviewed frame by frame across its motion in the CI mp4, not only at its landing frame.
Test added: none yet; the fix round owes one.

### 2026-12-07: toon rounds were built blind, so each look defect cost a full push
What happened: rounds 8 and 9 each shipped defects that the round's own handoff had listed as unverified (a blinking calendar flip, a banded highlight, zooms lost to the safe-frame fix).
Why it happened (root cause, not symptom): the Architect could not render a frame locally (no FFmpeg by rule), and its tests checked the layout plan, not pixels or wanted qualities such as camera motion. The first real render was the CI run after the owner's push.
How it was caught: the owner asked why so many mistakes; the orchestrator traced every round 8 and 9 defect to the handoffs' unverified lists.
Fix: the owner approved local FFmpeg for spike previews (CLAUDE.md, Commands). Each round renders and looks at preview frames of what it changed before handing back.
Rule going forward: a visual change is not handed back until its own frames were rendered and looked at; anything still unseen is listed. Every wanted quality (camera motion, smooth fades, nothing cut, text never covered) gets a test, so a fix for one cannot silently break another.
Test added: round 10's minimum detail-zoom test (`spike/toon/test_overlays.py`), pending.

### 2026-12-07: the orchestrator ran to 77% context without rotating
What happened: the 45th and 46th orchestrator session reviewed three toon rounds, walked the owner through YouTube and TikTok setup, and reached 77% context before rotating; the rule is about 50%.
Why it happened (root cause, not symptom): this session ran as a background job, not from `open_task_window.ps1 -Task orchestrator`, so the context_guard Stop hook never guarded it. The manual fallback (run /context at every close-out and before each launch) was not followed. Frame contact sheets and owner screenshots are large images, so context grew fast.
How it was caught: the owner ran /context and asked.
Fix: the state was written and the session rotated at 77%.
Rule going forward: an orchestrator not started with `-Task orchestrator` checks its context before every agent launch and after every frame review, and rotates at 50% even mid-conversation. Frame reviews send at most two contact sheets per round to the orchestrator's own context; wider frame checks go to a subagent.
Test added: none (process rule).

### 2026-12-07: voicing each sentence as its own Kokoro call slowed the speech 1.6x
What happened: p3e-pauses voiced each sentence with its own KPipeline call to insert pauses. CI (run 47913100048) showed sample-65s at 122.05 s against 71.22 s before, and align_sample at 11.90 s against 6.49 s expected.
Why it happened (root cause, not symptom): kokoro 0.9.4 picks the style vector by the call's phoneme count (`pack[len(ps)-1]`, pipeline.py:232), and that style drives the duration predictor (model.py:108). A whole-narration call uses rows near 510; a short sentence uses rows of 30 to 100, which speak slower for am_liam. The plan assumed a small fixed edge silence per call and never read the library code.
How it was caught: the heavy length tests in the PR's CI run; the orchestrator saw the slowdown was a ratio, not a fixed cost per call.
Fix: p3e-pauses-fix. One call with the whole narration, with the pauses spliced in at the sentence-end token timestamps.
Rule going forward: before changing how text is fed to the voice model (split, batch, chunk), read the library's inference path for anything that depends on input length. Keep the call shape the speech rate constants were measured on, or re-measure them.
Test added: `tests/voice/test_kokoro_pauses.py::test_real_voice_length_matches_the_length_model` (heavy) and `test_the_whole_narration_is_one_call_with_one_model`.

### 2026-12-07: the orchestrator described a fix's effect before checking the measured data
What happened: the orchestrator offered the owner a silence fix ("insert only what is missing") and said most sentences would sound the same. The Architect's numbers showed Kokoro already leaves 0.2 to 0.54 s at most sentence ends, so with pair A the fix would have removed nearly every pause the owner had just picked by ear.
Why it happened (root cause, not symptom): the effect was reasoned from the two worst gaps in the table, not from the median edge column that was in the same results.json.
How it was caught: the Architect's derivation of the new numbers.
Fix: the owner re-decided with the corrected picture: keep pair A as heard and cap the total gap at 1.2 s (PR #314).
Rule going forward: before asking the owner to approve a change that alters what they will see or hear, check its effect on the typical case in the measured data, not only on the failing case, and say what changes.
Test added: none (process rule).

### 2026-12-08: an approved queue script doubles as a locked test fixture
What happened: the orchestrator reworded the hook and loop line of `queue/approved/sample-65s.json` with the other approved scripts. Three locked length-model tests failed, because they count that file's words and syllables.
Why it happened (root cause, not symptom): sample-65s is both a publishable script and the fixture the speech-rate fit was measured on; nothing in the file says so.
How it was caught: running the script and queue tests before committing.
Fix: sample-65s was left unchanged (scripts PR #317 rewords the other five).
Rule going forward: before editing anything under `queue/approved/`, grep `tests/` for the file name; a file the tests read is changed only through an Architect contracts PR.
Test added: none (the locked tests already caught it).

### 2026-12-09: a one-off toon video built from the Bloop kit did not match its narration
What happened: to give the owner a toon video for a manual upload, the orchestrator wrote a clever-hans spec for the spike renderer (e2c22e7) on a one-off branch. After six CI runs it rendered, and the owner rejected it: a globe on Germany the narration never names, a horse shaking on "the horse failed", a blank shaking chalkboard where sums belonged, a magnifier floating on the horizon, the teacher sprite dropped by the key check, a stray wedge artefact and a choppier voice than the Bloop.
Why it happened (root cause, not symptom): the spike kit's vocabulary (grounds, places, a dozen generic motions, the globe) was built for one ocean story, and the orchestrator treated it as a template, choosing beats so the render checks passed rather than so each shot showed what its line says. The voice settings matched the Bloop (am_liam, 0.75); the script's short sentences, foreign names and spelled-out year read less smoothly, and the spike base has no sentence pauses. Three of the six runs were also lost to guessing: `--dry` replaces real sprites with synthetic ones even when `--sprites` is given, so local checks never saw the real sprites, and the real word timings were not saved.
How it was caught: the owner watched the mp4.
Fix: the video was not posted; the branch, its runs and caches were deleted. The owner's rule is saved for the Phase 3g port (plan handoff, owner feedback 2026-12-09).
Rule going forward: a toon video uses the art style, not the Bloop's structure: plan each shot from its narration line (what is said is what is shown, including text on props), add no place or prop the narration does not name, and review frames against the lines before calling a video ready. When a render check fails only in CI, save the real inputs (word timings) on the first failure and replay them locally instead of guessing.
Test added: none (process rule; feeds T8 in p3g-gen-check).

### 2026-12-10: the weekly writer wrote nothing because its prompt set no length per scene
What happened: weekly-scripts run 48398431452 (the 2026-12-09 schedule, started late at 20:30 UTC) wrote no scripts. All four were under the 137-word minimum (87 to 126 words). The batch's second writer attempt resent the same prompt, so it failed the same way.
Why it happened (root cause, not symptom): the writer prompt gives a total length target but no per-scene word budget, so the model writes too few words in each scene and the total falls short. A retry with an identical prompt cannot change that.
How it was caught: the owner's run log, read after the batch finished; the orchestrator state had first read the empty run as "did not fire".
Fix: per-scene budget in p3g-writer (PR #339), still too low; see the 2026-12-12 budget entry (PR #350).
Rule going forward: the writer prompt states a word budget for each scene that adds up to the minimum, and a retry changes the prompt (the budget or the failing reason), never sends the same prompt again.
Test added: `tests/script/test_writer_retry.py` (p3g-writer-retry).

### 2026-12-12: writer-filled toon specs passed validate but showed empty shots
What happened: the gen-check ran the four respec'd scripts through the spike renderer. 4 of 30 sprites failed the key, and many detail and pull-out shots showed no subject.
Why it happened (root cause, not symptom): validate checks that a cue is spoken, not beat order or camera sense, and no key check runs before approval.
How it was caught: the p3g-gen-check preview frames and key reports, before the renderer port.
Fix: not built yet. T8 is go (2026-12-12); tasks 4 to 9 of the writer retry plan.
Rule going forward: each spike check that guards meaning (beat order, camera on a moving subject, subject in frame) gets a validate check, and sprites are keyed in the scripts PR.
Test added: none yet; the wave 6 tasks owe them.

### 2026-12-12: the per-scene word budget summed below the floor
What happened: weekly-scripts run 48794407872 left out all four scripts (80 to 129 words, minimum 137) with the per-scene budget in the prompt.
Why it happened (root cause, not symptom): the budget was derived from the target minus maximums (hook cap, a 20-word loop line), not from the floor and real line lengths, and the retry resent the same prompt.
How it was caught: the owner's run log, then arithmetic on the prompt.
Fix: p3g-writer-retry (PR #350): 20 words a scene, and the retry names the rejection.
Follow-up: run 49035646345 still left out two scripts at 134 words; the writer delivers about 80% of the scene budget, so SCENE_WORDS went to 23 (aim 177).
Rule going forward: a length budget is checked against the floor for an answer that follows it exactly, using real queue lengths.
Test added: `tests/script/test_writer_retry.py`.
- 2026-12-13: the plan widened respec candidates to scripts that fail validate, but R12.3 (test_queue_scripts) keeps every queue file valid on main, so the rule could never fire and the validate change would have turned main red. Rule: a validate tightening cleans the queue in the same PR or before it, and a plan checks the queue test before relying on invalid queue files.
- 2026-12-13: a task YAML named the queue files to strip, but a weekly-scripts run had already added two more, so the task could not pass R12.3. Rule: list the failing queue files at launch time, and pause weekly-scripts while a validate tightening is in flight.

## 2026-12-13: a float scene window met centisecond ASS times

A strict `a < t and s < b` overlap made the previous scene's text boxes live in a scene's first frame, which also hid a mutation from its own test. Rule: compare event spans with float windows with at least half a frame of slack, and run each mutation alone before trusting a case.

## 2026-12-13: an FFmpeg expression gate does not stop overflow

`exp(-(t-ti)/D)*between(...)` is NaN long before the knock, because every factor is evaluated and inf times 0 is NaN. The heavy test only used early knocks. Rule: clamp the exponent (or branch with `if()`), and place timed effects late in at least one heavy case.

## 2026-12-15: a locked test's inputs must satisfy the bounds of the helpers it reaches

The heavy decode test fed `decode` a 420 px wide JPEG, but `flux_cf.image_size` rejects sides under `FLUX_IMAGE_SIDE_PX`, so no correct implementation could pass. Rule: when a heavy test skips the monkeypatch, check its input against every constant the wrapped helpers enforce.

## 2026-12-15: a single-file artifact keeps no folders

The key report helper pinned the download at `keys/out/keys/report.md`, a path GitHub never produces: `actions/upload-artifact` roots a one-file artifact at that file's folder, and the paint artifact keeps folders only because it lists two paths. A job written to the helper would have passed CI and never shown the flag in a real PR. Rule: derive a pinned download path from the upload's search paths; one file lands at `<download dir>/<basename>`.

## 2026-12-16: patching out a removed feature for a golden plan

The paint-demo golden plan was generated from the spike with the slide trail's drawing (`trail`) patched out, but `trail_pts` still fed subject boxes and `fits`, so the plan framed cameras around an invisible trail and no correct port could pass. Rule: patch a removed feature at its data source and grep every reader before generating a locked plan.

## 2026-12-17: render checks measured geometry, never meaning

The first toon video passed every check and QA, yet showed a boat while the narration said "a lump of rock", missed the calendar for a year spelled in words and lined up all of a scene's props at once. Every note came from the owner watching it. Rule: a generated video needs a step that looks at rendered frames next to the narration before a human sees it, and a new look or direction is prototyped as a short preview for the owner before it is ported.

## 2026-12-17: a spike mixed two art styles

The first puppet spike drew a flat cartoon character on a realistic AI-painted stage, so the character read as clip art and the owner rejected it at once. A second pass drew the stage in code in the same flat style and was accepted. Rule: before a spike, fix one rendering style for every layer (stage, character, props, text), and take a palette-and-outline check from one still before animating.

## 2026-12-17: told the owner to do what the tool allows

I asked the owner to open a pull request by hand, but `gh pr create` is not on the deny list (only `gh pr merge` and `git push` are). Rule: check the deny list before handing a step to the owner, and do every step the permissions allow.


## 2026-12-25: planned from a stale checkout

A session read the orchestrator handoff and PLAN docs from the main checkout, which lagged `origin/main` by days. It proposed a shot library, director and critic as a new plan, when Phase 3h already planned and partly built exactly that, and it asked the owner to settle a look that was decided on 2026-12-19. Rule: before planning, run `git fetch` and read the handoff and Status from `origin/main` (or a fresh worktree), never from a checkout that was not just updated.

## 2026-12-25: a dependency CVE failed every pull request

`pip-audit` in Gate 1 started reporting a CVE in the pinned `transformers`, so every open PR failed after a 20 minute run, while the Dependabot bump had sat unmerged for almost a month. Rule: when a Gate 1 run fails on `make audit`, bump the pinned version first (Dependabot PR or a branch of our own) and re-run; a version bump of an already approved dependency does not need the owner. Merge security bumps within days, not weeks.

## 2026-12-25: asked the owner for a step the policy allows, again

For the CVE above the orchestrator offered the owner a menu (bump or ignore the CVE) instead of bumping the version, and the owner said it could have done it itself. It repeats the 2026-12-17 lesson. Rule: ask only for what the rules deny or for a real choice between product outcomes: merging, pushing to `main` or `ledger`, force-push, new dependencies, relaxing a security check. Everything else, do and report.

## 2026-12-25: a subagent cannot write outside the session's worktree

An Architect subagent launched from a docs worktree could read but not write in the `p3h-shots-a` worktree, and its attempt to switch there was refused. Rule: switch the session into the target worktree with EnterWorktree `path` first, then launch the subagent; git commands also stay inside the current worktree, so move to a branch with `git checkout` there instead of `git worktree add` elsewhere.

## 2026-12-25: switching worktrees under a running subagent

A subagent follows the session's current worktree at each tool call, so entering another worktree while an Architect or implementer was working made its writes fail ("pinned to worktree X"), and the brief had to be sent again. Rule: do not enter another worktree while a subagent runs; finish or wait for it first. Related: `git worktree add` outside the current worktree is refused, so use `git checkout -b` inside the current one, or launch the implementer with `isolation: worktree`.

## 2026-12-26: a new workflow job against older locked tests

p3h-repaint stopped at once because older locked tests pinned the exact inputs and job set of `weekly_scripts.yml`, and the contracts task had not touched them. Rule: a contracts task that adds a workflow input or job runs every older workflow test against a scratch version of that workflow and widens them in the same PR.

## 2026-12-26: a status function in `if:` drops the default gate

`!cancelled()` turns off GitHub's "needed jobs succeeded" gate, and a timed-out job reports `cancelled`, not `failure`. Tests that looked for text in the condition would have passed a job that ignores a failed validate. Rule: test which jobs run in each mode and after each failed or cancelled job, and compare results with `== 'success'`.

## 2026-12-26: a killed worker hung the process pool on Linux only

The shot renderer returned 8 MB frames through ProcessPoolExecutor's result pipe and killed its workers on an error. On Linux a worker killed in the middle of such a message leaves the pool's reader waiting for the rest, so `shutdown` never returns and the real error is never printed (10 hangs in 15 tries under WSL, 0 in 15 with 100 byte results). The Windows check could not show it, because pipe messages there are whole. Rule: workers hand large results over in files and return a name of at most PIPE_BUF (4096) bytes, and process code is checked on Linux before it counts as checked.
Test added: `tests/visuals/shots/test_render.py::test_pooled_frames_equal_frame_at_and_stay_off_the_result_pipe`.

## 2026-12-26: the key check passed a bird as a pixel grid

The repaint run gave face-on-mars a clean bird for "coarse square pixel block pattern outline", and it passed: the key check judges edges, not content. The same PR replaced a full-body teacher with one cut off at the waist. Rule: look at every picture in an images PR and compare it with its prompt and with the file it replaces before merging; prompts name one solid thing with a clear outline.

## 2026-12-26: `printf '%q'` does not make a file name safe for the log

For a name with a control character bash prints `$'a\n##[add-mask]1'`, so `##[` survives and the Actions runner may act on it. Rule: replace every character outside `[A-Za-z0-9._/-]` (LC_ALL=C) before printing an untrusted name.

## 2026-12-26: FFmpeg checks -max_pixels against the aligned width

FFmpeg rounds the width up to its buffer alignment (at most 64) before it compares, so a cap of exactly w x h refuses a valid 660 px wide JPEG. Rule: round the width up to 64 in the cap; the exact byte count check still holds.

## 2026-12-26: a field the writer stops filling broke a job two steps later

The slim writer leaves `visual.data` empty, which would have crashed the batch report and the key check job after the Gemini calls were spent. Rule: when a producer stops filling a field, run every later job on its new output, not only the tests of the files that change.

## 2026-12-26: a silent cap put a wrong number on screen

A `many` shot clamped its count to 12, so "Thirty-five bronze gears" showed 12, and the critic passed the frame. Rule: a renderer never clamps a value the narration states. Validation refuses what cannot be drawn, and a test counts what is drawn.

## 2026-12-26: the director was never told what validation would refuse

Three of four scripts failed on an unlisted place, a count of 1 and an invented cast id. The prompt did not list the places, the response schema allowed any string and any integer, and the retry carried only the first problem. Rule: put every closed list and range a check uses into the request, and send all problems back at once.

## 2026-12-26: a shot said thirty-five and drew twelve

The `many` shot caps its copies, and the frame critic passed it. The owner saw it at once. Rule: a shot that states a number draws that number or does not state it, and a check covers the drawn count.

## 2026-12-26: a sprite size was assumed, not measured

The detail zoom was set for a sprite of about 900 px. The painted ones measured are 580 to 730 px wide, so a detail still doubled them and showed stair-steps, and a constant alone could not fix it. Rule: when a constant depends on an asset's size, measure the real assets, and look at a painted still before calling a visual fix done.

## 2026-12-26: a rule against repeats fought a rule about numbers

"No kind twice in a row" refused two beats that each state a count, though each stated number must be drawn in full. Rule: check a new rule for shots against the plan level rules on a real script's beats.

## 2026-12-26: a look was built for weeks without the owner's reference

The flat cartoon shot library was planned, built, reviewed and polished before anyone asked which video the owner had in mind. It was a stickman whiteboard in one take, and a 14 s sample settled it in a day. Approving single stills and shots hid the gap, since each was judged on its own. Rule: before contracts for anything visual, ask for the reference, build a short throwaway sample of it, and get a yes on that sample; write the agreed look down (`docs/DESIGN.md`) and check later work against it.

## 2026-12-27: an audio speed fix cut a word in half

To fix narration that sounded like slow motion, only one stretch was sped up, with the boundary taken from a rounded time that fell inside the word "reconstruction". The owner heard the word speed up, then slow down again. The video was handed over without anyone able to hear it. Rule: change narration tempo for the whole track, never for a stretch of it; cut only measured silence (`silencedetect`), never at a time inside a word, and assert it against the word timings; say plainly when audio was not listened to.

## 2026-12-27: task windows sat on a permission prompt for 25 minutes

Both task sessions ran a Bash command outside the launch allowlist and waited with nobody to answer; nothing reported it. Rule: the launch brief lists the commands that run unprompted, and a check-in treats a transcript idle for 15 minutes as a prompt.

## 2026-12-27: a new task failed the scope check because its YAML was not on main

The Architect's contract fix was on a `task/<id>` branch whose YAML existed only on that branch, and the scope check reads task files from the base. Rule: a task created in its own branch uses a `plan/` branch name.
An Architect window pushed its branch and opened the PR although its brief said not to push (2026-12-27, p3i-library-contracts). Rule: a brief is not a control; check `gh pr list` and the branch head after every task window.

## 2026-12-27: a chat orchestrator ran to 85% context

The rotation guard ignores sessions without LOOM_ROLE or LOOM_TASK, so a background chat session was never
rotated, and whole review files and diffs were printed into it. Rule: such a session measures its own
context from the transcript at each close-out, rotates at 50%, and caps command output.

## 2026-12-27: a question from the owner was left unanswered

"Do we need background music?" arrived in the middle of other work and no reply ever answered it; the owner
later thought it had been agreed. Rule: a message that arrives mid-task is answered by name in the next reply.

## 2026-12-27: a rule tuned on one example failed on the next

The music's reveal cue was guessed from pause lengths, matched one voice track and picked wrong lines on the
next two tries. Rule: check a new rule against a second input before calling it dynamic, and prefer a mark
written by whoever knows the answer (here the script writer) over a guess from timing.

## 2026-12-27: review scripts were run without checking their output

A frame script with a wrong call made no images, and the visual review was sent anyway. Rule: chain the
review to the render with `&&` and look for the files before paying for a review.

## 2026-12-27: a decision was written into some docs and reported as done

The voice and music decisions went into three docs. The design guide still called the old voice unchanged,
and the requirements, architecture and status said nothing until the owner asked. Rule: in the turn an owner
decides something, grep every source-of-truth doc (PLAN, PRD, spec, architecture, docs/DESIGN, CLAUDE) for the
old value and the topic, update each one that is now wrong or silent, and report the list without being asked.

## 2026-12-27: the owner was sent to the wrong window

A window was named from a list of titles without checking which process it was, and the name given was the
old chat itself. Rule: identify a window by its process and transcript before telling the owner to use or close it.

## 2026-12-28: settled decisions were reported as if still open

The orchestrator wrote that two published scripts "must be marked published" and that the Gemini voice was
"unplanned", without saying that the owner had already posted both videos and chosen the voice and speed. The
owner read it as a session with no context. Rule: in every report, name what is already decided or done first,
then say exactly which piece of code or record is still missing.

## 2026-12-28: a hand-made video shipped without the globe

The Blood Falls preview named East Antarctica and showed no globe, although "a place is a globe that turns and
zooms" is a rule in docs/DESIGN.md. The frames were checked for the faults seen in earlier rounds, not against
the rule list. Rule: before showing a video, go through every section of docs/DESIGN.md (globe for each place,
calendar for each date, counts, channel name, nothing over the caption, loop) and mark each one against the
narration.
The wider rule (owner, same day): a look rule that only lives in a document or a note gets missed. Every rule
that can be checked from data must fail the run in code (task p3i-shown-rule covers places, dates and counts),
because the owner does not review each video to find these.

## 2026-12-28: an API plan was launched in a window that cannot read the web

p3i-tiktok-plan had to check TikTok's current docs (rule of 2026-11-15), but its window had no fetch or search
tool, and neither `curl` nor the Chrome tools were in the launch allowlist, so every TikTok fact in the plan is
from memory and marked unchecked. Rule: a task that must read external docs is launched with a web tool
allowed; if it was not, a separate docs task launched with one checks them before any contract is written
(here p3i-tiktok-facts).

## 2026-12-28: the orchestrator ran to three quarters of its context before rotating

The session was started by hand, so the context guard did not watch it, and it built a video (many images and
renders) without ever measuring itself. The owner saw 76%. Rule: rotate at 50%: measure from the transcript
after every delivery and before launching anything, keep hand-made video work out of the orchestrator
session, and start the orchestrator with `open_task_window.ps1 -Task orchestrator` so the guard watches it.

## 2026-12-28: a State block replace deleted most of the orchestrator handoff

The State block was replaced by matching the text `## State`, which first occurs inside backticks in the
intro sentence, not at the real heading. Role, How to run a task and Token rules were deleted (PR #481,
caught before merge; CI was not the check that would catch it). Rule: match headings at line start
(`^## State`), and read the diff stat before committing: a State update that removes dozens of lines is wrong.

## 2026-12-28: a map was drawn the unfamiliar way round

The Blood Falls globe showed East Antarctica on the left, with a ruled straight border, because the view was
turned to put the place in the middle. The owner read it as the wrong half. Rule: a map keeps its usual
orientation (south polar maps have 0 degrees at the top, so East is on the right), and a region's border follows
its real line, never a ruler.

## 2026-12-28: a character with no glyph vanished from hand lettering

The board letters only what its glyph table holds, so the "=" in the Face on Mars video was dropped without any error and the video was uploaded that way. Rule: lettering fails on a character with no glyph instead of skipping it, and the port of the renderer keeps that check.

## 2026-12-28: a video was uploaded before the owner saw it

Face on Mars went to YouTube (Private) and TikTok (draft) straight after the automated checks. Rule: the owner watches every video and says yes before any upload.

## 2026-12-28: a narration was voiced without checking its length

The Mechanical Turk script has about 128 words, and Gemini at 1.25x speaks close to 2.7 words a second, so the first take ran 50 s against a 62 s floor and cost a second voice call. Rule: check the word count against about 170 words before asking for a voice.

## 2026-12-28: the first frame gave the mystery away and the last line sounded cut off

The Perytons video opened on a microwave with "Deep space signals were coming from lunch", and ended on the open clause "explaining at last why,". The owner rejected both. Rule: the hook and the first frame never name or show the answer, and the last line is a complete sentence that leads back into the hook.

## 2026-12-28: a source fact was wrong and the Wikipedia check was circular

`sources/perytons.yaml` dates the first peryton to 2001, but the paper counts 46 since 1998, 16 of them on 23 June 1998. Wikipedia repeats the 2001 line, so matching it proved nothing. Rule: check a date or count against the primary paper, not the page the source file was taken from.

## 2026-12-28: a complete last sentence still did not loop

The fix for the cut-off ending was a closing statement, with a 2 s music fade-out and 0.7 s of silence, so the Perytons video stopped instead of looping. Rule: the last line is a complete sentence that runs into the hook ("And it all began like this."), with no fade or dead air at the join, and the join is checked by playing the video twice in a row.

## 2026-12-29: the reveal chord fired on the setup, not on the answer

`signature.py` takes the first long pause after the last question as the reveal, so on four videos the chord rang on a teaser line, up to 19 s before the answer. Rule: the reveal is the phrase that gives the answer. Until the writer marks it, choose it by hand and check it against the script; the port takes the reveal from the script, never from pause length.

## 2026-12-28: a backlog line asked for a test that already existed

A duplicate of `test_queue_scripts.py` was written. Rule: grep the tests for the behaviour before writing a test a backlog line asks for.

## 2026-12-29: the same text voiced twice differed by 10 s

blood-falls ran 57.8 s one day and 68.2 s the next, up to 18% apart. Rule: measure the wav after voicing; never trust a predicted length.

## 2026-12-29: two reviews "ran" and wrote nothing

The shell had been left in `.harness/reviews`, the relative script paths failed, and the trailing `wait` still returned 0. Rule: start every background command with an absolute `cd`, and check that its output files exist.

## 2026-12-29: a silent voice track broke the two-pass loudnorm

The heavy render test is the first to feed silence, and pass 2 refuses `measured_I=-inf`. Rule: code that uses a measured value checks it is finite, and contracts that write silent audio get one real FFmpeg run.

## 2026-12-29: the orchestrator ran to 82% of its context

It assumed a 1M window and read 290k tokens as safe; the window was 400k. Rule: rotate the orchestrator at 200k tokens, and never assume a window size that `/context` has not shown.

## 2026-12-30: green scenery test, green-wall frame

The locked scenery test asks for sky at the top of each free box, yet the camera's resting view in antikythera beat 12 showed no sky at all. Rule: a rule about what the viewer sees is checked on the resting view, not on a fixed point of the set.

## 2026-12-31: a photo beat was timed to its narration line, not to how long it takes to see

The first Sailing Stones render put a real photo on the easel for the 2 s line "Here is a real one, with its track": the camera zoomed in, the photo filled in coarse 8 px tiles, and the camera left 2.5 s later. The owner preferred the version with no photo and no zooms. Version 2 held the camera on the easel for about 4 s, used a larger picture with 5 px tiles and eased the zooms from up to 2.2x to about 1.9x, and the owner liked it much better. Rule: a beat that shows evidence is timed by how long it takes to read, not by the narration line, and a new look rule is judged on a render beside the old look before it goes into DESIGN.md as final (rule and numbers added to DESIGN.md, PRD R25.10 and the backlog the same day).

## 2026-12-31: a render launched with `&` inside a background command was reported finished at once

The completion notice for the Sailing Stones render fired after a second while the render ran for 19 more minutes. Rule: run the render in the foreground of the background command, and before reading the result check that the file exists, that `ffprobe` gives the expected duration, and that the log has no error.

## 2026-12-31: green sky test, flat green frame (land set)

The land set's sky test sampled the free top plus the box edge, a point above the frame at zoom 1.55, and passed while the resting view was flat green. Rule: test what the resting view shows, not one fixed point of the set. (p3i-look-land)

## 2026-12-31: a critic frame misses what happens after done

A critic frame taken at a thing's done misses anything the thing does after done: a place's zoom ran past the critic's frame, so Greece was 19 px there. Rule: finish the motion a beat is about (a place's zoom) inside its reveal. (p3i-look-land)

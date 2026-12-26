# Handoff: p3h-workflow-a-tests (Architect, tests and contracts before p3h-workflow-a)

## Goal
Write the locked tests p3h-workflow-a was owed (PR #413 security review, p3h-render-rulings.md item 10), bind
artifacts to their ids, and leave YAMLs an implementer can build from without asking.

## Status
partial: stopped at the usage limit, committed as WIP, not pushed. All files are written. What is unproven is
listed under Known risks.

## What changed (and why)
- `tests/test_weekly_shots.py` (new, p3h-workflow-a's): the shell contract of the shot jobs; its docstring is the
  spec. `tests/weekly_chain.py` runs direct to open-pr with fresh clones and the pinned actions' artifact rules;
  `tests/weekly_fake_python.py` stands in for the pipeline commands and logs what is wrong with each call.
- `tests/workflow_rules.py`: `downloaded` finds what a download step fetches, by name or by id. The hardening,
  images, keys and modes tests use it, so they accept both.
- `tests/test_weekly_modes.py`: once `critic` exists, every download is by id, only after its producer
  succeeded, every upload fails when empty, no continue-on-error; lost final frames do not stop the PR.
- `tests/test_weekly_hardening.py`: `run_job` gives open-pr a stand-in weekly-final once critic-final exists.
- `tests/script/test_shots_job.py`: quota stops, one failure loses one script, call caps, only `shots` changes in
  a file, inert report. Its two workflow tests moved to `test_weekly_shots.py` and `test_weekly_modes.py`.
- `pipeline/script/shots_job.py`: docstrings only, for the same rules.
- YAMLs: 15 rewritten (workflow only); new `15a` (this task, now in `depends_on`) and `15b` p3h-shots-job
  (`shots_job.py`). `workflow.md`: the wave 7 row.

## Decisions made
1. Split: p3h-shots-job (Python) and p3h-workflow-a (YAML) share no path; both at once is too big a session.
2. Binding: artifact ids, not a sha256 manifest. At the pinned commits upload-artifact puts out `artifact-id`, its
   README says an overwrite gets a new id and the old artifact is gone, and download-artifact fails on an id it
   cannot find. An empty id downloads every artifact of the run, hence the producer-succeeded rule. It covers all
   downloads, in repaint mode too, from p3h-workflow-a on; p3h-repaint's code passes unchanged until then.
3. P2-4: open-pr takes a script from weekly-final only if the shared copy step brought it in (shots mode: main has
   it), it had no shots, and nothing but `shots` differs.
4. Dropped scripts are removed after the paintings step; before it, their sprites would fail the whole PR.
5. Quota: the calls stop, what was directed or judged stays, the rest are left out and named.
6. A script rejected twice is left out and named with its first failed beat and the reason.
7. No script left: the job prints the report and exits 1. A red run mails the owner; a green one would not.
8. Report: one line a script, model text in inline code, printable ASCII, capped. open-pr appends it as it is; a
   missing or linked report fails the job.
9. Frames jobs: at most 15 minutes, queue check first, FFmpeg from apt, repo root, empty output folder.
10. shots mode reads no artifact but weekly-final, commits scripts only, branch `scripts/shots-<day>-<run id>`.
11. The sprite decode cap belongs to p3h-shots-polish; not here, and not in `depends_on` (no test needs it).

## Tried and abandoned
- A sprite decode cap test here: removed when p3h-shots-polish took it.
- "Both replaced under new ids" as the only poisoned-baseline case: a workflow that fetched weekly-scripts by name
  passed it, because the replaced weekly-final failed first. Now weekly-final changes under its own id.

## Known risks
Unproven, since the last edit was to the ids of `test_a_replaced_script_artifact_stops_the_run`:
- that the good sketch passes the two changed cases, and that the `download-by-name` variant now fails there (it is
  already caught by `test_weekly_modes.py::test_acceptance`);
- the `shots-truthy` variant (the shots rule on for any non-empty value): no result was seen.
Also open:
- The chain models neither upload patterns nor GitHub itself; the first real run is the first full proof.
- `tests/test_weekly_shots.py` adds about 2 minutes to CI.
- shots mode picks every script on main with a cast and no shots, at most 4 a run, published ones included.
- The final advisor check on the finished work was not made.

## Next step
Run `tests/test_weekly_shots.py` on a good sketch and the two variants above, rerun the full suite, then set this to
done, open the PR after #413, and add p3h-workflow-a-tests to `.harness/status.yaml` at close-out.

## Docs
- docs/threat-model.md (p3h-cso): P2-4 with the final comparison; artifact ids close the p3h-repaint residual.
- docs/runbook.md (p3h-workflow-a close-out): the `shots` dispatch; a red weekly run can mean no script passed.
- lessons.md (close-out): when a test replaces two artifacts, check that each binding fails it alone.

## Evidence
Before that last edit:
- `ruff check .`, `mypy --strict pipeline/` (58 files) and `tests/docs_check.py` clean. Windows, full suite: 3177
  passed, 435 skipped (heavy, unbuilt tasks, Linux shell tests). `.harness/tests`: 90 passed.
- WSL, uncommitted sketches, shell tests included. Nine always-run workflow test files on today's workflow: 211
  passed, 94 skipped (the 94 are test_weekly_shots.py, inactive). The same on p3h-repaint's workflow with
  test_weekly_repaint.py: 259 passed. On the finished sketch with both task files: 353 passed, 0 skipped.
- Bad variants of the finished sketch: 43 written, 42 seen to fail; the other is `shots-truthy`.
- `test_shots_job.py`: 16 passed on a scratch implementation; 8 bad variants of it each fail a test.
After it: ruff only. No FFmpeg, Gemini or Cloudflare call and no dispatch was made.

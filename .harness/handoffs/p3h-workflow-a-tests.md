# Handoff: p3h-workflow-a-tests (Architect, tests and contracts before p3h-workflow-a)

## Goal
Write the locked tests p3h-workflow-a was owed (PR #413 security review, p3h-render-rulings.md item 10), bind
artifacts to their ids, and leave YAMLs an implementer can build from without asking.

## Status
done. Tests, docstrings, YAMLs and this file; no pipeline code and no workflow change. Not pushed.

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
  a file, inert report, the command line (`main` and `python -m`). Its two workflow tests moved to `test_weekly_shots.py` and `test_weekly_modes.py`.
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
11. Key-check flags no longer reject a script before direct, as YAML 15 used to say. `toon.load_sprites` raises on
    any cast sprite that fails its key check, so `frames` drops that script; the preflight's dry build judges
    toon scenes, which a script with shots ignores. The cost is one director call.
12. The sprite decode cap belongs to p3h-shots-polish; not here, and not in `depends_on` (no test needs it).

Security review round 1 (PR #421), all findings confirmed and taken:
13. A producer that decodes images can set its own job outputs and still end green, so "it succeeded" does not make
    its id real. Every job with a download first checks each id it uses: digits only, the whole value. The action
    splits an id on commas and an empty one means every artifact.
14. The id of another artifact needs no rule: a hostile job could have uploaded those bytes itself, into the same
    folder. With key-check that costs the key report, with frames every script, with frames-final the redone ones.
    If frames-final names weekly-frames the redone script is judged on its old pictures, no worse than forged ones.
15. The runner reads `##[command]` anywhere in a log line, so the report and shots_job's error line never hold "##[".
    The tests use "####[" too, which a single removal turns back into "##[".
16. File names from an artifact are printed with every character outside [A-Za-z0-9._/-] replaced, in the copy,
    paintings and weekly-final steps. Not `printf '%q'`: with a control character in the name bash leaves "##[" as
    it is. The paintings step on main uses %q in repaint mode; p3h-workflow-a replaces it.
17. A script in weekly-final must have `shots`, an object: without it nothing judged it.
18. critic() treats a link, a non-file, a file over the size cap and any OSError as missing frames.
19. Committing the validated copy plus only `.shots`: left to the implementer. The comparison already makes the two
    the same JSON, and jq would rewrite the owner's file. The tests compare JSON, so both pass.

## Tried and abandoned
- A sprite decode cap test here: removed when p3h-shots-polish took it.
- "Both replaced under new ids" as the only poisoned-baseline case: a workflow that fetched weekly-scripts by name
  passed it, because the replaced weekly-final failed first. Now weekly-final changes under its own id.

## Known risks
- The chain models neither upload patterns nor GitHub itself; the first real run is the first full proof.
- `tests/test_weekly_shots.py` adds about 2 minutes to CI.
- `python -m pipeline.visuals.shots` and the preflight also print untrusted text and do not strip "##[" (outside
  this task). A masked digit there blanks that job's id output, which the id check turns into a stopped run.
- shots mode picks every script on main with a cast and no shots, at most 4 a run, published ones included.

## Next step
Open the PR. At close-out add p3h-workflow-a-tests to `.harness/status.yaml`; then p3h-shots-job, then
p3h-workflow-a (p3h-render and p3h-repaint are on main; `status.yaml` does not list them yet).

## Docs
- docs/threat-model.md (p3h-cso): P2-4 with the final comparison; artifact ids close the p3h-repaint residual.
- docs/runbook.md (p3h-workflow-a close-out): the `shots` dispatch; a red weekly run can mean no script passed.
- lessons.md (close-out): when a test replaces two artifacts, check that each binding fails it alone.

## Evidence
- `ruff check .`, `mypy --strict pipeline/` (59 files) and `tests/docs_check.py` clean, origin/main merged in.
- Windows, full suite before the last small test changes (file names, "####[", late downloads): 3222 passed, 454
  skipped (heavy, unbuilt tasks, Linux shell tests). After them test_weekly_modes.py: 57 passed.
  `.harness/tests`: 90 passed.
- WSL on the final files, uncommitted sketches, shell tests included. The nine always-run workflow test files and
  test_weekly_repaint.py on p3h-repaint's workflow: 263 passed, and test_weekly_shots.py's 131 skipped (inactive).
  On the finished sketch: the same 263 passed, and test_weekly_shots.py 131 passed, 0 skipped.
- 61 bad variants of the finished sketch each fail at least one test: the 43 of round 0 and 18 for round 1 (id check
  missing per job, late, by grep, empty only, always on, hidden or run past; no or null shots; file names raw in
  three steps or through %q). The last 5 and the raw names ran on the final files, the rest just before.
- `test_shots_job.py`: 24 passed on a scratch implementation; 7 new bad variants of it each fail a test. The 12
  variants of round 0 were caught then and not run again.
- No heavy test, FFmpeg, Gemini or Cloudflare call and no dispatch was made.

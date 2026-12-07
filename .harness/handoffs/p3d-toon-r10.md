# Handoff: p3d-toon-r10 (Architect)

## Goal
Toon spike round 10. Bring back real camera motion (detail zooms around 1.4 or more, follow and pull-out moves) without giving up round 9's rules: no subject or trail cut by the frame edge, and nothing over the headline, captions, counter or calendar. Shared-renderer rules for both specs (sample-65s and paint-demo), no Flux calls.

Folded in from the orchestrator's frame check of round 9 CI run 47847569925:
1. The ocean highlight (B scene 1, about 9.4 to 10.6 s) shows as concentric bands, and at full zoom the cap fills the globe window with no coastline in view.
2. PA 6 (52 to 70 s) has almost no camera move for 18 s.

## Status
Done locally, awaiting the owner's push. Branch `spike/p3d-toon-r10`, made from `origin/spike/p3d-toon` (8737d70, round 9).

Push (a fast-forward of `spike/p3d-toon`, on a Flux day, never Wednesday or Saturday):

`git push origin spike/p3d-toon-r10:spike/p3d-toon`

Commits:
- 66bbe21: zoom, calendar and ocean changes, with their tests
- a8a764b: `frames.py` (real libass preview frames, owner-approved local FFmpeg); ocean blur widened after a real frame
- the final commit records `freeze.sha` = a8a764b with this handoff

Flux cost: none expected. No cast prompt and no spec changed.

## What changed (and why)
All code changes are in `spike/toon/`: render.py, globe.py and test_overlays.py.

**Why round 9's zooms collapsed.** Three causes, found with a per-shot diagnostic:
1. The detail camera aimed at the instance's centre and ignored its own trail, so at any zoom over about 1.05 the target's own trail (PA 2, PA 6) or the next rock of its row (PA 1, PA 4) was cut. Letting others be "wholly out" could not help: the parts being cut belonged to the subject. That is why round 9's try gained nothing.
2. `pull_back` eased both zoom and centre toward home, so it slid an off-centre subject further out.
3. In every scene with two or more members, `framed(..., capped=True)` held the zoomed subject to SUBJECT_MAX_H x SUBJECT_MAX_W. Round 8 laid the subjects out at those caps, so B 1, 4 and 5 and PA 4's camera got zoom 1.00 before any check ran.

**The camera now (one rule for every shot):**
- `subject_box`: the target instance's silhouette plus its trail, in world px.
- `settle` tries the shot at DETAIL_Z (FOLLOW_Z for a follow) and steps down by `ZOOM_STEP` (0.9) until `Scene.leave_out` accepts it; home if nothing does.
  - detail: one fixed camera on the union of the subject's boxes over the whole shot, zoom capped so that box fits the safe width (X_RANGE) and the subject zone (`fit_z`, `aimed`);
  - follow: fixed zoom, centre damped as before, then shifted so the subject's box stays inside X_RANGE;
  - pull_out: starts on the subject and eases home while it moves, as before.
- `Scene.leave_out`: the subject must be whole and clear (`Scene.fits`, the old `clear` split per instance) in every frame. Any other instance the frame would cut, or put behind the headline, counter, THEORY or captions, is left out for the whole shot (`Inst.off`, read by `state`), so nothing pops mid-shot. Never left out:
  - a member cued inside the shot;
  - a ghost, unless the subject is one too (THEORY must stay on);
  - anything in a pull_out, since it ends wide where everything must show.
- `pull_back` stays as a per-frame safety net (no-op on a settled camera; it still runs after the crack shake).
- `shots_for` no longer plans an auto detail on a member not shown yet (CI_GONE B 3: the whale before it appears).
- The SUBJECT_MAX caps still bind the layout, not the camera. `framed`, `focus_point`, `FRAME_FILL`, `TRAIL_LEAD` and `Scene.capped` are gone.

**Calendar:** it now leaves at the cut to a close-up, as it already did at the globe and the counter. With the ship detail back at 1.15, B 1's 1997 had no free room (REAL_ASPECT case) and was skipped.

**Ocean highlight (folded item 1):**
- 10 nested caps (`globe.MARINE_RINGS`) instead of 3. Each adds about 0.1 opacity (`MARINE_ALPHA` E6), about 0.64 in the middle, as before.
- Each cap is blurred by `MARINE_SOFT` (2.5) times the on-screen gap to the next (`marine_blur`, from the zoomed radius). At 1.2 gaps a real libass frame still showed faint steps; at 2.5 it reads as one glow. `MARINE_BLUR` and `MARINE_FADE` are gone.
- An ocean zooms only until the view reaches `SHORE_DEG` (12) degrees past its cap, floor `MARINE_MIN_ZOOM` 1.3. The South Pacific now zooms about 1.35 (was 1.81), so Antarctica's coast and New Zealand stay inside the window.

**Preview frames:** `spike/toon/frames.py` renders single frames through FFmpeg and libass, with no voice: dry word timings, the CI-keyed sprites, and the subtitles shifted to the frame's time (`setpts`). Usage: `python -m spike.toon.frames TAG KEYED_DIR OUT_DIR T [T ...]`. It prints each frame's zoom and shot kind. The orchestrator asked for it after the owner's spike-only FFmpeg exception.

**Tests** (`test_overlays.py`, 108 cases, was 98):
- New: `test_detail_shots_zoom_in_on_a_whole_subject` (acceptance). Every detail shot holds at least 1.35 zoom in every frame (the minimum over the shot), and its subject is shown in every frame. The one lower floor is geometry, computed per shot, not a list of names: a subject that with its trail already fills the safe width or the subject zone at home must reach the zoom that fills it. Grid scenes are skipped by `sc.grid` (the grid stays on its home camera by design).
- New: `test_subjects_show_or_hide_only_at_cuts`: no instance changes between shown and hidden mid-shot, except at its own `hidden_until` or `gone_at`. This guards the leave-out against making the safe-frame tests pass vacuously.
- New: `test_ocean_highlight_has_no_visible_steps` and `test_ocean_zoom_keeps_a_coast_in_view`.
- Changed: `test_group_subjects_are_capped_and_side_by_side`. The camera half asserted that a zoomed group member stays under SUBJECT_MAX. It now asserts it fits the safe width and the subject zone (see Decisions).
- Unchanged and passing: round 9's strict safe-frame test and check (`in_safe_x`), the headline, caption, counter, THEORY, globe and calendar checks.

## Decisions made
- **Leave out, not "wholly out is fine".** Round 9's safe-frame rule stays strict. A close-up leaves out, for its whole shot, any other instance the frame would cut. This is the brief's second approach. It gains far more than relaxing `in_safe_x`, which could not fix cause 1, and it keeps the camera monotone.
- **The SUBJECT_MAX caps no longer bind the camera.** Round 7's owner note was about the wide layout (the hydrophone dominating, stacked under the ship). Round 8 also applied the caps to close-ups, which held every group member at zoom 1.0. The owner now asks for real close-ups, so the caps bind the layout only. Owner to confirm: in B 1 and 4 the hydrophone close-up is about 1.55 to 1.6.
- **Pull-outs leave nothing out.** They end wide, so anything left out would be missing from a wide frame until the next cut. They therefore only zoom as far as keeps everything whole, which for rows is about 1.0 (see Known risks).
- **The detail floor is geometric.** 1.35, or the zoom at which the subject with its trail fills the safe width or the subject zone, whichever is lower.
- **Ocean zoom is lower (1.35, was 1.81)** so a coast shows. It still passes the 1.3 times zoom tests.
- **Commit trailer:** the commits use `Co-Authored-By: Claude Sonnet 5.5` as the task asked; this session's system attribution named Opus 5.5.

## Tried and abandoned
- Leaving no ghost out in any shot: B 3 (all four members are theory ghosts) stayed at 1.00. Changed to "a ghost may be left out when the subject is a ghost too", so THEORY never drops.

## Known risks
- **Max zoom per shot, dry run, round 9 (8737d70) then round 10.** Wide and globe shots are unchanged at 1.0.

  | Shot | Round 9 | Round 10 | Note |
  |---|---|---|---|
  | PA 1 detail rock (4.6 s) | 1.06 | 2.40 | |
  | PA 1 detail rock (11.0 s) | 1.04 | 2.28 | |
  | PA 1 pull_out | 1.04 | 1.00 | row of rocks, nothing left out in a pull-out |
  | PA 2 follow | 1.39 | 1.33 | |
  | PA 2 detail (18.3 s) | 1.07 | 1.08 | geometric: rock plus its long trail over the shot fill the safe width |
  | PA 2 detail (20.2 s) | 1.05 | 1.08 | same |
  | PA 2 pull_out | 1.05 | 1.07 | |
  | PA 4 detail camera | 1.00 | 2.26 | |
  | PA 4 detail rock | 1.03 | 2.40 | |
  | PA 5 follow | 1.22 | 1.60 | |
  | PA 6 follow (54.6 s) | 1.39 | 1.60 | |
  | PA 6 detail (57.5 s) | 1.08 | 2.40 | |
  | PA 6 pull_out (60.5 s) | 1.08 | 1.11 | |
  | PA 6 detail (62.6 s) | 1.07 | 2.12 | |
  | PA 6 pull_out (65.5 s) | 1.06 | 1.03 | |
  | PA 6 follow (68.5 s) | 1.15 | 1.60 | |
  | PA 6 detail (71.5 s) | 1.05 | 1.68 | |
  | B 1 detail ship (x2) | 1.00 | 1.15 | geometric: the ship is 765 of 900 safe px wide |
  | B 1 detail hydrophone | 1.00 | 1.55 | |
  | B 2 detail hydrophone | 1.14 | 1.99 | |
  | B 2 pull_out | 1.13 | 1.00 | nothing left out in a pull-out |
  | B 2 follow | 1.11 | 1.60 | |
  | B 3 follow whale | 1.11 | 1.60 | |
  | B 3 detail squid | 1.03 | 1.94 | |
  | B 4 detail ship | 1.00 | 1.12 | geometric, as B 1 |
  | B 4 detail hydrophone | 1.00 | 1.60 | |
  | B 5 detail ship | 1.00 | 1.13 | geometric, as B 1 |
  | B 5 follow hydrophone | 1.00 | 1.60 | |
  | B 6 detail iceberg | 1.05 | 1.04 | geometric: the iceberg fills the safe width |
  | B 7 (grid) | 1.00 | 1.00 | the grid stays home by design |

  PA 6, the orchestrator's main static case, now cuts between 1.6 follows and 1.7 to 2.4 details.
- **Left-out subjects are seen as missing.** In a close-up, the next rock of a row, or the ship over the hydrophone, is not drawn for that shot. With nothing afloat, B's ripples fall back to their 3 spots. Check this in the CI frames:
  - PA 1 4.6 to 7.6 s;
  - PA 6 57.5 to 60.5 s;
  - B 1 10.9 to 11.8 s (ship gone over the hydrophone);
  - B 2 13.9 to 15.5 s.
- **Pull-outs on rows barely move** (PA 1 and B 2, 1.0). A pull-out that starts tight needs either neighbours crossing the frame edge mid-move or missing neighbours in the wide end. Both break a current rule, so this is an owner decision.
- **PA 2's details stay about 1.08.** The rock's trail over the shot spans most of the safe width. A shorter detail, or framing only the recent trail, would need the "no trail cut" rule relaxed.
- **Blur cost:** ten blurred caps per globe frame, blur up to about 70 px at full zoom. A single local frame renders in about a second, but the CI render time of the 3.4 s globe is unmeasured.
- **Faint contouring** is still just visible in the full-resolution crop at full zoom, likely 8-bit alpha steps. It is far weaker than the round 9 bands.
- **The ice sheet's edge at zoom 2.4 (PA 6):** the ice top line rises above the headline, and its left edge shows as a beige strip at x under 30 (frames 58.0 and 59.5). Lines are cut at the headline and nothing is cut by the frame. This was not changed this round.
- **Calendar holds can be shorter**, ending at the next close-up cut. B 1's 1997 lands about 2.8 s and leaves at 4.2 s in the dry timings, about 1.4 s instead of 2.2.

## Next step
1. The owner pushes (see Status) on a Flux day.
2. In the CI mp4s, at 30 fps, check:
   - PA 6, 52 to 74 s: real camera moves; both rocks whole or left out, never cut;
   - the left-out shots listed in Known risks: does a missing neighbour read as a defect?
   - B 1 globe, 9.4 to 10.6 s and the last globe frame: a smooth glow with no bands, a coast in view;
   - B 1 1997 calendar: shown, and gone by the 4.2 s ship close-up.
3. Owner decisions:
   - close-ups above the SUBJECT_MAX caps (Decisions);
   - pull-outs on rows (Known risks);
   - round 8's open item on sample scene 5's accent flags.

## Docs
- Owed at close-out:
  - CLAUDE.md Status and `orchestrator.md` (round 10 built, push pending);
  - lessons.md, one new entry. Round 9 called "wholly out" a dead end without finding why. The causes were the subject's own trail, the camera's centre easing home, and a layout cap reused as a camera cap. Rule: when a constraint costs a feature, diagnose the binding constraint per case before trading the feature away. Test added: `test_detail_shots_zoom_in_on_a_whole_subject`.
  - lessons.md: the round 9 ocean entry gets "round 10: ten caps blurred across their gaps; ocean zoom stops with a coast in view; `test_ocean_highlight_has_no_visible_steps`, `test_ocean_zoom_keeps_a_coast_in_view`".
- None else.

## Evidence
- Tests written first, run on 8737d70 code before any change:
  - `test_detail_shots_zoom_in_on_a_whole_subject`: 4 of 4 failed, for example "paint-demo scene 1 detail 4.62s: rock zoom 1.05, floor 1.35", "scene 4 detail 34.02s: camera zoom 1.00, floor 1.35", "sample-65s scene 1 detail 4.20s: ship zoom 1.00, floor 1.15", "scene 3 detail 25.20s: squid zoom 1.00, floor 1.35";
  - `test_subjects_show_or_hide_only_at_cuts`: passed (a guard, no hiding existed);
  - `test_ocean_highlight_has_no_visible_steps`: failed, "a step of 0.35 opacity at frame 262";
  - `test_ocean_zoom_keeps_a_coast_in_view`: failed, "no coast in the window at 9.40s".
- During the work, the full suite caught the SUBJECT_MAX camera assertion (ship 1.15, squid 1.94) and the skipped B 1 1997 calendar (REAL_ASPECT); both are handled above.
- `pytest -q spike/toon/test_overlays.py`: 108 passed, 185 s.
- `ruff check` and `ruff format --check` on render.py, globe.py and test_overlays.py: clean.
- Dry run `python -m spike.toon.render out/dry-r10 --dry`:
  - before the freeze commit, PA and B pass every check (coverage 13 scenes) and only the freeze diff fails;
  - after the freeze commit: see the final commit; exit 0 with freeze ok.
- Zoom table from a scratch diagnostic over the built scenes (glyph sprites, dry timings). With the CI-keyed sprites, `frames.py` printed the same zoom for every shot sampled.
- **Real libass frames** (`spike.toon.frames`, keyed sprites from the round 9 artifact, dry times). Frames and contact sheets are in `C:/Users/Sabin/Claude Projects/Automated Video Uploader/.claude/worktrees/agent-a7c6c1f79c1dba015/out/`: `frames-r10/` (PA and B), `frames-r10b/` (ocean after the blur change), `sheet_pa1.png`, `sheet_pa6.png`, `sheet_b.png`, `sheet_globe.png`, `globe_crop.png` (before), `globe_crop2.png` (after). The `out/` folder is gitignored, so these are local only. What I saw:
  - PA 1 detail (6.0, 11.2 s, 2.4 and 2.28): one big rock with its trail stub. The ridge and the other rocks are left out. Nothing is cut, and the headline and caption are clear.
  - PA 1 pull_out (12.4 s, 1.0): the ridge outline and three rocks, wide.
  - PA 2 follow (15.0 s, 1.33) and details (19.0, 21.5 s, 1.08): the rock is large with its trail, clear of "100 m".
  - PA 4 detail camera (35.0 s, 2.26): the camera box fills the zone. Detail rock (41.5 s, 2.4): one rock on the ice.
  - PA 5 follow (52.8 s, 1.6): three rows of rocks with trails, all inside the frame, under the label.
  - PA 6, 55 to 73.5 s: the camera cuts between 1.6 follows on one rock, 2.4 and 2.12 close-ups (the second rock left out), 1.11 and 1.03 two-rock pull-outs, and a 1.68 detail. No rock is cut, and "224 m" and its label stay clear. It no longer reads as static.
  - B 1 ship details (5.5, 10.5 s, 1.15): the ship nearly fills the safe width, whole. Hydrophone detail (11.3 s, 1.55): a big hydrophone, ship left out, waterline under the headline.
  - B 2 detail (14.5 s, 1.99), pull_out (16.5 s, 1.0, ship and both hydrophones), follow (18.5 s, 1.6): clear of the number and its label.
  - B 3 follow whale (24.5 s, 1.6) and squid detail (26.0 s, 1.94): ghosts, THEORY stays on.
  - B 4 (32.5 s 1.12, 33.8 s 1.6), B 5 (37.0 s 1.13, 38.8 s 1.6), B 6 iceberg (47.2 s, 1.04): whole, clear.
  - B 1 1997 calendar at 3.0 s: beside the ship, clear.
  - Ocean (B globe, dry 8.0 to 10.0 s, the CI 9.4 to 10.6 s window): a soft glow. At 1.2 gaps of blur, faint rings still showed at full resolution, so it changed to 2.5; after that it reads as one glow. At full zoom New Zealand and the Antarctic coast are inside the window.
- **Still unseen:**
  - motion between frames: whether a left-out neighbour reads as a pop at the cut, and the follow damping;
  - the calendar flip;
  - CI timings (dry times differ);
  - sample scene 7 (grid) and the coverage scenes;
  - the ripple fallback with the ship left out in motion. The 11.3 s still shows faint ripple spots on the surface line, as designed.
- Torch was not installed, and Flux was not called. FFmpeg was used only for the frames above.

# Video brief: Sailing Stones, first story made with the new rules

The owner asked (2026-12-31) for one new video, for next week, to see the new rules in place. Make only this.
You are not the orchestrator. Do not upload anything.

- Facts: `sources/sailing-stones.yaml` only. No script exists: write one (same shape as `queue/approved/*.json`,
  62 to 90 s), check every number, name and date against the source, hook never gives the answer, the last line
  runs into the hook.
- Look rules: `docs/DESIGN.md` in `.claude/worktrees/rotate-76` (newer than other copies). The two new ones:
  zoom only on what the narration names and centre on it (no shot-size quota); a real photo on the drawn easel.
  Plan the script and shots around both.
- Photo: a public-domain or clearly licensed one (NPS or USGS first). Record link, licence, credit and crop in
  `out/sailing-stones-post/photos/SOURCES.md`. Downloads go into that new folder. If auto mode blocks a
  download, ask the owner in your window; do not get it another way. Easel and tile fill: see
  `out/face-on-mars-post/mars2.py` (`photo_tiles`). Show the whole photo and keep lettering inside the frame.
- How to make one (voice, music, builder): "How to make one" in `.claude/worktrees/p3h-b9/out/week-videos.md`.
  Newest builder: `out/perytons-post/perytons.py`. Skip its upload steps.
- FFmpeg: `-n` and new file names, never `-y`. Low memory: one render at a time, 2 workers.
- Deliver: the MP4 path, the narration text, the photo's source and credit, and the reveal-chord words. The
  owner's one review is on the finished video.

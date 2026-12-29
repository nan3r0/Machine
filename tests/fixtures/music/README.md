# Signature tune golden fixture

`golden.npz` pins `assets/music/signature.py` as it was on 2026-12-29, before p3i-music ports it to `pipeline/render/music.py` and deletes it. Made with `signature.Tune(30.0)`: `bars()`, then for `cued` `build_up(12.0, 20.35)` and `reveal([(20.35, 20.95)])`, then `save` (fades and the 0.5 peak), and `Tune.out` taken after `save`. `plain` is the same without the build-up and reveal.

Keys: `cued` and `plain` (every 97th stereo frame, float32), `stride` (97), `seconds` (30.0), `cue` (build, cut, resume).

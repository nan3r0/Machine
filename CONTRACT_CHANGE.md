# Contract change: tests/render/stills_kit.py::row

## Which test
`tests/render/stills_kit.py::row` (used by `pixel` and `white_run`), failing `tests/render/test_compose_stills.py::test_acceptance` in CI run 46776732476 with ffmpeg exit 234 (EINVAL) on
`ffmpeg -ss 0.400 -i o.mp4 -frames:v 1 -vf crop=1080:1:0:300 -f rawvideo -pix_fmt rgb24 -`.

## Why it is wrong
The earlier acceptance asserts (duration within tolerance, frame count) passed, so compose wrote a readable 1080x1920 video. The probe fails on the first pixel read. `crop` runs on the decoded yuv420p frame, before the rgb24 conversion, and without `exact=1` it rounds `h` down to a multiple of the chroma subsampling (2). `h=1` becomes 0, which is an invalid size, so ffmpeg exits with EINVAL. PLAN and spec require yuv420p output, and `tests/render/test_compose_layers.py:128` already crops 2x2 for that reason. So the probe fails for any valid yuv420p video, not just this one. (The CI log has no ffmpeg stderr, because the kit captures it, so this is reasoned from the filter's behaviour, not read from the message.)

## What it should say
Convert to rgb24 before cropping, so a one-row crop is legal:
`"-vf", f"format=rgb24,crop={c.WIDTH}:{height}:0:{y}"`
(or crop at least 2 rows and take the first). compose.py needs no change.

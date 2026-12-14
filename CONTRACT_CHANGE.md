# CONTRACT_CHANGE: p3g-sprites

## Test
`tests/visuals/toon/test_sprites.py::test_decode_reads_a_real_jpeg` (heavy, CI only).

## Why it cannot pass
The test encodes `cases()["lime"]` to a JPEG. That image comes from `ellipse(420, 300, 60)`, so it is
420 px wide and 540 px high. The task notes say `decode` wraps `flux_cf.image_size` and turns its
failures into `ToonError`. `image_size` rejects any side outside `FLUX_IMAGE_SIDE_PX = (512, 2048)`:

    FluxError: Flux image is 420x540, outside 512 to 2048

So a `decode` that follows the contract raises on the test's own input. No correct implementation
passes both.

## What it should say
Keep the contract (real sprites are paint-job JPEGs and should stay inside the Flux size bounds) and
make the heavy test's image at least 512 px wide, for example:

    inside, ink = ellipse(420, 300, 120)  # 660 x 540
    img = soften(paint(inside, ink, LIME)).astype(np.uint8)

`got.shape`, the mean error bound, `report.ok` and `sprite.h > 400` then hold as written.

The other option, letting `decode` read the size without the Flux bounds, needs a second JPEG header
reader and a change to the task notes. Not recommended.

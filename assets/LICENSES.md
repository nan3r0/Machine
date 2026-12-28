# Asset licences

Every font, art, music and SFX file under `assets/` has an entry here. The models the pipeline downloads at run time are listed under Models.

| File | Source | Licence | sha256 | Used for |
|---|---|---|---|---|
| `fonts/Montserrat-Bold.ttf` (static Bold) | https://github.com/JulietaUla/Montserrat/raw/master/fonts/ttf/Montserrat-Bold.ttf | SIL Open Font License 1.1, full text in `fonts/OFL.txt` | `bc6e854971cea46b463be6f9eef4d9cd52f51cfc1fc0dd90c9d3e6483dc0ec61` | Burned-in captions |
| `sets/night_street.yaml` | Original work made for this project (ASS vector paths drawn by the project's agents; no third-party image or template used) | Project's own work, no third-party licence | `f3464fca86480dd353aab0abfd6ca46b5d553f16db193cabfbdfe330b5115360` (LF line endings, as committed) | Scene set |
| `sets/desert_rail.yaml` | Original work, as above | Project's own work, no third-party licence | `f7f8c18354858cc84701abf638434b5acc19cd0b58ee3ffe58b53a0e8dc5b424` (LF) | Scene set |
| `sets/lamp_room.yaml` | Original work, as above | Project's own work, no third-party licence | `5c9f4acf24496fba9510459eed7130277e15fffc727891b1a04f12d8ee7fd969` (LF) | Scene set |
| `sets/shore_night.yaml` | Original work, as above | Project's own work, no third-party licence | `65315feddbd9059619149080fc96d9f998a5d7f556dd864cf36f0c18455cbac1` (LF) | Scene set |
| `sets/forest.yaml` | Original work, as above | Project's own work, no third-party licence | `37de8a01679bcf1566b582881c43ec0a32baf2e45cabf71556dea1a58b3238b7` (LF) | Scene set |
| `sets/archive.yaml` | Original work, as above | Project's own work, no third-party licence | `9315a628c2858ea84998cf06b717eb8db945b4d5cd4e0f662d372fefe668a53c` (LF) | Scene set |
| `geo/world.json` | Derived from Natural Earth vector data, tag v5.1.2 of nvkelso/natural-earth-vector (commit f1890d9f152c896d250a77557a5751a93d494776): `ne_110m_admin_0_countries`, `ne_50m_admin_1_states_provinces` and `ne_110m_geography_marine_polys`, outer rings only, in tenths of a degree, built by the toon spike's `geo_build.py` (archived at e2c22e7) | Public domain (https://www.naturalearthdata.com/about/terms-of-use/, read 2026-12-05). Credited anyway: Made with Natural Earth. Open: the terms page also mentions third-party data licensed to Natural Earth; the Auditor (p3g-audit) confirms which layers draw on it | `5c2aab808d5a1276dfcc0817342f707b7d287765d4f1e4bfa94c05ae127eefef` | Toon globe outlines and the place names validate checks |

Retired 2026-11 with the host: `character/host.yaml` and `sets/host_backdrop.yaml`, both the project's own work, deleted by p3c-retire-host.

## Paintings

Generated with `@cf/black-forest-labs/flux-1-schnell` on Cloudflare Workers AI (free plan) in the p3c-motion-spike run 46175815740 (2026-12-01), from the scene prompt behind `FLUX_STYLE_PREFIX`. FLUX.1 [schnell] is released under Apache-2.0 (https://huggingface.co/black-forest-labs/FLUX.1-schnell); p3c-audit (2026-12-03) confirmed the output terms: Cloudflare's Developer Platform Service-Specific Terms leave the rights in outputs with the customer (https://www.cloudflare.com/service-specific-terms-developer-platform/), and Black Forest Labs claims no ownership of output (https://bfl.ai/legal/terms-of-service), on condition that the art is never presented as hand-made and AI labels stay on. Approved by the owner at G2b. Each file's prompt is the `image` text of that scene in the script named by its folder.

Every later file under `queue/images/` is made the same way by the weekly `paint` job (same model, free plan, the terms above). Those files get no row here: the commit that adds them and the owner's approval PR are their record, and the prompt is the scene's `image` text in the script of the same id (owner decision, 2026-12-03).

| File | Spike still | sha256 | Used for |
|---|---|---|---|
| `queue/images/paint-demo/1.jpg` | `stills/s/1.jpg` | `bec52f83ce0320457ffc08fcde9ae2323e832bead5ecdb49b93c80fb89f63fbe` | paint-demo scene 1 (M1 re-render, budget test) |
| `queue/images/paint-demo/2.jpg` | `stills/s/2.jpg` | `ec93c2759430d451385764226ee31c6bbcd83261205d97fee35ece78c5838dae` | paint-demo scene 2 |
| `queue/images/paint-demo/3.jpg` | `stills/s/3.jpg` | `a5b5dbfaf25779fab800b6029ba01e1788cb35fa37d7cb9b13a08257c9d7a448` | paint-demo scene 3 |
| `queue/images/paint-demo/4.jpg` | `stills/s/5.jpg` | `726133183738fe1aac98d90da2f806c19949af96dcc38e49b5af987688a4aa5e` | paint-demo scene 4 |
| `queue/images/paint-demo/5.jpg` | `stills/s/6.jpg` | `fc9d2da26aeab5516c8d808ef1c1b1c217ff7001b61929d2e481f4f2b377d33f` | paint-demo scene 5 |
| `queue/images/paint-demo/6.jpg` | `stills/s/7.jpg` | `c01c696be0a150dd3954b3ad070d71911523e4216b2cf3e4b8eacb28e7c0ed74` | paint-demo scene 6 |
| `queue/images/sample-65s/1.jpg` | `stills/a/1.jpg` | `96a52acbaf4f5a03e61e2641236c1e987cd0ecbc90f7285935b8073bda8d595f` | sample-65s scene 1 |
| `queue/images/sample-65s/2.jpg` | `stills/a/2.jpg` | `357b8dcdf78976636f0d2e08f9be59d8fcac854b6570ef8c297d82c58a42983f` | sample-65s scene 2 |
| `queue/images/sample-65s/3.jpg` | `stills/a/3.jpg` | `8eabc7b1eea223625e57a1272f62c46a49e72f37bcbd7566337f21f8d2635673` | sample-65s scenes 3 and 4 |
| `queue/images/sample-65s/5.jpg` | `stills/a/5.jpg` | `5ab4efe9cd8e8fb1f1b1a38d46293462a4b6ecbf0caae4269818e42da130278e` | sample-65s scene 5 |
| `queue/images/sample-65s/6.jpg` | `stills/a/6.jpg` | `9389fbf5a14c3439eaebc95d72b33a9acf689e6a0c5b96d05e89dae5810c03c9` | sample-65s scene 6 |
| `queue/images/sample-65s/7.jpg` | `stills/a/7.jpg` | `a8c52ff6051f04456ea6486c40315fa549db1f79324b96ac172e1e3b39e188f2` | sample-65s scene 7 |

## Models

Checked on 2026-11-22 against the upstream pages at the pinned revision. Both licences allow commercial use.

| Model | Repo | Pinned revision | Licence | Evidence | Used for |
|---|---|---|---|---|---|
| Kokoro-82M weights (`config.json`, `kokoro-v1_0.pth`) | `hexgrad/Kokoro-82M` on Hugging Face | `f3ff3571791e39611d31c381e3a41a3af07b4987` (`VOICE_REPO_REVISION`) | Apache-2.0 | Model card front matter `license: apache-2.0` and "This is an Apache-licensed model": https://huggingface.co/hexgrad/Kokoro-82M/blob/f3ff3571791e39611d31c381e3a41a3af07b4987/README.md. The repo has no separate LICENSE file at this revision. | Narration voice |
| Kokoro voice `voices/af_heart.pt` | `hexgrad/Kokoro-82M` on Hugging Face | same as above | Apache-2.0 (the repo licence; no voice-specific terms) | https://huggingface.co/hexgrad/Kokoro-82M/blob/f3ff3571791e39611d31c381e3a41a3af07b4987/VOICES.md lists `af_heart` with hash prefix `0ab5709b`, matching `VOICE_FILE_SHA256`, and gives it no CC BY entry (only some Japanese and French voices have one) | Narration voice |
| whisper `small.en` | `openai/whisper` (package `openai-whisper==20250625`) | Tag `v20250625`; checkpoint URL `.../models/f953ad0fd29cacd07d5a9eda5624af0f6bcf2258be67c92b79389873d91e0872/small.en.pt` from `whisper/__init__.py`, sha256 checked by openai-whisper | MIT | README at the tag: "Whisper's code and model weights are released under the MIT License": https://github.com/openai/whisper/blob/v20250625/README.md, licence text https://github.com/openai/whisper/blob/v20250625/LICENSE | Caption alignment (`ALIGN_MODEL_NAME`) |

## Signature tune

The music of `assets/music/signature.py` is synthesized by that script from code written for this project. It uses no sample, recording or third-party composition, so it needs no licence or credit.

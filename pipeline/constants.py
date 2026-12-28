"""Every number the pipeline uses (spec.md section 4). Locked contract: change only through the Architect.

Imports nothing from `pipeline` and does no IO.
"""

# Frame
WIDTH = 1080
HEIGHT = 1920
FPS = 30
BACKGROUND_COLOR = "0x101820"  # Phase 1 solid background, FFmpeg colour syntax

# Audio and loudness
LOUDNESS_LUFS = -14.0
LOUDNESS_TOLERANCE_LU = 1.0
AUDIO_BITRATE = "192k"

# Voice (Kokoro, hexgrad/Kokoro-82M through the `kokoro` package)
VOICE_SAMPLE_RATE = 24_000  # Kokoro's native output rate
VOICE_REPO_ID = "hexgrad/Kokoro-82M"
# Commit of VOICE_REPO_ID the weights are downloaded from, so an upstream push cannot change the voice.
VOICE_REPO_REVISION = "f3ff3571791e39611d31c381e3a41a3af07b4987"
# sha256 of every repo file the pipeline loads, by repo path. A voice without an entry is not allowed.
VOICE_FILE_SHA256 = {
    "config.json": "5abb01e2403b072bf03d04fde160443e209d7a0dad49a423be15196b9b43c17f",
    "kokoro-v1_0.pth": "496dba118d1a58f5f3db2efc88dbdc216e0483fc89fe6e47ee1f2c53f18ad1e4",
    "voices/am_liam.pt": "c82550757ddb31308b97f30040dda8c2d609a9e2de6135848d0a948368138518",
}
VOICE_LANG_CODE = "a"  # American English, which every am_* voice needs
VOICE_NAME = "am_liam"  # deep male voice (owner gate G1b, 2026-12-01)
VOICE_SPEED = 0.75  # slow, dark delivery for suspense (owner gate G1b, 2026-12-01)
# A wav whose peak amplitude (full scale = 1.0) stays below this counts as silent.
VOICE_MIN_PEAK = 0.01
# A sentence pause is cut into Kokoro's audio at the sentence-end token's timestamp, moved to the
# quietest sample within this many seconds of it, so the cut lands in the gap and does not click.
# kokoro 0.9.4 timestamps run about 3 frames (75 ms) early (pipeline.py join_timestamps).
VOICE_CUT_SNAP_S = 0.05

# Alignment (stable-ts). openai-whisper verifies the checksum of its own model downloads.
ALIGN_MODEL_NAME = "small.en"

# Speech rate (PLAN.md section 4)
# Silence inserted after each sentence end that more speech follows, because Kokoro alone can run
# sentences together; a sentence ending in "?" or "!" gets the longer one, the last sentence none.
# Owner's pick by ear, pair A (gate P1, 2026-12-07, p3e-pause-audition).
SPEECH_SENTENCE_PAUSE_S = 0.25
SPEECH_QUESTION_PAUSE_S = 0.45
# The whole gap at a sentence end (Kokoro's own silence plus the inserted pause) is cut back to this,
# so it stays clear of MAX_SILENCE_S (owner, 2026-12-07). In the audition Kokoro left at most 0.70 s
# inside a Result, so 0.70 + 0.45 stays under the cap and only the 13 of 135 cuts where Kokoro splits
# its output (its own gap 0.99 to 1.09 s) were trimmed, by 1.61 s in all.
GAP_CAP_S = 1.2
# Measured at VOICE_SPEED 0.75 with pair A (spike run 47934021942: the six approved scripts and
# demo-data, 1165 words). Each length is Kokoro's own audio plus the pauses, capped by GAP_CAP_S,
# 528.51 s in all, so 132.3 wpm. Re-measure if the voice, speed or pauses change.
SPEECH_WPM = 132
# Voice duration must lie within this fraction of the word count's expected duration at SPEECH_WPM.
SPEECH_RATE_TOLERANCE = 0.4
# Kokoro paces by syllables, not words (lessons.md 2026-11-27). Least-squares fit, no intercept, of
# (the same seven lengths minus every pause) = syllables / rate; the cap trims too few pauses to
# matter. Largest residual 4.7 s (sample-65s). The fit only holds for the counting rules locked in
# tests/script/test_validate_length.py.
SPEECH_SYLLABLES_PER_MIN = 249.6
# A long narration's voiced length must lie within this fraction of predicted_seconds. The fit's
# largest error is 4.7 s on sample-65s (5.6 %).
SPEECH_LENGTH_TOLERANCE = 0.1

# Format (PLAN.md section 4): every video is over a minute. (min, max) seconds, words and syllables.
# TIKTOK_WORDS is TIKTOK_SECONDS at SPEECH_WPM, rounded inwards: 62 s * 132 / 60 = 136.4 -> 137,
# 90 s * 132 / 60 = 198. It is a size cap; the length decision is the predicted seconds.
TIKTOK_SECONDS = (62.0, 90.0)  # PLAN.md section 4: target about 65 s, accepted 62 to 90 s
TIKTOK_WORDS = (137, 198)
TARGET_WORDS = 143  # the 65 s target at SPEECH_WPM: 65 s * 132 / 60 = 143
# The hook is heard in the first 2 to 3 s (PLAN.md section 4). 8 short spoken words are about 11
# syllables, about 2.7 s at SPEECH_SYLLABLES_PER_MIN. Over it, a new batch flags the hook for the
# owner (task p4f-loop-line); scripts already in queue/approved/ are not checked.
HOOK_MAX_WORDS = 8
# The writer's per-scene word budget (task p3g-writer-retry, owner O1 2026-12-12). The scenes alone
# carry the floor: SCENE_WORDS * TARGET_SCENES >= TIKTOK_WORDS[0] - HOOK_MAX_WORDS, because a loop
# line stops mid-sentence and runs 2 to 11 words in the approved queue (median 8). The old budget,
# TARGET_WORDS minus the hook cap and a 20-word loop line, summed to 127 words for an answer that
# followed it exactly (lessons 2026-12-12). The writer delivers about 80% of the scene budget (run
# 49035646345: 134 words at 20 a scene), so 23 (owner, 2026-12-12) leaves the floor clear at 80%.
# WRITER_AIM_WORDS = 7 * 23 + 8 + 8 = 177, about 80 s at SPEECH_WPM.
TARGET_SCENES = 7
SCENE_WORDS = 23
LOOP_LINE_WORDS = 8
WRITER_AIM_WORDS = TARGET_SCENES * SCENE_WORDS + HOOK_MAX_WORDS + LOOP_LINE_WORDS
# A size guide for the writer: TIKTOK_SECONDS and 65 s at k = 60 / 249.6 + 34.95 / 2052
# = 0.2574 s a syllable (the seven texts have 2052 syllables and 129 sentence and 6 question
# pauses, 34.95 s at pair A), rounded inwards.
TIKTOK_SYLLABLES = (241, 349)
TARGET_SYLLABLES = 253

# QA
MAX_SILENCE_S = 1.5
SILENCE_NOISE_DB = -40  # ffmpeg silencedetect noise floor
DURATION_MATCH_TOLERANCE_S = 0.2  # video duration vs voice duration
ALIGNMENT_SLACK_S = 0.05  # word timings may end this far past the voice duration (rounding)
MIN_FILE_BYTES = 100_000  # smaller means an empty or broken render
MAX_FILE_BYTES = 100_000_000  # well under every platform's upload limit
QA_FPS_TOLERANCE = 0.01  # measured fps may differ from FPS by this much (30000/1001 does not pass)
QA_TOOL_TIMEOUT_S = 300  # per ffprobe or silencedetect call
QA_STDERR_TAIL_LINES = 5  # stderr lines kept in a QA tool error

# Render (FFmpeg)
AUDIO_SAMPLE_RATE_HZ = 48_000  # loudnorm resamples to 192 kHz, which most players reject
TRUE_PEAK_DBTP = -1.0  # loudnorm true-peak ceiling; leaves linear mode room to reach LOUDNESS_LUFS
COMPOSE_STDERR_TAIL_LINES = 20  # FFmpeg stderr lines kept in a ComposeError
# Per FFmpeg call (loudnorm measure, then render). The whole render step (voice, alignment, compose,
# QA) of the 69.6 s video took 125 s in run 43873059742, so 600 s leaves headroom for a 90 s video
# well inside render.yml's job limit.
COMPOSE_TIMEOUT_S = 600

# Captions. The safe zone keeps text clear of platform UI: nothing in the top 15%, bottom 25%
# or right 15% of the frame, plus a 5% left margin. Values are pixel bounds of the frame.
SAFE_LEFT_PX = 54
SAFE_RIGHT_PX = 918
SAFE_TOP_PX = 288
SAFE_BOTTOM_PX = 1440
CAPTION_FONT_NAME = "Montserrat"  # open-licence font committed under FONTS_DIR
CAPTION_FONT_SIZE = 96
CAPTION_MAX_WORDS_PER_LINE = 3
FONTS_DIR = "assets/fonts"

# Visuals (Phase 3 slice 1, method A: sets and data cards are libass events in one scenes.ass).
# Numbers from the p3-spike run 45719091226 (.harness/handoffs/p3-spike.md) unless noted.
SETS_DIR = "assets/sets"
SET_IDS = ("night_street", "desert_rail", "lamp_room", "shore_night", "forest", "archive")  # p3-plan D13
CAMERA_MOVES = ("push_in", "pan_left", "pan_right", "still")
DEFAULT_CAMERA = "push_in"
DEFAULT_SET = {"story": "night_street", "chart": "archive", "steps": "lamp_room", "map": "shore_night"}
SCENE_FADE_S = 0.3  # black fade-in at each story scene start
SCENE_TAIL_S = 2.0  # the last span's events run this far past the last word; -shortest cuts the video

# Set layers: drift per depth in px a second, capped per scene at the margin so no edge shows.
SET_DEPTHS = ("far", "mid", "near")  # back to front
SET_LAYERS = (2, 4)  # (min, max) layers per set
SET_SHAPES_MAX = 25  # per set; render time grows with the shape count
SET_LAYER_MARGIN_PX = 120  # set art may run this far past each side edge of the frame
DRIFT_PX_PER_S = {"far": 6.0, "mid": 14.0, "near": 30.0}  # push_in
PAN_PX_PER_S = {"far": 12.0, "mid": 28.0, "near": 60.0}  # pan_left and pan_right; same cap
PUSH_IN_SCALE = 1.08  # scale reached at the end of each scene, about the frame centre
SET_DIM_ALPHA = "60"  # ASS alpha of the black shape over the set in data scenes ("00" opaque)

# ASS layers in scenes.ass, back to front.
ASS_LAYER_SET = 0
ASS_LAYER_DIM = 10
ASS_LAYER_CARD = 20
ASS_LAYER_FADE = 90

# Layout. Captions sit in the lower half (p3-plan D2), inside the locked range
# SAFE_TOP_PX + 2 * CAPTION_FONT_SIZE <= y <= SAFE_BOTTOM_PX - 2 * CAPTION_FONT_SIZE.
CAPTION_POS_Y = 1240
CAPTION_BAND_TOP_PX = CAPTION_POS_Y - 2 * CAPTION_FONT_SIZE  # nothing of a card or overlay below it
DATA_PANEL = (80, 400, 900, 1020)  # left, top, right, bottom of the data card panel
CARD_FONT_SIZE = 72
CARD_ACCENT_RGB = "E3A332"
COUNTER_STEPS = 30  # count-up frames, one event each
COUNTER_STEP_S = 0.1

# Scene data caps (validate.py). Arithmetic for the PR body is in tests/test_render_constants_visuals.py.
VISUAL_ITEMS_MAX = 4  # per data scene
VISUAL_DATA_SCENES_MAX = 3  # overlays per painted script (a diagram script has no such cap)
VISUAL_LABEL_MAX_CHARS = 24
VISUAL_VALUE_MAX_CHARS = 12
VISUAL_TEXT_MAX_CHARS = 160  # every label and value of a script, summed
# A scene's on_screen_text, any template. A diagram video draws it (threat model P3c-1, owner
# 2026-12-03); 40 fits the big statement at full size on three lines and the top line at two.
ON_SCREEN_TEXT_MAX_CHARS = 40

# Paintings (Phase 3c, .harness/handoffs/p3c-plan.md). Cloudflare Workers AI flux-1-schnell, model page
# and pricing read 2026-11-28: the input schema takes only `prompt` (1 to 2048 characters) and `steps`
# (at most 8), with no size, aspect ratio or seed. Free plan: 10,000 neurons a day, reset 00:00 UTC, at
# 4.8 neurons a 512x512 tile plus 9.6 a step, so a 1024x1024 image at 4 steps costs 57.6 (about 173 a day).
FLUX_ENDPOINT = ("https://api.cloudflare.com/client/v4/accounts/{account_id}"
                 "/ai/run/@cf/black-forest-labs/flux-1-schnell")
FLUX_STEPS = 4
FLUX_TIMEOUT_S = 120
FLUX_RETRY_WAIT_S = 10  # wait before the single retry after HTTP 429, a 5xx or a timeout
FLUX_PROMPT_MAX_CHARS = 2048  # the model's limit, style prefix included
FLUX_IMAGE_MAX_BYTES = 4_000_000  # decoded image
FLUX_RESPONSE_MAX_BYTES = 6_000_000  # whole response body: base64 of FLUX_IMAGE_MAX_BYTES plus the envelope
FLUX_IMAGE_SIDE_PX = (512, 2048)  # (min, max) accepted width and height of a returned image
# Sent in front of every scene prompt, so every painting shares one look. The owner approves the
# wording at gate G2 (p3c-render-spike); a change is a contracts change.
FLUX_STYLE_PREFIX = ("Dark painterly digital illustration, muted teal and amber palette, soft "
                     "volumetric light, cinematic, no text, no letters, no signs, no logos, "
                     "people only as distant silhouettes. Scene: ")
IMAGE_PROMPT_MAX_CHARS = 300  # one scene's prompt as the writer gives it, before the prefix
IMAGES_PER_VIDEO = (4, 8)  # (min, max) paintings in one video
# SCRIPTS_PER_BATCH * IMAGES_PER_VIDEO[1]. Runs fall on different UTC days (Wednesday and Saturday),
# and a rerun on the same day still fits the daily allowance.
FLUX_MAX_IMAGES_PER_BATCH = 32
# Painted scene data (p3c-contracts-script; owner G2b and the re-plan of 2026-12-01). image, camera,
# overlay and motion are allowed only in these templates; "chart" and "steps" scripts are diagram videos.
PAINTED_TEMPLATES = ("story", "map")
OVERLAY_KINDS = ("counter", "timer", "percent")  # the value type, not the look
OVERLAY_UNIT_MAX_CHARS = 3  # a counter's short unit after the number, such as "m", "km" or "kg"
OVERLAY_TIMER_MAX_S = 3599  # a timer value is whole seconds, shown as m:ss, so at most 59:59
MOTION_LAYERS = ("fog", "ripples", "snow", "dust", "bubbles")  # p3c-motion-spike M1, M2, M3

# Painted render (p3c-contracts-render). G2 approved K1, F1 and T1 (p3c-render-spike); G2b approved the
# chained camera C1, every motion layer, the top overlay zone and the O2 fog reveal (p3c-motion-spike,
# run 46175815740; owner 2026-12-01). The full stack took 0.31 of RENDER_BUDGET_S for 84.7 s of voice.
IMAGES_DIR = "queue/images"  # paintings at IMAGES_DIR/<script id>/<scene>.jpg, scene 1-based
KB_UPSCALE = 4  # K1: scale the crop up this many times before zoompan, so the push does not step
IMAGE_FIT = "crop"  # F1: centre crop of the square painting to 9:16
TRANSITION = "zoomin"  # T1: FFmpeg xfade transition at each picture change
TRANSITION_S = 0.5  # centred on the picture change
SHOT_MIN_S = 1.5  # longer than two transitions; a shorter picture span keeps the previous painting
# C1: every shot of a painted video opens pulled out and ends pushed in, so the zoom carries through
# each cut. "Surge" easing: u = p + CHAIN_SURGE * sin(2 pi p) / (2 pi) over the progress p of the shot's clip
# (the shot plus half a transition on each side), and
# zoom = CHAIN_OPEN_ZOOM * (CHAIN_END_ZOOM / CHAIN_OPEN_ZOOM) ** u. Pans drift across the crop margin
# the zoom leaves (pan_left right to left, pan_right left to right) on top of the push.
CHAIN_OPEN_ZOOM = 1.0
CHAIN_END_ZOOM = 1.25
CHAIN_SURGE = 0.6  # the zoom rate is 1.6 times its mean at both cuts and 0.4 times mid-shot
# Motion layers, each made once per shot at low resolution and scrolled. Drift in px a frame.
FOG_RGB = "C9D3DA"
FOG_DRIFT_PX = 0.3
RIPPLE_PX = 3  # largest displacement
RIPPLE_DRIFT_PX = 1.0
RIPPLE_CALM_TOP = 0.35  # share of the frame height at the top with no ripples
PARTICLE_DRIFT_PX = {"snow": (0.6, 2.0), "dust": (0.8, -0.2), "bubbles": (0.0, -2.0)}  # (dx, dy)
PARTICLE_ALPHA = 0.55
PARTICLE_CELL_PX = 6
# O1: the overlay number and label as large type in the painting's top zone, no box and no ring.
OVERLAY_NUM_POS = (540, 470)  # centre; the writer asks for open sky in the upper third
OVERLAY_LABEL_POS = (540, 610)
OVERLAY_NUM_FONT_SIZE = 210  # shrinks only to fit the safe width
OVERLAY_LABEL_FONT_SIZE = 60
OVERLAY_NUM_RGB = CARD_ACCENT_RGB
OVERLAY_LABEL_RGB = "F2E6CC"
OVERLAY_HALO_RGB = "141418"  # soft dark halo in place of an outline
OVERLAY_HALO_BLUR = 8
OVERLAY_DELAY_S = 0.3  # after the scene start
OVERLAY_FADE_S = 0.4  # in and out
OVERLAY_DRIFT_PX = 24  # upward over the scene
# O2: for a percent, dark fog closes in on the number over the count-up until it covers that share.
IRIS_RGB = "1C262D"
IRIS_ALPHA = 0.9
IRIS_EDGE_PX = 32
# Diagram scene data (p3c-contracts-diagram-script; owner G6 2026-12-01: one look per video, no
# "title" kind). A "chart" or "steps" script is a diagram video; `diagram` and `items` only there.
DIAGRAM_TEMPLATES = ("chart", "steps")
DIAGRAM_KINDS = ("counter", "percent", "compare", "steps")
DIAGRAM_ITEMS = {"counter": (1, 1), "percent": (1, 1), "compare": (2, 2), "steps": (2, VISUAL_ITEMS_MAX)}
# Every label, value and on_screen_text of a diagram script, summed (statements counted since
# 2026-12-03, when the PR body began to show them). diagram-demo uses 152 for its 5 diagrams and 107
# for its 7 statements; SCRIPTS_PER_BATCH scripts at this cap and SCENES_MAX steps scenes still fit
# PR_BODY_MAX_CHARS (tests/test_render_constants_visuals.py).
DIAGRAM_TEXT_MAX_CHARS = 320
# Diagram render (p3c-contracts-diagram-render). Palette D3 from p3c-diagram-spike (G6): dark teal
# background, cream lines and text, amber accent. The spike's diagram box (y 500 to 980) filled only the
# top half of the frame, so G6 asked for a bigger layout: the area keeps the spike's x (30 px inside the
# safe zone) and runs from under the statement zone to just over CAPTION_BAND_TOP_PX. The owner kept
# the statement line (each scene's on_screen_text across the top, as in the D3 frames; 2026-12-02).
DIAGRAM_BG_RGB = "12302F"
DIAGRAM_LINE_RGB = "F1E6CF"
DIAGRAM_TEXT_RGB = DIAGRAM_LINE_RGB
DIAGRAM_ACCENT_RGB = CARD_ACCENT_RGB
DIAGRAM_OUTLINE_PX = 6  # the spike's counter box; its other outlines were 2 to 5
DIAGRAM_AREA = (84, 460, 888, 1010)  # left, top, right, bottom of everything a diagram draws
# The statement: up to DIAGRAM_STATEMENT_LINES centred lines between DIAGRAM_AREA's left and right,
# inside this zone (top, bottom), at DIAGRAM_STATEMENT_FONT_SIZE (the spike's) shrunk to fit, never
# under DIAGRAM_STATEMENT_MIN_PX; what still does not fit is cut at a word and ends in "...".
DIAGRAM_STATEMENT_ZONE = (300, 450)
DIAGRAM_STATEMENT_FONT_SIZE = 64
DIAGRAM_STATEMENT_MIN_PX = 44
DIAGRAM_STATEMENT_LINES = 2
# The big statement (owner 2026-12-03): a scene with no diagram shows its statement large, centred in
# DIAGRAM_AREA, instead of the top line; same fit rules, these sizes and line count.
DIAGRAM_BIG_STATEMENT_FONT_SIZE = 110
DIAGRAM_BIG_STATEMENT_MIN_PX = DIAGRAM_STATEMENT_FONT_SIZE
DIAGRAM_BIG_STATEMENT_LINES = 3
DIAGRAM_FILL_MIN = 0.75  # a settled diagram's drawings span at least this share of the area's height
DIAGRAM_LABEL_FONT_SIZE = OVERLAY_LABEL_FONT_SIZE  # the spike's 44 px scaled by the bigger area
DIAGRAM_LABEL_MIN_PX = 30  # the spike's readability floor; 24 W fits the area's width at about 35 px
DIAGRAM_DELAY_S = 0.4  # from the scene start to the count-up or the first step box (spike)
DIAGRAM_STEP_S = 1.6  # between step boxes, less when the scene is short (spike)
DIAGRAM_COMPARE_MAX_RATIO = 5.0  # compare shapes' area ratio cap, so the small one stays visible (spike 0.2)

# The compose call of a 90 s video must take under half of COMPOSE_TIMEOUT_S (the spike used 11%).
RENDER_BUDGET_S = COMPOSE_TIMEOUT_S / 2

# Toon spec (Phase 3g, .harness/handoffs/p3g-toon-port-plan.md; owner T1 2026-12-08: one toon look for
# every template). The enums are spike/toon/spec.schema.json at e2c22e7 and must equal the Literals of
# schema.ToonScene (tests/test_schema_toon.py). A script with a cast holds one ToonScene per scene in
# visual.data; validate.py enforces the caps below. Layout numbers come with p3g-contracts-render.
TOON_GROUNDS = ("flat", "water", "ice", "cracked", "sky", "none")
TOON_PARTICLES = ("none", "wind", "snow", "dust", "bubbles", "splash", "ripples")
TOON_PLACES = ("sky", "horizon", "ground", "in_water", "on_water")
TOON_CAMERAS = ("wide", "detail", "pull_out", "follow")
TOON_MOTIONS = ("still", "appear", "slide", "drift", "bob", "fall", "rise", "pulse", "shake", "sway",
                "spread", "crack", "shove", "tap", "spin", "colour")
TOON_FRAMES = ("fact", "theory")
TOON_COUNTER_KINDS = ("counter", "percent", "none")
CAST_MAX = 8  # cast members, so Flux sprite calls, per script
CAST_ID_MAX_CHARS = 20
# One subject as the writer describes it, before SPRITE_STYLE_PREFIX (the spike's longest is 117).
CAST_PROMPT_MAX_CHARS = 160
TOON_MEMBERS_MAX = 4  # per scene
TOON_BEATS_MAX = 6  # per scene
TOON_COUNT = (1, 60)  # (min, max) copies of one member in a scene; paint-demo shows 60 rocks
TOON_GRID_CELLS_MAX = 100  # grid_rows * grid_cols
TOON_CUE_MAX_CHARS = 24  # a cue is one narration word
TOON_PLACE_MAX_CHARS = 40  # a Natural Earth name in assets/geo/world.json (the longest is 28)
# T8 rules (owner 2026-12-12, p3g-gen-check "What T8 needs"). Only an object may be the accent.
TOON_CAST_KINDS = ("object", "character")
# A bare count in this range reads as a year; years belong to the calendar, never a counter.
TOON_YEAR_RANGE = (1000, 2100)
# A theory beat needs one of these words, or a question, in what its scene says.
TOON_THEORY_WORDS = ("theory", "theories", "guess", "guesses", "maybe", "perhaps", "might", "could",
                     "possibly", "believed", "thought", "claimed", "suspected", "blamed", "rumour",
                     "rumours", "rumor", "rumors", "legend")
# A counter's value and label use VISUAL_VALUE_MAX_CHARS and VISUAL_LABEL_MAX_CHARS and the overlay
# value formats of the same kind (counter or percent).
# Sent in front of every cast prompt in place of FLUX_STYLE_PREFIX: black line art on a green key, the
# look of the approved Bloop video (spike paint_sprites.STYLE_PREFIX at e2c22e7, owner 2026-12-08). A
# change is a contracts change. Stricter since p3h-contracts (owner 2026-12-17): the painter put green
# on subjects and scenery round them, so 10 queued sprites failed the key check.
SPRITE_STYLE_PREFIX = (
    "Clean black ink line art, thick even outlines, flat white fill, no shading, no text. One subject "
    "alone, fully visible with empty space around it, on a flat solid bright green background that fills "
    "the entire image edge to edge. The subject itself has no green anywhere. No scenery, no ground, no "
    "water, no border, no card, no vignette, no ground shadow. Subject: "
)

# Toon renderer (p3g-contracts-render, wave 6). Numbers are the spike's at e2c22e7 (archive/p3d-toon)
# unless a comment names the owner decision that changed them. Palette A (owner, round 4) is the only
# palette: hex RGB, no '#'. Sprites are keyed to an alpha and a line mask, so "line" colours their ink
# and "fill" their white; "accent" is for objects only (owner 2026-12-11).
TOON_RGB = {
    "bg": "F4F1EA",
    "line": "1A1A1A",
    "accent": "E8501E",
    "ghost": "8A8A8A",
    "fill": "F4F1EA",
    "ground": "1A1A1A",
    "ice": "C9DDE6",
    "text": "1A1A1A",
    "shadow": "6B5E4A",
}
# Keying (toon/sprites.py). The background grows from the image edge across neighbour steps of at most
# SPRITE_KEY_STEP_MAX (max over channels). A key whose max - min channel is over SPRITE_KEY_CHROMA is
# coloured and is also keyed by its chroma share: at or above SPRITE_KEY_CLEAR a pixel is key, at or below
# SPRITE_KEY_SOLID it is subject. Luma under SPRITE_LINE_LUMA is line, above it fill. Key colour that the
# background reaches only through a gap of at most 2 x SPRITE_GAP_PX, or not at all, is fill like white
# (p3h-key-fill). The soft rim of an edge is SPRITE_EDGE_PX wide.
SPRITE_KEY_STEP_MAX = 24
SPRITE_KEY_CHROMA = 30
SPRITE_KEY_CLEAR = 0.6
SPRITE_KEY_SOLID = 0.3
SPRITE_LINE_LUMA = 110
SPRITE_LUMA_WEIGHTS = (0.3, 0.59, 0.11)
SPRITE_GAP_PX = 3
SPRITE_EDGE_PX = 2
# Key checks (owner T2 2026-12-08: a failed check rejects the script, no glyph fallback). The border
# ring (SPRITE_RING of the shorter side, at least 2 px) holds no opaque pixel; the opaque share of the
# image lies in SPRITE_OPAQUE_SHARE; inside the 2 px rim, an opaque pixel holding over SPRITE_RESIDUE_T
# of the key's chroma is residue unless it is enclosed, and so is a painted area the background flooded:
# off the background's colour by more than SPRITE_KEY_STEP_MAX, behind a gap of at most 2 x SPRITE_LEAK_PX or
# not grown into. Residue stays under SPRITE_RESIDUE_MAX of the inner area. At least SPRITE_RIM_INK_MIN of the
# rim is ink. Ink strokes with nothing beside them (gone when the opaque area is opened by SPRITE_STROKE_PX)
# stay under SPRITE_HOLLOW_MAX of the opaque area: an outline whose inside was cleared. Of 66 painted sprites
# the good ones measured at most 0.019, those with a cleared body 0.05 and up.
SPRITE_RING = 0.02
SPRITE_OPAQUE_SHARE = (0.03, 0.75)
SPRITE_RESIDUE_T = 0.2
SPRITE_RESIDUE_MAX = 0.01
SPRITE_RIM_INK_MIN = 0.2
SPRITE_LEAK_PX = 15
SPRITE_STROKE_PX = 6
SPRITE_HOLLOW_MAX = 0.04
SPRITE_DECODE_TIMEOUT_S = 60  # FFmpeg decode of one sprite JPEG
SPRITE_CROP_PAD = 4  # clear px kept round the cropped sprite
SPRITE_FOOT_ROWS = 0.1  # bottom share of the sprite whose opaque width is its foot
SPRITE_GHOST_ALPHA = 0.6  # a theory ghost's opacity
SPRITE_MIP_MIN_PX = 16  # a mip chain halves until the shorter side is at most this
SPRITE_SHADOW_ALPHA = 0.45  # peak opacity of the soft ellipse under a standing subject
SPRITE_SHADOW_SIZE = (128, 32)  # its px, w x h
# The crack (motion "crack"): a jagged near-vertical line from SPRITE_CRACK_X of the width, through
# SPRITE_CRACK_SEGMENTS steps of up to SPRITE_CRACK_JITTER of the width each, kept in SPRITE_CRACK_X_RANGE;
# drawn in SPRITE_CRACK_STEPS stages from the top, half as wide as max(2 px, width x SPRITE_CRACK_BAND).
SPRITE_CRACK_X = 0.62
SPRITE_CRACK_SEGMENTS = 9
SPRITE_CRACK_JITTER = 0.06
SPRITE_CRACK_X_RANGE = (0.4, 0.85)
SPRITE_CRACK_STEPS = 8
SPRITE_CRACK_BAND = 1 / 120
# Camera (toon/types.py Cam). The camera maps a world point to the screen about TOON_FOCUS; the home
# camera is zoom 1, world equals screen. Ground, water and ice run down to TOON_WORLD_BOTTOM.
TOON_FOCUS = (540.0, 810.0)
TOON_WORLD_BOTTOM = HEIGHT + 400
# Layout (toon/layout.py), the spike's render.py at e2c22e7 with its inline numbers named. Top to bottom:
# the headline over TOON_HEADLINE_BOTTOM, the subjects (bodies over TOON_SUBJECT_BOTTOM in the wide shot),
# then the captions from TOON_CAPTION_TOP (a two-line caption, TOON_CAP_LINE x font size a line, ending at
# SAFE_BOTTOM_PX). Subjects stand in TOON_X_RANGE. World y of a place: sky bottoms at TOON_SKY_Y, horizon
# ones TOON_HORIZON_LIFT under the horizon (TOON_WATER_Y over water), in_water tops TOON_IN_WATER_GAP under
# the surface, on_water ones sink TOON_ON_WATER_SINK x height, and ground ones stand TOON_GROUND_FOOT_GAP
# over the ground band's foot (a grid spreads rows down the band).
TOON_HEADLINE_BOTTOM = 470
TOON_CAP_LINE = 1.2
TOON_CAPTION_Y = int(SAFE_BOTTOM_PX - TOON_CAP_LINE * CAPTION_FONT_SIZE)  # a caption's \pos y (spike CAP_Y)
TOON_CAPTION_TOP = TOON_CAPTION_Y - TOON_CAP_LINE * CAPTION_FONT_SIZE
TOON_SUBJECT_BOTTOM = 1200
TOON_X_RANGE = (90.0, 990.0)
TOON_HORIZON_Y, TOON_WATER_Y = 740, 780
TOON_HORIZON_LIFT = 6
TOON_IN_WATER_GAP = 40
TOON_ON_WATER_SINK = 0.12
TOON_GROUND_BAND = (880, 1150)
TOON_GROUND_FOOT_GAP = 30
TOON_SKY_Y = 700
TOON_PLACE_HEIGHT = {"sky": 230, "horizon": 280, "ground": 330, "in_water": 340, "on_water": 200}
# Up to TOON_ROW_MAX instances stand in one row, a cell each, at most TOON_WIDTH_FILL of it wide. More make
# a grid of ceil(sqrt(n x TOON_GRID_ASPECT)) columns, each instance TOON_GRID_HEIGHT x the place height
# (at most TOON_GRID_CELL_FILL of its cell wide), jittered TOON_GRID_JITTER of a cell sideways and scaled
# from TOON_GRID_BACK_SCALE (back row) to 1 (front). A scene's only member with one instance is its hero:
# up to TOON_HERO_SCALE x the place height, tried at TOON_HERO_TRIES heights. With two or more members none
# is over TOON_SUBJECT_MAX_SHARE (height share of the region under the headline, width share of
# TOON_X_RANGE); one UPPER and one lower member stand staggered, the lower TOON_STAGGER_GAP under the upper.
TOON_ROW_MAX = 4
TOON_WIDTH_FILL = 0.95
TOON_GRID_ASPECT = 2.5
TOON_GRID_HEIGHT = 0.5
TOON_GRID_CELL_FILL = 0.8
TOON_GRID_JITTER = 0.25
TOON_GRID_BACK_SCALE = 0.75
TOON_HERO_SCALE = 1.6
TOON_HERO_TRIES = 6
TOON_SUBJECT_GAP = 40
TOON_FIT_BOTTOM = TOON_CAPTION_TOP - TOON_SUBJECT_GAP
TOON_SUBJECT_MAX_SHARE = (0.45, 0.85)
TOON_UPPER = ("sky", "horizon", "on_water")
TOON_STAGGER_GAP = 30
# fit grows or shrinks the layout (place heights x TOON_FIT_SIZE, min and max) toward TOON_FIT_FILL of the
# region's height, at most TOON_FIT_TRIES times, and centres it. New (writer-retry plan, wave 6): after fit
# the laid-out subjects fill at least TOON_FILL_MIN of the region's height or of TOON_X_RANGE's width, or
# the scene is refused. Not in the spike; set under the spike's FIT_FILL so a width-capped row passes.
# Calibrated on the sample-65s and paint-demo dry builds (glyphs and the test blobs): every fitted scene's
# better axis is at least 0.68 (paint-demo "Ice shove", height 0.36, width 0.68). A grid scene is not fitted.
TOON_FIT_FILL = 0.95
TOON_FIT_SIZE = (0.5, 2.0)
TOON_FIT_TRIES = 6
TOON_FILL_MIN = 0.5
# In a counter scene the fit region starts TOON_FIT_PAD under the counter's clear line, so a pulsing,
# bobbing or tapping hero at fit size stays under the number and its label (spike FIT_PAD).
TOON_FIT_PAD = 40
# Motions (layout.state). A slider keeps TOON_SLIDE_ROOM of its span free on its right and stops with its
# front edge TOON_EDGE_PX inside TOON_X_RANGE at the scene's end; no trail (owner 2026-12-11). Entering
# motions (fall, rise) come from off frame over TOON_ENTERS seconds, TOON_FALL_PX and TOON_RISE_PX away.
# Periodic motions are (amplitude, period s): bob TOON_BOB (px) with tilt TOON_BOB_TILT (rad), pulse
# TOON_PULSE (scale share), sway TOON_SWAY (rad), drift TOON_DRIFT (x height, at most the room left in
# TOON_X_RANGE); shake is TOON_SHAKE_PX at TOON_SHAKE_HZ across and TOON_SHAKE_Y_PX at TOON_SHAKE_Y_HZ up.
# Appear grows over TOON_APPEAR_S with a TOON_APPEAR_OVERSHOOT bump. A crack grows over TOON_CRACK_GROW_S,
# then its piece tilts TOON_CRACK_TILT rad and drops up to TOON_CRACK_DROP x height over TOON_CRACK_DROP_S.
TOON_SLIDES = ("slide", "shove")
TOON_SLIDE_ROOM = 0.3
TOON_EDGE_PX = 30
TOON_ENTERS = {"fall": 1.0, "rise": 1.2}
TOON_FALL_PX, TOON_RISE_PX = 600, 400
TOON_APPEAR_S, TOON_APPEAR_OVERSHOOT = 0.4, 0.08
TOON_BOB, TOON_BOB_TILT = (6.0, 1.6), (0.035, 2.1)
TOON_PULSE = (0.08, 1.2)
TOON_SWAY = (0.1, 1.8)
TOON_DRIFT = (0.12, 4.0)
TOON_SHAKE_PX, TOON_SHAKE_HZ = 5, 13
TOON_SHAKE_Y_PX, TOON_SHAKE_Y_HZ = 3, 17
TOON_CRACK_GROW_S, TOON_CRACK_DROP_S, TOON_CRACK_TILT = 0.8, 1.4, 0.45
TOON_CRACK_DROP = 1.1
# New motions (owner T8, 2026-12-12). tap: the instance leans TOON_TAP_TILT rad about its foot, peaking at
# each knock and level TOON_TAP_HALF_S either side; knocks start on the cue, TOON_TAP_S apart, one per count
# (a "counter" scene's whole-number value up to TOON_TAP_KNOCKS_MAX, else one) and none at or after the
# next beat. spin: one turn about the instance's centre every TOON_SPIN_S. colour: the instance turns
# accent on the cue with an appear-like TOON_COLOUR_POP scale bump over TOON_COLOUR_S (only an object).
TOON_TAP_TILT, TOON_TAP_HALF_S, TOON_TAP_S = 0.12, 0.15, 0.5
TOON_TAP_KNOCKS_MAX = 12
TOON_SPIN_S = 3.0
TOON_COLOUR_POP, TOON_COLOUR_S = 0.08, 0.4
# Camera shots (layout.shots_for, settle). A gap over TOON_SHOT_MAX_S between cuts gets automatic shots. A
# detail zooms up to TOON_DETAIL_Z, a follow up to TOON_FOLLOW_Z (damped, time constant TOON_FOLLOW_TAU s), a
# pull_out eases home over TOON_PULL_S of motion; a shot that cannot keep its subject whole and clear
# retries TOON_ZOOM_STEP wider. A camera samples motion TOON_MOVE_DT s ahead; changes under TOON_MOVE_EPS
# (State.key units) are still.
TOON_SHOT_MAX_S = 3.5
TOON_DETAIL_Z, TOON_FOLLOW_Z, TOON_FOLLOW_TAU, TOON_PULL_S = 2.4, 1.6, 0.35, 2.0
TOON_ZOOM_STEP = 0.9
TOON_MOVE_DT, TOON_MOVE_EPS = 0.3, 0.5
# Globe locator (toon/globe.py). Natural Earth outlines in GEO_WORLD_PATH, coordinates in 1/GEO_UNITS_PER_DEG
# degrees. The globe shows GLOBE_S: it spins GLOBE_SPIN_S from GLOBE_SPIN_FROM (lon offset east of the
# place, start lat), lights the country at GLOBE_COUNTRY_AT and a state at GLOBE_STATE_AT (its country's
# state outlines GLOBE_STATE_LEAD_S earlier, the country at GLOBE_UNDER_STATE_ALPHA), then zooms over
# GLOBE_ZOOM_S from GLOBE_ZOOM_AT until the place is about GLOBE_VIEW_HALF_PX either side of its centre,
# within GLOBE_ZOOM. GLOBE_R0 is the radius before the zoom. Ring points within GLOBE_POLE_LAT of a pole
# or on the 180 meridian are dropped from a ring round a pole (Antarctica's seam spoke).
GEO_WORLD_PATH = "assets/geo/world.json"
GEO_UNITS_PER_DEG = 10
GLOBE_S = 3.4
GLOBE_SPIN_S = 1.2
GLOBE_SPIN_FROM = (110.0, 15.0)
GLOBE_COUNTRY_AT = 1.25
GLOBE_STATE_AT = 1.6
GLOBE_STATE_LEAD_S = 0.5
GLOBE_UNDER_STATE_ALPHA = 0x80  # ASS alpha: 0 opaque, 255 clear
GLOBE_ZOOM_AT = 2.0
GLOBE_ZOOM_S = 1.2
GLOBE_R0 = 360  # px: the disc fills the middle of the frame, inside the safe width
GLOBE_VIEW_HALF_PX = 380
GLOBE_ZOOM = (1.5, 9.0)  # (min, max): a place too big to frame still gets a visible zoom in
GLOBE_RADIUS_DEG = (2.0, 89.0)  # a place's angular radius is clamped into this
GLOBE_POLE_LAT = 89.9
GLOBE_DISC_PTS = 64
# An ocean (a marine area) has straight Natural Earth edges, so its highlight is GLOBE_MARINE_RINGS evenly
# spaced nested caps round its area-weighted middle (sampled on a GLOBE_GRID_DEG grid), the outer one
# holding GLOBE_CAP_SHARE of its area, each GLOBE_CAP_PTS points at ASS fill alpha GLOBE_MARINE_ALPHA
# (about 0.1 opacity) and blurred by GLOBE_MARINE_SOFT ring gaps on screen. Its zoom stops with
# GLOBE_SHORE_DEG of globe past the outer cap in view, so a coast shows, and is at least
# GLOBE_MARINE_MIN_ZOOM.
GLOBE_GRID_DEG = 1.0
GLOBE_CAP_SHARE = 0.6
GLOBE_MARINE_RINGS = 10
GLOBE_CAP_PTS = 120
GLOBE_MARINE_ALPHA = 0xE6
GLOBE_MARINE_SOFT = 2.5
GLOBE_SHORE_DEG = 12.0
GLOBE_MARINE_MIN_ZOOM = 1.3
# Effects (toon/effects.py): backdrop lines, particles, rings, the flip calendar and ice, the spike's
# render.py at e2c22e7 with its inline numbers named. Layers: under.ass (under the sprites) and over.ass
# (over them); the slide trail's layer is gone with the trail (owner 2026-12-11).
TOON_UNDER_LAYER = {"ground": 1, "grid": 2, "ice": 3, "ice_moving": 4, "ice_line": 5, "ring": 6}
TOON_OVER_LAYER = {
    "part": 1, "ring": 2, "globe_bg": 3, "globe": 4, "globe_mask": 5,
    "cal": 6, "cal_text": 7, "cal_flip": 8, "cal_flip_text": 9, "cal_rings": 10,
}
# Backdrop lines are TOON_LINE_PX wide x the camera zoom, at most TOON_LINE_MAX_PX (owner T3 2026-12-11: the
# spike's 7 px lines at 2.4 zoom were heavy). They stop TOON_LINE_CLEAR px short of the caption band and of a
# full-width band down to the headline's lowest box (owner T3: lines rose beside the headline at zoom), so no
# line shows beside the headline at any zoom. An outlined ellipse is a closed TOON_RING_PTS-point polyline.
TOON_LINE_PX = 3
TOON_LINE_MAX_PX = 5
TOON_LINE_CLEAR = 10
TOON_RING_PTS = 24
# Ground (world px). Water: a far shore TOON_SHORE (rise over TOON_WATER_Y, amplitude, period) from x
# TOON_SHORE_X (start, end, step), then wave rows from TOON_WATER_Y + TOON_WAVES[0] every TOON_WAVES[1] px,
# each starting at a random x in TOON_WAVE_X0, TOON_WAVE_LEN px long in TOON_WAVE_STEP px steps (amplitude,
# period TOON_WAVE_SINE). Land: a horizon line across TOON_GROUND_X, and TOON_GROUND_MARKS (plain, cracked)
# marks from TOON_MARK_BAND (under the horizon, over the frame bottom) in x TOON_MARK_X; a plain mark is a
# TOON_MARK_LEN px dash, a cracked one TOON_CRACK_MARK = (steps, x step, y step range).
TOON_SHORE = (40, 3.0, 50.0)
TOON_SHORE_X = (-60, 1160, 40)
TOON_WAVES = (90, 110)
TOON_WAVE_X0 = (-100.0, 500.0)
TOON_WAVE_LEN, TOON_WAVE_STEP = 700, 25
TOON_WAVE_SINE = (6.0, 32.0)
TOON_GROUND_X = (-60.0, 1140.0)
TOON_GROUND_MARKS = (18, 26)
TOON_MARK_X = (-50.0, 1130.0)
TOON_MARK_BAND = (30, 10)
TOON_MARK_LEN = 34
TOON_CRACK_MARK = (3, 110.0, (-14.0, 22.0))
# Particles (world px, s), between TOON_PART_PAD px under the headline and over the frame bottom. Wind:
# TOON_WIND = (count, wrap width, speed range, dash from, dash to, lowest y) dashes.
# Snow and dust: TOON_FLAKES flakes, each (fall px/s, side px/s, radius), swaying TOON_FLAKE_SWAY (px,
# rad/s, phase spread). Bubbles: TOON_BUBBLES = (count, radius range, rise px/s), swaying TOON_BUBBLE_SWAY,
# from TOON_BUBBLE_FLOOR under the water line (over water). Splash: TOON_SPLASH = (drops, spread px, speed
# range, cycle s, gravity px/s2, px a drop may fall below its source, radius, seed).
TOON_PART_PAD = 20
TOON_WIND = (18, 1300, (380.0, 620.0), 110, 40, 1150)
TOON_FLAKES = {"snow": (70, 18, 5), "dust": (-12, 70, 3)}
TOON_FLAKE_COUNT = 60
TOON_FLAKE_SWAY = (12, 3, 6)
TOON_BUBBLES = (30, (5.0, 10.0), 90)
TOON_BUBBLE_SWAY = (8, 4, 9)
TOON_BUBBLE_FLOOR = 20
TOON_SPLASH = (30, 170, (260.0, 420.0), 1.2, 450, 10, 5, 7)
# Expanding rings (ripples, spreads): TOON_RING_W px lines, TOON_RING_N to a source evenly spaced, fading
# through TOON_RING_FADES (ASS alpha) as they grow, only as far as the source's room (frame edges, cut
# boxes, half the way to the next source), TOON_RING_GAP px short, so a ring is never cut.
TOON_RING_W, TOON_RING_N, TOON_RING_GAP = 2, 3, 12
TOON_RING_FADES = ("20", "60", "A0", "D8")
# Flip calendar: a page TOON_CAL_SIZE (w, h) with a TOON_CAL_HEAD px accent header, the year at
# TOON_CAL_YEAR_SIZE and the month at TOON_CAL_MONTH_SIZE (x scale), two hinge holes TOON_CAL_HOLE (radius,
# points) a quarter width either side of the middle. It counts TOON_CAL_STEPS years (months, for a month
# and year) up to the spoken date, a page every TOON_CAL_STEP_S (down to 2 frames when the scene starts too
# close to the word). Placement (toon/scene.py): a scale in TOON_CAL_SCALES, TOON_CAL_GAP px clear, tried
# down in TOON_CAL_Y_STEP px steps, held TOON_CAL_HOLD_S.
TOON_MONTHS = (
    "january", "february", "march", "april", "may", "june",
    "july", "august", "september", "october", "november", "december",
)
TOON_CAL_SIZE, TOON_CAL_HEAD, TOON_CAL_YEAR_SIZE, TOON_CAL_MONTH_SIZE = (200, 190), 48, 72, 28
TOON_CAL_HOLE = (9, 10)
TOON_CAL_SCALES, TOON_CAL_GAP, TOON_CAL_Y_STEP = (1.0, 0.85, 0.7, 0.6), 20, 10
TOON_CAL_STEPS, TOON_CAL_STEP_S, TOON_CAL_HOLD_S = 8, 0.1, 2.2
# Ice: a TOON_RGB["ice"] sheet at ASS alpha TOON_ICE_ALPHA across TOON_ICE_X, from the horizon to
# TOON_WORLD_BOTTOM. Cracks run TOON_ICE_CRACK_PTS points down, jittered TOON_ICE_JITTER px, between ground
# instances further apart than TOON_ICE_CUT_GAP x the widest, then every max(TOON_ICE_PANEL_MIN,
# TOON_ICE_PITCH x widest) px out to TOON_ICE_X. A panel wider than TOON_GLINT_MIN on screen gets
# TOON_GLINTS glints (TOON_GLINT_INSET: x from the left, x from the right, y under the horizon, y over the
# frame bottom), each a TOON_GLINT_VEC stroke in TOON_ICE_GLINT. A collar (an ice lens over a ground
# instance's foot) is TOON_ICE_COLLAR x its height.
TOON_ICE_ALPHA = "60"
TOON_ICE_GLINT = "FFFFFF"
TOON_ICE_X = (-200.0, WIDTH + 200.0)
TOON_ICE_PANEL_MIN, TOON_ICE_PITCH, TOON_ICE_CUT_GAP = 180.0, 1.3, 0.6
TOON_ICE_JITTER, TOON_ICE_CRACK_PTS = 18.0, 8
TOON_ICE_COLLAR = 0.07
TOON_GLINTS, TOON_GLINT_MIN = 2, 80
TOON_GLINT_INSET = (20, 40, 40, 60)
TOON_GLINT_VEC = (22, -12)
# Scene (toon/scene.py), the spike's render.py at e2c22e7 with its inline numbers named. The headline is the
# statement in capitals at up to TOON_HEADLINE_SIZE, outlined TOON_HEAD_BORD px in the background colour;
# with no counter the subjects start TOON_HEAD_GAP under its lowest box. A counter shows TOON_COUNTER_DELAY_S
# into the scene (or on its cue): the number at TOON_COUNTER_POS, TOON_COUNTER_SIZE px, the label under it at
# TOON_COUNTER_LABEL_POS (up to TOON_COUNTER_LABEL_SIZE px, at most TOON_COUNTER_LABEL_W wide, outlined
# TOON_LABEL_BORD px), and the subjects start under TOON_COUNTER_CLEAR_Y. In a grid scene the label sits
# beside the number, TOON_ROW_GAP px apart, and the grid starts TOON_GRID_GAP under the number's box with its
# halo. The spike's halo was max(glow, OVERLAY_HALO_BLUR) = 10; palette A has no glow, so it is
# OVERLAY_HALO_BLUR and TOON_GRID_COUNTER_CLEAR_Y is 2 px higher than the spike's.
TOON_HEADLINE_SIZE = 76
TOON_HEAD_BORD, TOON_LABEL_BORD = 5, 3
TOON_HEAD_GAP = 30
TOON_COUNTER_POS, TOON_COUNTER_SIZE, TOON_COUNTER_DELAY_S = (540, 560), 170, 0.4
TOON_COUNTER_LABEL_POS, TOON_COUNTER_LABEL_SIZE, TOON_COUNTER_LABEL_W = (540, 702), 44, 820
TOON_COUNTER_CLEAR_Y = 740
TOON_ROW_GAP, TOON_GRID_GAP = 40, 10
TOON_NUMBER_HALF_H = TOON_COUNTER_SIZE * TOON_CAP_LINE / 2 + OVERLAY_HALO_BLUR
TOON_GRID_COUNTER_CLEAR_Y = TOON_COUNTER_POS[1] + TOON_NUMBER_HALF_H + TOON_GRID_GAP
# A grid: cells on a pitch that fits the cols across TOON_X_RANGE and the rows (TOON_GRID_ROOM_PX short)
# from the top line to TOON_SUBJECT_BOTTOM; a cell is TOON_GRID_CELL of the pitch, its icon's longer side
# TOON_GRID_ICON of the cell, its outline TOON_GRID_OUTLINE_PX. The filled cells turn accent one by one
# over TOON_GRID_FILL_SHARE of the time from the counter to the scene's end, at least TOON_GRID_FILL_MIN_S.
TOON_GRID_CELL, TOON_GRID_ICON, TOON_GRID_ROOM_PX, TOON_GRID_OUTLINE_PX = 0.9, 0.88, 10, 2
TOON_GRID_FILL_SHARE, TOON_GRID_FILL_MIN_S = 0.7, 0.5
# THEORY shows at TOON_THEORY_POS, TOON_THEORY_SIZE px, spacing TOON_THEORY_SPACING, while a ghost does.
TOON_THEORY_POS, TOON_THEORY_SIZE, TOON_THEORY_SPACING = (790, 530), 46, 8
# Ripples: rings from the ends of what floats (else TOON_RIPPLE_N spots across TOON_X_RANGE) at most
# TOON_RIPPLE_RX world px, a ring's ry TOON_RIPPLE_RY x its rx and its inner rx TOON_RIPPLE_INNER x the
# largest, one cycle each TOON_RIPPLE_S, source j phased j x TOON_RIPPLE_PHASE. A spread: rings up to
# TOON_SPREAD_R x the instance height, from a quarter of its body's longer side, one cycle each TOON_SPREAD_S.
TOON_RIPPLE_N, TOON_RIPPLE_RX, TOON_RIPPLE_RY, TOON_RIPPLE_S = 3, 130.0, 0.18, 2.4
TOON_RIPPLE_INNER, TOON_RIPPLE_PHASE = 0.1, 1 / 7
TOON_SPREAD_R, TOON_SPREAD_S = 1.9, 1.8
# A splash shows for TOON_SPLASH_S after a crack piece starts to drop into water, from TOON_SPLASH_X of
# the sprite's width (x its height scale) right of the instance. On ice, a collar lens over each ground
# foot: TOON_COLLAR_RX x the foot width wide, TOON_ICE_COLLAR x height tall, lifted TOON_COLLAR_LIFT x its
# ry, TOON_COLLAR_PTS points.
TOON_SPLASH_S, TOON_SPLASH_X = 1.6, 0.25
TOON_COLLAR_RX, TOON_COLLAR_LIFT, TOON_COLLAR_PTS = 0.6, 0.4, 12
# The globe zooms inside a round window between the text over it and the caption band, TOON_LINE_CLEAR px
# clear; a mask over the rest of the frame (TOON_GLOBE_MASK_PAD px past its edges) has the window's
# TOON_GLOBE_RIM_PTS-point rim as its edge. Land, country and state outlines are TOON_GLOBE_EDGE_PX.
TOON_GLOBE_RIM_PTS, TOON_GLOBE_MASK_PAD, TOON_GLOBE_EDGE_PX = 96, 20, 1.5
# While a crack piece still tilts and drops, the camera shakes (x px, x rad/s, y px, y rad/s): sines of t.
TOON_CRACK_SHAKE = (4, 71, 3, 53)
# A dry build (Workflow A's validate job, the golden plans) times word i at i x TOON_DRY_WORD_S and ends
# the voice TOON_DRY_TAIL_S after the last word (spike FAKE_WORD_S).
TOON_DRY_WORD_S, TOON_DRY_TAIL_S = 0.42, 0.5
# Checks (toon/checks.py), the spike's render.py at e2c22e7 with its inline numbers named. A line may enter
# a text box by TOON_LINE_ALLOW px. Between two frames of one shot the camera has moved when |dz| x
# TOON_CAM_ZOOM_WEIGHT + |dcx| + |dcy| is over TOON_CAM_EPS; then some subject must have moved in the
# TOON_STILL_LOOKBACK_S before it. A pull_out or follow needs its target moving in its first
# TOON_STILL_LOOKBACK_S.
TOON_LINE_ALLOW = 4
TOON_CAM_EPS, TOON_CAM_ZOOM_WEIGHT = 1.0, 500
TOON_STILL_LOOKBACK_S = 0.5
# Sprite layer and compose (toon/layer.py, render/compose.py). A standing subject (a place in
# TOON_SHADOW_PLACES, not a ghost, not in a grid) gets a soft shadow TOON_SHADOW_W x its foot width. A toon
# caption is outlined TOON_CAP_BORD px in the background colour (spike CAP_BORD). A tap knock is a sine of
# TOON_KNOCK_HZ that decays as exp(-dt / TOON_KNOCK_DECAY_S), cut off TOON_KNOCK_S after its time, at
# amplitude TOON_KNOCK_GAIN, mixed under the voice before loudnorm (owner T8: synthesised, no asset).
TOON_SHADOW_W = 1.3
TOON_SHADOW_PLACES = ("horizon", "ground", "on_water")
TOON_CAP_BORD = 4
TOON_KNOCK_HZ, TOON_KNOCK_DECAY_S, TOON_KNOCK_S, TOON_KNOCK_GAIN = 140, 0.04, 0.15, 0.5

# Shot look (Phase 3h, p3h-contracts; owner G1 2026-12-19). From the PALETTE and TUNE blocks of
# spike/shots/look.py and spike/act/look.py, unified: cartoon base, flat fills with outlines, a hard
# drop shadow, a vignette and grain. No glow anywhere (deleted, not a zero knob). Colours are RGB
# tuples. Where the two spikes disagreed the value is marked; the owner may change any of them.
# A setting retints the background gradient (centre colour, edge colour) for a whole video; "sea" is
# the approved style 4a. The other three keep its value range (owner to confirm at visual QA).
LOOK_SETTINGS = {
    "sea": ((24, 92, 124), (6, 24, 52)),
    "ice": ((44, 104, 138), (10, 30, 58)),
    "space": ((34, 46, 104), (6, 8, 30)),
    "land": ((34, 96, 98), (8, 30, 38)),
}
LOOK_RGB = {
    "line": (14, 16, 30),  # sprite ink and every outline
    "xray": (8, 22, 48),  # the x-ray fill and the map sea
    "scan": (90, 250, 220),  # the x-ray scan line
    "text": (255, 255, 255),  # outlined map highlight, stickman skin and coat
    "hot": (255, 200, 70),  # the question mark
    "stroke": (10, 12, 24),  # mark outlines
    "dust": (255, 210, 140),
    "shadow": (0, 0, 0),
    "alert": (236, 84, 72),  # the cross mark and the strike-through
    "cloth": (40, 128, 176),  # act outfits and stage blue
}
# Two-stop sprite fills (light, dark), laid at LOOK_RAMP_DEG across the sprite. Only the keyed
# silhouette and the line mask of a sprite are kept, so every sprite shares the look. gold, rock and
# ice are the spikes'; red and wood are new (owner to confirm).
LOOK_TINTS = {
    "gold": ((255, 214, 84), (214, 112, 20)),
    "rock": ((168, 158, 176), (70, 62, 92)),
    "ice": ((150, 208, 244), (244, 251, 255)),
    "red": ((236, 84, 72), (150, 30, 36)),
    "wood": ((200, 146, 92), (110, 66, 34)),
}
LOOK_LAND = ((206, 228, 168), (96, 158, 124))  # map land (light), sea is LOOK_RGB["xray"] (dark)
LOOK_RAMP_DEG = 30
# Background gradient and vignette both reach full strength LOOK_FALLOFF of the frame from the centre
# (the gradient about TOON_FOCUS, the vignette about the frame centre); the vignette darkens by up to
# LOOK_VIGNETTE (shots spike 0.25, act spike 0.22: 0.25 kept).
LOOK_FALLOFF = 0.75
LOOK_VIGNETTE = 0.25
# Hard shadow: the layer's alpha moved (dx, dy) px, darkening by LOOK_SHADOW_ALPHA (shots spike 90/255,
# act spike 0.4 literal: 0.4 kept). No blur.
LOOK_SHADOW_PX = (22, 32)
LOOK_SHADOW_ALPHA = 0.4
# Grain: one noise plane (sigma LOOK_GRAIN, 0 to 255) added equally to R, G and B, cut from a fixed
# table of LOOK_NOISE_SEED at an offset (0 to LOOK_NOISE_MARGIN px) seeded from the frame index, so a
# frame is a pure function of its time.
LOOK_GRAIN = 3.0
LOOK_NOISE_SEED = 7
LOOK_NOISE_MARGIN = 64
# Dust: off by default, a per-shot option on plain backgrounds (hero, xray), drawn behind the subject.
# LOOK_DUST_COUNT motes of a radius in LOOK_DUST_RADIUS px rising at a speed in LOOK_DUST_SPEED px/s,
# placed by LOOK_DUST_SEED.
LOOK_DUST_COUNT = 70
LOOK_DUST_RADIUS = (2.0, 6.0)
LOOK_DUST_SPEED = (20.0, 70.0)
LOOK_DUST_SEED = 4

# Shot library (Phase 3h). A beat is one or more whole sentences of hook and scenes
# (validate.sentence_pauses), joined while shorter than BEAT_MIN_S at TOON_DRY_WORD_S a word; the hook's
# sentences are never joined, so a hook beat can be about 1 s. Every shot
# enters over SHOT_ENTER_S (back-ease pop) and pushes in by SHOT_PUSH of its size per second. The push ends
# inside SHOT_SUBJECT_BOX px (w, h), centred on SHOT_FOCUS: the rows from SAFE_TOP_PX to TOON_FIT_BOTTOM, so
# the hard shadow too stays off a two-line caption however long the beat is.
BEAT_MIN_S = 2.0
SHOT_ENTER_S = 0.45
SHOT_PUSH = 0.03
SHOT_FOCUS = (TOON_FOCUS[0], (SAFE_TOP_PX + TOON_FIT_BOTTOM) / 2)
SHOT_SUBJECT_BOX = (780.0, TOON_FIT_BOTTOM - SAFE_TOP_PX)
SHOT_TEXT_MAX_CHARS = 24  # number, start and end of a shot
SHOT_MANY_MAX = 40  # the most copies a many shot may ask for; validate rejects more, nothing clamps
SHOT_MARK_AT_S, SHOT_MARK_SIZE = 0.8, 130.0  # hero mark pop-in time; px per glyph unit
# (start, end) after the cut. The shell enters whole and the scan alone shows the inner subject;
# SHOT_XRAY_CLOSE_S goes with p3i-retire-tests.
SHOT_XRAY_CLOSE_S, SHOT_XRAY_SCAN_S = (0.0, 0.5), (1.9, 3.0)
SHOT_XRAY_INNER_SHARE = 0.45  # xray, crack: the hidden subject fits this share of the outer one's w and h
SHOT_PAIR_GAP = 60.0  # px between the two subjects of versus and cause
SHOT_CAUSE_ARROW_S = (0.6, 1.1)  # the arrow grows, then the effect enters
SHOT_STRIKE_AT_S = 0.9  # versus: the struck side is crossed out
SHOT_TRAVEL_PX_S = 260.0  # travel: the world slides past at this speed
SHOT_DETAIL_ZOOM = 1.6  # detail: zoom on the focus part; about 2x a painted sprite's size (580 to 900 px)
SHOT_CRACK_S = (0.5, 1.6)  # crack: the split opens over this span
SHOT_TEXT_SIZE = 150  # px, ASS font size of a many number and a timeline year
SHOT_ENTER_FALL_PX = 170.0  # a subject drops this far as it pops in (look.pop)
SHOT_MARK_OFFSET = (290.0, -270.0)  # hero mark from SHOT_FOCUS, px: over the subject's top right corner
SHOT_GLYPH_STROKE, SHOT_GLYPH_OUTLINE = 0.27, 0.14  # glyph stroke, outline's extra width; per glyph unit
SHOT_MANY_FIT = 0.9  # many: a copy's width as a share of its grid cell fit
SHOT_VERSUS_FIT = 0.95  # versus: a side's width as a share of its half at the end of the push
SHOT_CROSS_SHARE = 0.6  # versus: the cross-out's size as a share of the struck subject's smaller side
SHOT_CAUSE_ARROW_ROOM = 170.0  # cause: px between the two slots for the arrow (plus SHOT_PAIR_GAP each side)
SHOT_CAUSE_HEAD = 85.0  # cause: arrow head size in px per glyph unit, when fully grown
# Every SHOT_* span ends by SHOT_REVEAL_S on the shot clock (look.shot_time), which runs faster in a beat
# shorter than SHOT_REVEAL_S / CRITIC_FRAME_AT, so the critic frame always shows the finished reveal.
SHOT_REVEAL_S = 3.0
# Text (timeline years, a many number) is ASS over the numpy frames, drawn by libass in compose, so
# grain and vignette do not touch it, as with captions.

# Act shot: a code-drawn stickman (spike/act). The figure stands on ACT_GROUND at ACT_CENTRE_X; the
# stage scrolls past at ACT_SPEED px/s for the moving poses, ACT_STRIDE px per leg cycle; a pose change
# blends over ACT_BLEND_S; ACT_OUTLINE_PX is the outline half-width. The ground is TOON_SUBJECT_GAP over a
# two-line caption, so no pose, run puffs included, reaches the captions.
ACT_GROUND, ACT_CENTRE_X, ACT_OUTLINE_PX = int(TOON_FIT_BOTTOM), 540, 6
ACT_SPEED = {"walk": 150.0, "carry": 110.0, "run": 430.0}
ACT_STRIDE, ACT_BLEND_S = 260.0, 0.25
# Moving shots (shots/moving.py). SHOT_LINE_PX is the spike's rim width, used for the timeline page
# outline, the globe rim and the xray scan bar; SHOT_GLOBE_LINE_PX (land, lit place) are the globe's
# inner outlines, the lit one wide enough to leave fully opaque text pixels. A marine place lays
# GLOBE_MARINE_RINGS caps at SHOT_GLOBE_CAP_ALPHA each. The timeline page flips over SHOT_FLIP_S
# (start, end) on the shot clock.
SHOT_LINE_PX = 2 * ACT_OUTLINE_PX
SHOT_GLOBE_LINE_PX = (2, 4)
SHOT_GLOBE_CAP_ALPHA = 0.28
SHOT_FLIP_S = (1.5, 2.4)
# Timeline ruler: SHOT_RULER_W px wide about SHOT_FOCUS's x, its line at SHOT_RULER_Y (alone, under a
# subject). SHOT_RULER_TICKS even ticks hang SHOT_RULER_TICK_PX under it and carry no years; the years stand
# under the ticks. A marker SHOT_RULER_MARKER_PX high stands on the line and slides over SHOT_RULER_SLIDE_S
# (shot clock) from the first of SHOT_RULER_STOPS to the last (shares of the width), or for a single date
# from the left end to the middle. Years outside SHOT_YEAR_RANGE (BC is negative) are not dates.
SHOT_RULER_W = 2 * (SAFE_RIGHT_PX - SHOT_FOCUS[0])
SHOT_RULER_Y = (SHOT_FOCUS[1], TOON_FIT_BOTTOM - 230)
SHOT_RULER_STOPS = (0.25, 0.75)
SHOT_RULER_TICKS, SHOT_RULER_TICK_PX, SHOT_RULER_MARKER_PX = 13, 36, 90
SHOT_RULER_SLIDE_S = (0.9, 2.2)
SHOT_YEAR_RANGE = (-12_000, 2100)

# Whiteboard look B9 (Phase 3i; rules in docs/DESIGN.md). Colours and pen numbers are the owner-approved
# spike's (spike/toon/b9/sample.py on branch spike/b9-sample) unless a comment says otherwise. RGB tuples.
BOARD_PAPER, BOARD_INK, BOARD_ACCENT = (251, 252, 251), (22, 22, 24), (164, 30, 52)
# A pen line is resampled every BOARD_WOBBLE_STEP_PX and the added points shaken by a sigma of
# BOARD_WOBBLE_PX. On screen a line is never under BOARD_LINE_MIN_PX, nor over BOARD_LINE_MAX_SCALE x its
# own width however close the camera is.
BOARD_WOBBLE_STEP_PX, BOARD_WOBBLE_PX = 45.0, 2.2
BOARD_LINE_MIN_PX, BOARD_LINE_MAX_SCALE = 1.6, 2.2
# Captions: one line whose row starts at BOARD_CAPTION_TOP, laid over the full-screen drawing with no bare
# band and no fade (owner, 2026-12-27). It stays readable over paper and over solid ink alike because
# it is dark text with a BOARD_CAPTION_OUTLINE_PX outline in BOARD_CAPTION_OUTLINE_RGB (the spike's
# style D). The row ends at SAFE_BOTTOM_PX, under which the platforms put their own text.
BOARD_CAPTION_SIZE, BOARD_CAPTION_RGB = 64, (34, 34, 34)
BOARD_CAPTION_OUTLINE_PX, BOARD_CAPTION_OUTLINE_RGB = 8, (255, 255, 255)
BOARD_CAPTION_TOP = SAFE_BOTTOM_PX - 2 * BOARD_CAPTION_SIZE
# The screen point the camera's target stands on: the middle of the frame between the safe top and the
# caption's row, so the subject is not under the caption.
BOARD_FOCUS = (WIDTH / 2, (SAFE_TOP_PX + BOARD_CAPTION_TOP) / 2)
# An object drawn from its painting (board/trace.py): the pen draws the outline for BOARD_RIM_SHARE of the
# time, then the inner lines; the colour comes in at BOARD_TINT_SHARE. Judged beside the figure on
# clever-hans' horse and the mechanical-turk cabinet, 2026-12-26 (.harness/handoffs/p3i-plan.md).
BOARD_RIM_SHARE, BOARD_TINT_SHARE = 0.35, 0.8
BOARD_RIM_PX, BOARD_DETAIL_PX = 6.0, 3.0
# The channel's name (owner, 2026-12-27), printed inside the scene, one word a line, on a large surface of a
# scenery set (docs/DESIGN.md), never on a figure or as an overlay. It counts as legible when it is whole,
# uncovered and lettered at least BOARD_NAME_MIN_PX high on screen (at phone size 24 px reads easily and
# 16 px does not) for BOARD_NAME_HOLD_S, on at most BOARD_NAME_MAX_SURFACES sets a video. Hold is a
# proposal until gate G2.
CHANNEL_NAME = "dailymysteriesexplained"
CHANNEL_PRINT = ("DAILY", "MYSTERIES", "EXPLAINED")
BOARD_NAME_MIN_PX = 24
BOARD_NAME_HOLD_S, BOARD_NAME_MAX_SURFACES = 1.0, 2
# Tracing, measured on 49 painted sprites in queue/images (2026-12-26): about 300 to 6,600 points
# each. Sprites that pass the key check match 0.77 to 0.99, except a journal page of made-up print
# (0.52), which is what TRACE_MATCH_MIN refuses.
TRACE_TOLERANCE_PX, TRACE_RING_MIN_PX2 = 0.75, 12.0
TRACE_MATCH_MIN = 0.7
TRACE_POINTS_MAX = 12_000
# The drawing library (board/figure.py, props.py, globe.py, scenery/; p3i-library-contracts). The pen's work
# on a drawing takes BOARD_REVEAL_S on the reveal clock (types.reveal), about the spike's two-row calendar.
# BOARD_POINTS_MAX bounds the points of one drawing, so the paint time does: the plan measured 0.1 to 0.5 s a
# frame for a traced object of up to 6,600 points on one core, against about 3.7 s a frame.
BOARD_REVEAL_S = 1.2
BOARD_POINTS_MAX = 12_000
# The muted palette every object, outfit and set takes its flat colours from (docs/DESIGN.md), beside
# BOARD_PAPER, BOARD_INK and BOARD_ACCENT. The spike's colours; ice to window added for the other sets.
BOARD_PALETTE: dict[str, tuple[int, int, int]] = {
    "white": (255, 255, 255), "skin": (255, 236, 214), "bronze": (214, 160, 80), "brass": (206, 160, 84),
    "brass_dark": (176, 130, 62), "wood": (190, 148, 104), "plank": (146, 108, 72), "hole": (70, 56, 44),
    "sand": (236, 218, 174), "sand_dark": (176, 148, 108), "stone": (170, 166, 160), "rock": (214, 208, 200),
    "crust": (160, 164, 140), "moss": (112, 124, 96), "clay": (198, 112, 74), "sea": (40, 110, 160),
    "weed": (62, 134, 86), "coral": (224, 110, 120), "starfish": (236, 140, 72), "sail": (240, 232, 208),
    "fish_orange": (242, 156, 62), "fish_blue": (86, 152, 196), "grey": (130, 130, 134),
    "lilac": (168, 158, 176), "navy": (92, 84, 116), "leather": (176, 112, 40), "blue": (52, 96, 150),
    "charcoal": (40, 40, 46), "slate": (70, 70, 80), "globe_sea": (232, 242, 248),
    "globe_land": (240, 236, 224), "ice": (214, 234, 244), "snow": (246, 248, 250), "brick": (176, 92, 72),
    "plaster": (232, 222, 200), "asphalt": (120, 120, 126), "sky": (214, 232, 244), "grass": (150, 186, 110),
    "leaf": (96, 150, 80), "glass": (180, 210, 226),
}
# The figure: in every second of its beat some joint moves at least BOARD_MOVE_SHARE of its height. A walk
# or carry covers BOARD_WALK_SPAN heights at BOARD_WALK_SPEED heights a second, then acts on the spot.
BOARD_MOVE_SHARE = 0.05
BOARD_WALK_SPAN, BOARD_WALK_SPEED = 1.5, 0.8
# A calendar page is BOARD_CAL_ASPECT as high as it is wide (the spike's 340 x 300), and a year is
# lettered at least BOARD_CAL_TEXT_MIN of the page's height.
BOARD_CAL_ASPECT, BOARD_CAL_TEXT_MIN = 0.88, 0.1
# A scenery set leaves a free box in each station, at least BOARD_FREE_SHARE of the station's width and of
# the set's height, and has at least BOARD_SET_DEPTHS depths and BOARD_SET_COLOURS colours.
BOARD_FREE_SHARE = 0.4
BOARD_SET_DEPTHS, BOARD_SET_COLOURS = 3, 4
# The built scene (board/layout.py, checks.py; p3i-scene-contracts). A beat shows 1 to BOARD_THINGS_MAX
# things; one set spans at most BOARD_SET_STATIONS_MAX stations (scenery bounds its points up to 3). A
# named city is at least BOARD_PLACE_MIN_PX across on screen when framed (about 20x for Delhi, p3i-globe).
# No hard cut: from one frame to the next the view's centre moves at most BOARD_STEP_MAX of the seen
# width and the zoom changes by at most a factor BOARD_ZOOM_STEP_MAX. A smoothstep glide over one
# station (864 world px at zoom 1) in 0.6 s peaks near 0.08 of the width a frame; a 20x zoom at 1.08
# takes about 2 s. Proposals until gate G2.
BOARD_THINGS_MAX = 3
BOARD_SET_STATIONS_MAX = 3
BOARD_PLACE_MIN_PX = 40
BOARD_STEP_MAX, BOARD_ZOOM_STEP_MAX = 0.15, 1.08

# Shot render budget. The spikes measured 0.4 to 0.9 s a frame on one core (14 to 29 min for 65 s);
# frames are drawn by SHOTS_WORKERS processes (the runner has 4 cores) and the shot compose is allowed
# SHOTS_RENDER_TIMEOUT_S. The render jobs of render.yml and daily_publish.yml get at least
# RENDER_JOB_TIMEOUT_MIN (voice, frames, QA). A worker's error is cut to SHOTS_ERROR_CHARS: it crosses the
# result pipe twice, at up to 4 bytes a character, and must fit one 4096 byte write.
SHOTS_WORKERS = 4
SHOTS_RENDER_TIMEOUT_S = 1800
SHOTS_ERROR_CHARS = 300
RENDER_JOB_TIMEOUT_MIN = 60
# The respec job (p3g-respec-guard) refuses the Gemini quota days of the writer's Workflow A runs,
# so the two never share one day's quota (lessons 2026-12-05). The quota day is the Pacific date:
# UTC minus GEMINI_QUOTA_LAG_HOURS (summer and winter time). The 06:00 UTC crons on Wednesday and
# Saturday land on Pacific Tuesday and Friday, and a late start on the UTC day itself, so all four
# are blocked. A time is refused when either lag lands on a blocked day. Python date.weekday()
# numbers: Tuesday, Wednesday, Friday, Saturday.
RESPEC_BLOCKED_WEEKDAYS = (1, 2, 4, 5)
GEMINI_QUOTA_LAG_HOURS = (7, 8)

# Golden render: frames extracted at these times for the visual-qa reviewer, plus one frame
# GOLDEN_END_OFFSET_S before the video ends. Fixed times stay below TIKTOK_SECONDS[0], so they fit
# every video that passes QA; the end frame covers the rest of a longer video.
GOLDEN_FRAME_TIMES_S = (1.0, 10.0, 20.0, 30.0, 40.0, 50.0, 60.0)
GOLDEN_END_OFFSET_S = 0.5
# Phase 3: a strip of frames GOLDEN_STRIP_STEP_S apart across the first scene change, and as many
# consecutive full-resolution frames from the middle of a scene, so visual QA can see motion.
GOLDEN_STRIP_FRAMES = 8
GOLDEN_STRIP_STEP_S = 0.25

# Scripts (Phase 2). Published-field caps (CSO P1-3, owner decision D6): title is YouTube's limit.
# Two Workflow A runs a week, Wednesday and Saturday (owner, 2026-12-04): 8 scripts against 7 videos.
SCRIPTS_PER_BATCH = 4
PUBLISH_LEAD_DAYS = 3  # the first script of a batch is due this many days after the run
TITLE_MAX_CHARS = 100
DESCRIPTION_MAX_CHARS = 1000
TAGS_MAX = 10
TAG_MAX_CHARS = 30
TAGS_TOTAL_MAX_CHARS = 500
# Size caps that keep a SCRIPTS_PER_BATCH-script PR body under PR_BODY_MAX_CHARS (arithmetic in
# tests/script/test_batch.py). TIKTOK_WORDS[1] words fit NARRATION_MAX_CHARS at up to
# 7.5 characters a word, space included.
SCENES_MAX = 10
NARRATION_MAX_CHARS = 1500  # narration_text(): hook, scenes and loop line
FACTS_PER_SOURCE_MAX = 10
FACT_TEXT_MAX_CHARS = 160
FACT_URL_MAX_CHARS = 100
REASON_MAX_CHARS = 120  # a flag or meaning-check reason, clipped by its producer
PR_BODY_MAX_CHARS = 60_000  # GitHub caps a PR body at 65536
# The paint report that open-pr appends to the batch body (p3g-paint-sprites). 32 sprite flags with
# long reasons can pass 5,000 characters, and 60,000 plus the report must stay under 65,536.
# Lowered from 5,000 at p3h-contracts to make room for the shots report (critic verdicts, "## Shots"),
# which open-pr appends too: body, both headings and both reports stay under 65,536.
PAINT_REPORT_MAX_CHARS = 3_000
SHOTS_REPORT_MAX_CHARS = 2_400

# Gemini (owner decision D5). Interactions API, read 2026-11-16 (PRD.md section 7). Writer and
# checker are different models; never a gemini-2.5-* or preview model. Model ids retire: someone
# checks the Gemini API deprecations page every few months (architecture.md section 7).
GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/interactions"
GEMINI_API_REVISION = "2026-05-20"  # Api-Revision header in the structured-output examples
WRITER_MODEL = "gemini-3.8-flash"
CHECKER_MODEL = "gemini-3.5-flash-lite"
CHECKER_TEMPERATURE = 0.0
SCRIPT_ATTEMPTS = 2  # write_script calls the batch makes per script: first try plus one retry
# Each script one first try plus one retry or line rewrite. The client retry can double each call
# into 2 HTTP requests, so 2 * a cap must fit the free tier's daily limit per model.
WRITER_MAX_CALLS_PER_BATCH = SCRIPTS_PER_BATCH * SCRIPT_ATTEMPTS
CHECKER_MAX_CALLS_PER_BATCH = SCRIPTS_PER_BATCH * SCRIPT_ATTEMPTS
GEMINI_FREE_DAILY_REQUESTS = 20  # the writer model's free-tier limit (HTTP 429 of the 2026-11-23 run)
# Sent as generation_config.thinking_level for the models listed; others get the API default. The
# writer's default (medium on gemini-3.8-flash) is the likely cause of its 120 s timeouts in run
# 47417689664. 3.8 Flash refuses "minimal" (HTTP 400); the checker already defaults to minimal.
GEMINI_THINKING_LEVELS = {WRITER_MODEL: "low"}
# Bounds each blocking socket operation (connect, each read), not the whole call. The response is
# not streamed, so in practice it bounds the time until Gemini answers.
GEMINI_TIMEOUT_S = 180  # owner O2 2026-12-12: toon spec answers took up to 114 s
GEMINI_RETRY_WAIT_S = 10  # wait before the single retry after HTTP 429, a 5xx or a timeout
# Scripts in a row left out by GeminiError before the batch stops; an outage would burn the quota.
GEMINI_MAX_CONSECUTIVE_ERRORS = 3
# Director and critic (Phase 3h). Never the writer model: the writer's 20 a day is spent by the batch.
# PENDING the owner's AI Studio dashboard numbers (PRD.md section 8): Google publishes no free limit
# for the checker model, so both share it for now and the caps are conservative. The director makes
# DIRECTOR_ATTEMPTS calls per script in the direct job (first try, one retry with the last rejection's
# reasons) and at most one redo per script after a critic fail: 3 calls, so up to 24 HTTP requests per
# run of 4 scripts with the client's retry. The critic makes one call per script per critic job, two
# jobs (first verdict, verdict after the redo): up to 16 HTTP. With the meaning check (up to 16), the
# checker model carries up to 56 HTTP requests on one Pacific day.
DIRECTOR_MODEL = CHECKER_MODEL
CRITIC_MODEL = CHECKER_MODEL
DIRECTOR_ATTEMPTS = 2
DIRECTOR_PROBLEMS_MAX = 8  # reasons of a rejected answer sent back with the retry
CRITIC_ATTEMPTS = 2  # verdicts per script: first, and one after the director's redo
DIRECTOR_MAX_CALLS_PER_BATCH = SCRIPTS_PER_BATCH * DIRECTOR_ATTEMPTS  # one direct job run
CRITIC_MAX_CALLS_PER_BATCH = SCRIPTS_PER_BATCH  # one critic job run (each run also allows one redo a script)
# Critic frames: one per beat at CRITIC_FRAME_AT of the beat (after the entrance), CRITIC_FRAME_W px wide
# JPEG (FFmpeg mjpeg -q:v, 2 best to 31 worst: the first of CRITIC_FRAME_JPEG_QUALITIES that fits), each
# at most CRITIC_FRAME_MAX_BYTES, sent at Gemini media resolution CRITIC_FRAME_RESOLUTION (280 tokens an
# image).
CRITIC_FRAME_AT = 0.7
CRITIC_FRAME_W = 540
CRITIC_FRAME_JPEG_QUALITIES = (4, 8, 16, 31)
CRITIC_FRAME_MAX_BYTES = 200_000
CRITIC_FRAME_RESOLUTION = "low"

# YouTube (Phase 4, owner decisions O1 to O3 of 2026-11-21). Data API v3 videos.insert, resumable
# upload, read 2026-11-21 (.harness/handoffs/p4-plan.md). One insert a day; no retry inside a run.
YOUTUBE_TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
YOUTUBE_UPLOAD_ENDPOINT = "https://www.googleapis.com/upload/youtube/v3/videos"
# The resumable session URL carries the access token, so it must be https on this host.
YOUTUBE_UPLOAD_HOST = "www.googleapis.com"
YOUTUBE_SCOPE = "https://www.googleapis.com/auth/youtube.upload"  # the only scope the token may hold
YOUTUBE_CATEGORY_ID = "27"  # Education; the owner may change it
YOUTUBE_PRIVACY = "public"
YOUTUBE_MADE_FOR_KIDS = False
YOUTUBE_SYNTHETIC_MEDIA = True  # O2: a realistic synthetic voice narrates real events
# F1: the channel never takes paid placements. Since the API revision of 2026-11-16 an unset value
# means "not declared free of paid placement", so it is sent on every insert.
YOUTUBE_PAID_PRODUCT_PLACEMENT = False
# O3: appended to every description after YOUTUBE_CREDIT_SEPARATOR. Names, not links, so it passes
# the published-field URL rule. F4: "or", since a video may credit only a public record.
YOUTUBE_CREDIT_LINE = ("Sources: Wikipedia (CC BY-SA 4.0) or public records. "
                       "Narrated with a synthetic voice.")
YOUTUBE_CREDIT_SEPARATOR = "\n\n"
# Owner decision 2026-12-07: visible hashtags. The line goes after the credit line, after another
# YOUTUBE_CREDIT_SEPARATOR, and is HASHTAG_FIXED plus hashtags made from the first script tags. A
# video with more than 60 hashtags has all of them ignored (YouTube Help 6390658, read 2026-12-07).
HASHTAG_FIXED = "#Shorts"
HASHTAGS_FROM_TAGS = 3
YOUTUBE_DESCRIPTION_MAX_BYTES = 5000  # YouTube's limit, in UTF-8 bytes
YOUTUBE_CONNECT_TIMEOUT_S = 60  # token refresh and the upload init request
YOUTUBE_UPLOAD_TIMEOUT_S = 900  # the PUT of up to MAX_FILE_BYTES on a runner

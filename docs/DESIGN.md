# The channel's look

The one source for how every video looks. Style B9, chosen by the owner on 2026-12-26: a whiteboard that draws itself in one continuous take, with a cartoon figure in it.

**Approved reference:** `spike/toon/b9/sample.py` on branch `spike/b9-sample` (14 s of antikythera-mechanism; render it with `gh workflow run render.yml --ref spike/b9-sample`). When this guide and the reference disagree, this guide wins and the difference is listed under "Different from the reference".

**Numbers** live in `pipeline/constants.py` only. This guide names the constant. Where it names none, the task that builds that part adds it, starting from the reference.

**Enforced by code.** The renderer makes some rules impossible to break (the single take), the scene checks (`pipeline/visuals/board/checks.py`, task p3i-checks) stop a render that breaks one, and the critic judges what code cannot see. A video that breaks a rule is fixed in the system, never by hand.

A change to the look changes this file first, with the owner's yes.

**The only look.** The owner scrapped every older look on 2026-12-26: paintings with a camera move, diagrams, toon scenes and the flat shot library. Nothing new is planned, painted or fixed for them, and their code is removed before this look is finished. A painting is only raw material here, traced into pen strokes.

## Canvas and colour

- Off-white paper everywhere (`BOARD_PAPER`): no gradient, texture, vignette, shadow or frame.
- Lines are near-black ink (`BOARD_INK`).
- One accent, red (`BOARD_ACCENT`), for what the narration is about right now: the calendar's band, a stated number, the named place. Nothing decorative is red.
- Objects, clothes and scenery have flat colours from one muted palette, the reference's: bronze, wood, sand, stone, clay, sea blue, weed green, coral (`BOARD_PALETTE`, a closed list). One flat colour a part. A subject keeps its colour for the whole video.

## Line

- Drawn by hand: a long line is slightly shaky (`BOARD_WOBBLE_PX`, `BOARD_WOBBLE_STEP_PX`). Corners stay where they belong, and the shake is fixed for each line, so a still drawing does not shimmer.
- Pen weight stays readable at any zoom (`BOARD_LINE_MIN_PX`, `BOARD_LINE_MAX_SCALE`). Limbs scale with the picture.
- Objects drawn from a painting have a bold outline (`BOARD_RIM_PX`), so they sit beside the figure, and finer lines inside (`BOARD_DETAIL_PX`).
- Lettering is hand-drawn capitals, one stroke after the other.

## Drawing on

- Everything still is drawn by the pen as the narration names it: outline, detail, colour (`BOARD_RIM_SHARE`, `BOARD_TINT_SHARE`). Nothing pops, slides, bounces or fades in.
- The drawing is finished in time to be seen, even in a one second beat, and before the critic's frame (`CRITIC_FRAME_AT`).
- What has been drawn stays. It may only go while the camera is not looking at it.

## Camera

- One take from the first frame to the last. No cut, no dissolve, no wipe.
- It glides and zooms from one thing to the next, eased at both ends, and arrives as the narration gets there. No bounce, no shake.
- **Zoom only when the narration points at something, and centre on that thing** (owner, 2026-12-31). Otherwise it holds or drifts. No quota of shot sizes.
- **The zoom stays gentle** (owner, 2026-12-31, Sailing Stones version 2 over version 1): at most `BOARD_ZOOM_MAX` (about 1.9x), reached as the narration names the thing and eased out after it. The thing is framed whole, with its lettering inside the frame. When two things are named close together, the camera glides from one to the other without zooming out in between. The constant is added by the task that builds the camera.
- It never stands on finished drawings with nothing moving: a figure acts, the water moves, or the camera drifts.
- The last beat returns to where the video opened, so the loop is seamless.

## Caption

- One line of dark text (`CAPTION_FONT_NAME`, `BOARD_CAPTION_SIZE`, `BOARD_CAPTION_RGB`) with a white outline (`BOARD_CAPTION_OUTLINE_PX`, `BOARD_CAPTION_OUTLINE_RGB`), centred, laid over the picture from `BOARD_CAPTION_TOP`, just above `SAFE_BOTTOM_PX`. The outline keeps it readable over paper and over solid ink. No box, highlight or word pop.
- A line ends at a sentence end or after a few words, always on one row and inside the safe width.
- The drawing fills the whole screen: no bare caption band and no fade (owner, 2026-12-27). Ground and sky run past the screen edge at every zoom. The camera's target stands between the safe top and the caption (`BOARD_FOCUS`), so the subject is not under the caption.

## The figure

- One cartoon character plays every person: a big round head, dot eyes and brows, a coat, jointed arms and legs with an ink outline, a hat when the outfit has one. The same proportions in every outfit.
- Outfits: detective (fedora, belted coat), sailor (cap, striped shirt), diver (brass helmet), doctor, and a plain one for everybody else. New ones join the closed list; the director never invents one.
- Faces: calm, smile, shock, with a blink now and then. **The mouth never talks.** The narrator is not in the picture.
- The figure is always doing something: walk, point, react, carry, sit, wave, swim, look. It is never a still picture, and no hand crosses its own face.
- A person is never a painting. Animals are drawn as objects.

## The channel's name

- The channel is `CHANNEL_NAME`. Its name is part of the drawing: printed on things in the scene, never laid over the picture as a logo or watermark.
- It stands only on a large surface in the scene with room for all three words (`CHANNEL_PRINT`): a ship's hull, a big rock, a wall. Never on a figure, never on a signboard added just to carry it, and never on the globe, a traced object or a real thing whose name matters to the story (owner, 2026-12-27).
- At most two places a video (`BOARD_NAME_MAX_SURFACES`). Legible means whole, uncovered and at least `BOARD_NAME_MIN_PX` high on screen.
- It stands only where the camera can hold it legible within the camera's step limits, so a video may carry none.
- This replaces the 2026-12-26 rules (chest of every outfit, signs, a repeat every few seconds); that timing constant is gone.

## Dates

- A date is a wall calendar that draws itself: outline, red band, rings, then the year. **No page flip.**
- The year always fits inside the page, BC included. Two dates get two rows or two pages.

## Places

- A place is a globe that turns to it and zooms in, with the place coloured in the accent. The zoom is part of its drawing, so the place is large while it is being named.
- **Nothing is added on it**: no cross, pin, circle or arrow. A name may be lettered beside it.

## Numbers

- A counted thing is drawn in full: thirty-five gears are 35 gears. A count too large to draw is lettered as a number and not half shown.

## Objects and scenery

- The detail bar is the reference's seabed: a wreck with planks, ribs, nails and a torn sail, on sand with stones, shells, weed and coral, with fish swimming. A bare shape on empty paper is not done.
- Scenery has at least three depths and one thing that moves, and leaves room for the beat's subject.
- **A real photo goes on a drawn easel** when the story is about one (owner, 2026-12-31). The story's source file names its link, licence, credit and crop; it is never searched for at render time. It fills in tile by tile (`BOARD_PHOTO_TILE_PX`, about 5 px), the whole picture in view and large on the easel (about 460 to 520 px high on screen), and the crop is the part that shows the story's subject, such as one rock and its track.
  - The camera stays on the easel for at least `BOARD_PHOTO_HOLD_S` (about 4 s) from the first tile, even when the narration line about the photo is shorter: it leaves once the next sentence has started. A 2.5 s hold with 8 px tiles was tried and read as rushed (owner, 2026-12-31).
  - A photo shown before the reveal must not show or hint at the answer: crop out standing water, ice or anything else that gives it away.
  - No photo with unclear terms. A CC BY photo's credit goes in the upload description. The constants are added by the task that builds the easel.
- Outdoors the subject has sky behind it at every zoom the camera rests at: far hills and skylines part around it.
- An object never stands on a calendar, a globe or a number. When a beat stacks them, the object goes below.
- An object the library does not have is painted once as line art and traced into pen strokes (`TRACE_*`). Expect a detailed ink drawing in one flat colour. It moves as a whole: it can drift, sway or be carried, but its parts do not move.
- An object that is cut off, unrecognisable or carries made-up lettering is not used. The beat is shown with something from the library instead.

## Never

- a page flip
- added marks on a place, such as an X
- stray lines, connectors, ropes or arrows behind or between drawings
- anything over the caption
- text that leaves its box
- a hard cut
- a talking mouth
- a figure or a scene that stands still
- a stated number that is not the number drawn
- glow, drop shadows, gradients, grain
- the channel's name as an overlay
- hand edits to one video

## Voice and pacing

Voice (owner, 2026-12-27): Gemini `Iapetus` sped up 1.25x, male, curious and suspenseful, rising on
questions, with thinking pauses of about 1.2 s after the hook, after questions and before the reveal. Not
wired in yet: the pipeline still voices with `VOICE_NAME` at `VOICE_SPEED`, and its pauses
`SPEECH_SENTENCE_PAUSE_S` and `SPEECH_QUESTION_PAUSE_S`; `GAP_CAP_S` caps every gap. The tone is in PLAN.md section 4. The hook's picture is on the paper from the first second.

No stretch may sound like slow motion (owner, 2026-12-27): no ellipses in the narration, no long mid-sentence pause, no run of long words. Not enforced by code yet; the writer and voice change is in `.harness/backlog.md`.

## Music

The channel's signature tune, on every video (owner, 2026-12-27, on Clever Hans version 12).

- Pizzicato strings and a light marimba, 100 BPM, A minor: playful and curious, never heavy. The same
  tune every time.
- It sits under the voice and dips while the voice speaks: the tune at -8.5 dB, then sidechain
  compression keyed by the voice (threshold 0.03, ratio 2.5, attack 20 ms, release 500 ms), mix
  without normalising, limiter at 0.89. The finished video stays at -14 LUFS.
- From the last question to the first reveal a shaker and woodblock build up. On the reveal (one a
  video, the first answer to the last question) the music cuts and a bright vibraphone chord rings as the
  voice resumes.
- Made by `assets/music/signature.py`. Cue points come from the story, never from fixed times. It
  guesses reveals from pause length, which can miss one: until the writer marks reveals, check the
  printed cue points against the script on every video.
- The reveal is the words that give the answer, not the next line after the question ("The iron
  rusts", not "The secret lay locked beneath"). Owner, 2026-12-29.

## Different from the reference

- The reference has no channel name on it.
- The reference has two ropes from the mast that cross behind a fish. They break the stray lines rule and are not ported.

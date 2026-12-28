"""Data shapes shared by every pipeline step (PLAN.md section 7, spec.md section 3). Locked contract.

Imports nothing from `pipeline` and does no IO. Parse script files with
`Script.model_validate_json(text)`: the models are strict, so JSON strings are accepted for dates
but a wrong JSON type (for example "12" for an int) is rejected with an error naming the field.
"""

from datetime import date, timedelta
from typing import Annotated, Any, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

NonBlank = Annotated[str, Field(pattern=r"\S")]
ScriptId = Annotated[str, Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")]
Template = Literal["chart", "map", "steps", "story"]
Platform = Literal["youtube", "instagram", "tiktok"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class Visual(_Strict):
    """What a scene shows. Validated in Phase 1, rendered from Phase 3."""

    type: Template
    data: dict[str, Any]


CastId = Annotated[str, Field(pattern=r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")]
"""Starts with a letter, so a sprite file <cast id>.jpg never clashes with a painting <n>.jpg."""


class CastMember(_Strict):
    """One subject of a script: Flux draws `prompt` once as a line-art sprite. `kind` is "object",
    "animal" or "person" (Phase 3i): a person is always the code-drawn figure and is never painted or
    traced; an object or an animal is painted and traced. "character" (a person or an animal, Phase 3g)
    and None, the default, keep older files parsing; a board plan may not draw either as an object."""

    id: CastId
    prompt: NonBlank
    kind: Literal["object", "animal", "person", "character"] | None = None


class ToonMember(_Strict):
    """A cast member in a toon scene: where it stands, how many copies, and whether it is the accent."""

    id: CastId
    place: Literal["sky", "horizon", "ground", "in_water", "on_water"]
    count: int
    accent: bool


class ToonBeat(_Strict):
    """A shot change on the narration word `cue`: camera, the member it frames, its motion, and
    whether it shows a fact or a theory the narration names."""

    cue: NonBlank
    camera: Literal["wide", "detail", "pull_out", "follow"]
    subject: CastId
    motion: Literal["still", "appear", "slide", "drift", "bob", "fall", "rise", "pulse", "shake", "sway",
                    "spread", "crack", "shove", "tap", "spin", "colour"]
    frame: Literal["fact", "theory"]


class ToonLocate(_Strict):
    """The globe spins to `place` (a name in assets/geo/world.json) and lights it on the word `cue`."""

    place: NonBlank
    cue: NonBlank


class ToonScene(_Strict):
    """A toon scene, as held in `visual.data` of a script with a cast. Parse with
    `ToonScene.model_validate(scene.visual.data)`. The headline is the scene's on_screen_text and the
    palette is fixed, so neither is a field. Caps (members, beats, count, grid size, string lengths)
    are validate.py's, from constants.py; this model checks shape and what one scene alone decides:
    member ids are unique, every beat's subject is a member, the counter fields are set exactly when
    `counter_kind` is not "none", and the grid fields are all set or all absent with `grid_fill` at
    most rows times columns."""

    ground: Literal["flat", "water", "ice", "cracked", "sky", "none"]
    particles: Literal["none", "wind", "snow", "dust", "bubbles", "splash", "ripples"]
    members: Annotated[list[ToonMember], Field(min_length=1)]
    beats: Annotated[list[ToonBeat], Field(min_length=1)]
    locate: ToonLocate | None = None
    counter_kind: Literal["counter", "percent", "none"]
    counter_value: str = ""
    counter_label: str = ""
    counter_cue: str = ""
    grid_rows: Annotated[int, Field(ge=1)] | None = None
    grid_cols: Annotated[int, Field(ge=1)] | None = None
    grid_fill: Annotated[int, Field(ge=0)] | None = None

    @model_validator(mode="after")
    def _consistent(self) -> "ToonScene":
        ids = [member.id for member in self.members]
        if len(ids) != len(set(ids)):
            raise ValueError(f"member ids repeat: {ids}")
        strays = sorted({beat.subject for beat in self.beats} - set(ids))
        if strays:
            raise ValueError(f"beat subjects that are not members of the scene: {strays}")
        counter = (self.counter_value, self.counter_label, self.counter_cue)
        if self.counter_kind == "none" and any(counter):
            raise ValueError("counter_value, counter_label and counter_cue need a counter_kind")
        if self.counter_kind != "none" and not all(text.strip() for text in counter):
            raise ValueError(f"a {self.counter_kind} needs counter_value, counter_label and counter_cue")
        grid = (self.grid_rows, self.grid_cols, self.grid_fill)
        if any(n is not None for n in grid) and any(n is None for n in grid):
            raise ValueError("grid_rows, grid_cols and grid_fill are set together or not at all")
        if self.grid_rows and self.grid_cols and (self.grid_fill or 0) > self.grid_rows * self.grid_cols:
            raise ValueError(f"grid_fill {self.grid_fill} is over {self.grid_rows} x {self.grid_cols} cells")
        return self


ShotText = Annotated[str, Field(pattern=r"\S")]
"""A number or year as written in its beat, or a known place. Length caps and the "appears in its beat" rule
are validate.py's (SHOT_TEXT_MAX_CHARS, TOON_PLACE_MAX_CHARS)."""
Mark = Literal["none", "question", "check", "cross"]
Direction = Literal["down", "up", "left", "right"]
Focus = Literal["centre", "top", "bottom", "left", "right"]
Setting = Literal["sea", "ice", "space", "land"]
Tint = Literal["gold", "rock", "ice", "red", "wood"]
Outfit = Literal["doctor", "sailor", "detective"]
Stage = Literal["street", "lab"]
Pose = Literal["walk", "point", "carry", "react", "sit", "run"]
Expression = Literal["calm", "smirk", "shock", "grit", "strain"]


class HeroShot(_Strict):
    """One subject centred, dropping in, with a mark that pops in after it. `dust` draws drifting
    motes behind the subject (plain background only; off unless the director asks)."""

    kind: Literal["hero"]
    subject: CastId
    mark: Mark
    dust: bool = False


class LocateShot(_Strict):
    """A globe turns to `place` (a name in assets/geo/world.json) and lights it."""

    kind: Literal["locate"]
    place: ShotText


class TimelineShot(_Strict):
    """A ruler with a marker that slides to a year: from `start` to `end`, or to `start` alone when `end`
    is empty. Both hold a year as written in the beat; validate.timeline_years turns them into the digits
    shown. `subject`, when set, stands above the ruler."""

    kind: Literal["timeline"]
    start: ShotText
    end: str = ""
    subject: CastId | None = None


class ManyShot(_Strict):
    """Exactly `count` copies of one subject, with `number` shown when the beat names a figure. validate
    rejects a count over SHOT_MANY_MAX and a `number` that is not the count."""

    kind: Literal["many"]
    subject: CastId
    count: Annotated[int, Field(ge=2)]
    number: str = ""


class XrayShot(_Strict):
    """`shell` closes over `inner`, a scan line passes and the shell turns see-through."""

    kind: Literal["xray"]
    shell: CastId
    inner: CastId
    dust: bool = False


class CrackShot(_Strict):
    """`subject` cracks and splits open, showing `inner` when set."""

    kind: Literal["crack"]
    subject: CastId
    inner: CastId | None = None


class VersusShot(_Strict):
    """Myth against answer: `left` and `right` side by side, `struck` crossed out."""

    kind: Literal["versus"]
    left: CastId
    right: CastId
    struck: Literal["none", "left", "right"]


class CauseShot(_Strict):
    """`cause` appears, an arrow grows, `effect` appears."""

    kind: Literal["cause"]
    cause: CastId
    effect: CastId


class TravelShot(_Strict):
    """The camera follows `subject` moving in `direction`."""

    kind: Literal["travel"]
    subject: CastId
    direction: Direction


class DetailShot(_Strict):
    """A close crop on one part (`focus`) of `subject`."""

    kind: Literal["detail"]
    subject: CastId
    focus: Focus


class ActShot(_Strict):
    """A code-drawn stickman in `outfit` on `stage`, holding `pose` with `expression` for the beat.
    The lists are closed: the director picks, it never invents a costume."""

    kind: Literal["act"]
    outfit: Outfit
    stage: Stage
    pose: Pose
    expression: Expression


Shot = Annotated[
    HeroShot | LocateShot | TimelineShot | ManyShot | XrayShot | CrackShot | VersusShot | CauseShot
    | TravelShot | DetailShot | ActShot,
    Field(discriminator="kind"),
]
SHOT_CAST_FIELDS = ("subject", "shell", "inner", "left", "right", "cause", "effect")
"""The fields of a shot that name a cast member (unset or None where a kind has no such field)."""


def shot_cast_ids(shot: Shot) -> list[str]:
    """The cast ids a shot draws, in SHOT_CAST_FIELDS order."""
    return [v for f in SHOT_CAST_FIELDS if isinstance(v := getattr(shot, f, None), str)]


class ShotPlan(_Strict):
    """The director's plan for a script (Phase 3h): one shot per beat (validate.beats), in order. The
    loop line is not a beat: the renderer reuses `beats[0]` for it. `setting` retints the background
    for the whole video; `tints` fixes each drawn cast member's fill for the whole video. This model
    checks what the plan alone decides: no kind twice in a row, except two `many` shots whose counts
    differ (two beats that each state a number both draw it). Script checks the cast ids."""

    setting: Setting
    tints: dict[CastId, Tint]
    beats: Annotated[list[Shot], Field(min_length=1)]

    @model_validator(mode="after")
    def _no_repeat(self) -> "ShotPlan":
        for i in range(1, len(self.beats)):
            before, shot = self.beats[i - 1], self.beats[i]
            if isinstance(before, ManyShot) and isinstance(shot, ManyShot) and before.count != shot.count:
                continue
            if shot.kind == before.kind:
                raise ValueError(f"beat {i}: kind {shot.kind} twice in a row")
        return self


BoardSet = Literal["sea", "seabed", "land", "ice", "street", "room", "sky"]
"""A scenery set of the whiteboard library (equal to board.scenery.SetName)."""
FigureOutfit = Literal["detective", "sailor", "diver", "doctor", "plain"]
FigureAction = Literal["walk", "point", "react", "carry", "sit", "wave", "swim", "look"]
FigureFace = Literal["calm", "smile", "shock"]
"""The figure's closed lists (equal to board.figure.Outfit, Action and Face)."""


class BoardDate(_Strict):
    """A wall calendar with one year, or two when `end` is set: each as written in its beat
    ("eighty seven BC", "1901"); validate.timeline_years turns them into the labels drawn."""

    kind: Literal["date"]
    start: ShotText
    end: str = ""


class BoardPlace(_Strict):
    """The globe turns to `place`, a name in assets/geo/world.json, and colours it, on the beat's words
    `said` that name it ("Greek island of Antikythera" for Greece), or on `place` itself when empty."""

    kind: Literal["place"]
    place: ShotText
    said: str = ""


class BoardCount(_Strict):
    """A stated number, `number` as written in its beat ("thirty five"). With `subject`, that many
    copies of the cast member are drawn; without, the number is lettered."""

    kind: Literal["count"]
    number: ShotText
    subject: CastId | None = None


class BoardObject(_Strict):
    """A cast member that is not a person, painted once and traced into pen strokes."""

    kind: Literal["object"]
    subject: CastId


class BoardFigure(_Strict):
    """The code-drawn figure: every person in the story is this figure."""

    kind: Literal["figure"]
    outfit: FigureOutfit
    action: FigureAction
    face: FigureFace = "calm"


BoardThing = Annotated[BoardDate | BoardPlace | BoardCount | BoardObject | BoardFigure,
                       Field(discriminator="kind")]


class BoardBeat(_Strict):
    """One beat of a board plan: its scenery set and the things it shows, in the order they are named.
    Nothing about position, size or time: the director names, code places (p3i-layout)."""

    scenery: BoardSet
    things: Annotated[list[BoardThing], Field(min_length=1)]


class BoardPlan(_Strict):
    """The whiteboard plan of a script (Phase 3i): one BoardBeat per beat (validate.beats), in order.
    The loop line is not a beat: it returns to beat 0. `tints` gives every drawn cast member its one flat
    colour for the whole video, a BOARD_PALETTE name. The cap on things a beat (BOARD_THINGS_MAX), the
    palette names and the checks against the beat's words are validate.board_problems'."""

    beats: Annotated[list[BoardBeat], Field(min_length=1)]
    tints: dict[CastId, NonBlank]


def board_cast_ids(plan: BoardPlan) -> list[str]:
    """The cast ids a board plan draws as objects or copies, in plan order (repeats kept)."""
    return [thing.subject for beat in plan.beats for thing in beat.things
            if isinstance(thing, BoardObject | BoardCount) and thing.subject is not None]


class Scene(_Strict):
    """One narration line with its on-screen text, visual and the facts it rests on."""

    narration: NonBlank
    on_screen_text: str
    visual: Visual
    source_fact_ids: list[int]


class Script(_Strict):
    """One video script, as written to queue/approved/<id>.json. A script with a non-empty `cast` is
    a toon script (Phase 3g): each scene's visual.data is a ToonScene. Cast ids are unique; an empty
    cast (the default, so older files still parse) is a painted or diagram script. A script with
    `shots` (Phase 3h, the director's plan) renders through the shot library and its visual.data is
    ignored; every cast id the plan draws or tints is in the cast, and every drawn one has a tint.
    A script with `board` (Phase 3i) renders in the whiteboard look: every cast id it draws is in the
    cast with kind "object" or "animal" and has a tint."""

    schema_version: Literal[1] = 1
    id: ScriptId
    topic: NonBlank
    template: Template
    hook: NonBlank
    scenes: Annotated[list[Scene], Field(min_length=1)]
    loop_line: NonBlank
    title: NonBlank
    description: str
    tags: list[str]
    platforms: Annotated[list[Platform], Field(min_length=1)]
    publish_after: date
    cast: list[CastMember] = []
    shots: ShotPlan | None = None
    board: BoardPlan | None = None

    @model_validator(mode="after")
    def _unique_cast_ids(self) -> "Script":
        ids = [member.id for member in self.cast]
        if len(ids) != len(set(ids)):
            raise ValueError(f"cast ids repeat: {ids}")
        if self.board is not None:
            kinds = {member.id: member.kind for member in self.cast}
            objects = board_cast_ids(self.board)
            strays = sorted(set(objects) - set(ids))
            if strays:
                raise ValueError(f"board cast ids that are not in the cast: {strays}")
            people = sorted({cid for cid in objects if kinds[cid] not in ("object", "animal")})
            if people:
                raise ValueError(f"board objects must be an object or an animal, not: {people}")
            untinted = sorted(set(objects) - set(self.board.tints))
            if untinted:
                raise ValueError(f"board cast ids with no tint: {untinted}")
        if self.shots is not None:
            drawn = {cid for shot in self.shots.beats for cid in shot_cast_ids(shot)}
            strays = sorted((drawn | set(self.shots.tints)) - set(ids))
            if strays:
                raise ValueError(f"shot cast ids that are not in the cast: {strays}")
            untinted = sorted(drawn - set(self.shots.tints))
            if untinted:
                raise ValueError(f"drawn cast ids with no tint: {untinted}")
        return self

    def narration_text(self) -> str:
        """Text for voice and alignment: hook, each scene's narration, loop_line, single-spaced."""
        parts = [self.hook, *(scene.narration for scene in self.scenes), self.loop_line]
        return " ".join(" ".join(part.split()) for part in parts)

    def narration_words(self) -> list[str]:
        """The script's words: narration_text split on whitespace, punctuation kept."""
        return self.narration_text().split()


class WordTiming(_Strict):
    """When one script word is spoken, in seconds from the start of voice.wav."""

    word: NonBlank
    start: Annotated[float, Field(ge=0)]
    end: float

    @model_validator(mode="after")
    def _end_not_before_start(self) -> "WordTiming":
        if self.end < self.start:
            raise ValueError(f"end {self.end} is before start {self.start}")
        return self


class QAFailure(_Strict):
    """One failed QA check: `check` is its name, `reason` says what was measured and expected."""

    check: Literal["duration", "silence", "alignment", "resolution", "fps", "file_size"]
    reason: NonBlank


class QAReport(_Strict):
    """Result of the QA gate. `passed` is true exactly when there are no failures."""

    passed: bool
    failures: list[QAFailure]
    measured: dict[str, float | int | str | bool]

    @model_validator(mode="after")
    def _passed_matches_failures(self) -> "QAReport":
        if self.passed == bool(self.failures):
            raise ValueError("passed must be true exactly when failures is empty")
        return self


class Fact(_Strict):
    """One sourced fact. Ids are unique across all source files; scripts cite them by id."""

    id: Annotated[int, Field(ge=1)]
    text: NonBlank
    url: Annotated[str, Field(pattern=r"^https://[^\s/]+\.[^\s/]+(/\S*)?$")]


class SourceFile(_Strict):
    """One solved mystery, as stored in sources/<slug>.yaml. Parse with
    `SourceFile.model_validate(yaml.safe_load(text))`. Fact ids are unique within the file."""

    topic: NonBlank
    facts: Annotated[list[Fact], Field(min_length=1)]

    @model_validator(mode="after")
    def _unique_fact_ids(self) -> "SourceFile":
        ids = [fact.id for fact in self.facts]
        if len(ids) != len(set(ids)):
            raise ValueError(f"fact ids repeat within the file: {sorted(ids)}")
        return self


class Flag(_Strict):
    """A problem the owner must see in the approval PR body; never written into a script file.
    `scene` is the scene index, or None when the flag is about the whole script."""

    script_id: NonBlank
    scene: Annotated[int, Field(ge=0)] | None
    reason: NonBlank


class LineVerdict(_Strict):
    """The meaning check's answer for one scene (PLAN.md section 5). `fact_ids` are the facts the
    checker says support the line: SUPPORTED and PARTIAL must name at least one, so a verdict that
    cites no fact can only be UNSUPPORTED."""

    index: Annotated[int, Field(ge=0)]
    verdict: Literal["SUPPORTED", "UNSUPPORTED", "PARTIAL"]
    reason: NonBlank
    fact_ids: list[int]

    @model_validator(mode="after")
    def _support_names_a_fact(self) -> "LineVerdict":
        if self.verdict != "UNSUPPORTED" and not self.fact_ids:
            raise ValueError(f"a {self.verdict} verdict must name at least one fact id")
        return self


class BeatVerdict(_Strict):
    """The critic's answer for one beat's frame (Phase 3h): `passed` is true when the beat's subject is
    on screen, the frame shows the beat's idea, contradicts nothing it says, and nothing is cut off or
    covered. `reason` is clipped to REASON_MAX_CHARS by the critic."""

    beat: Annotated[int, Field(ge=0)]
    passed: bool
    reason: NonBlank


class PublishRecord(_Strict):
    """One video in the publish ledger, stored as data/published/<script_id>.json on the orphan
    `ledger` branch (PRD R16.3); the script itself stays in queue/approved/ unchanged.
    Parse with `PublishRecord.model_validate_json(text)`; every field must be present, nulls included.

    The claim job writes it with no video id before the upload: such a record means an upload may
    have reached YouTube unrecorded, so nothing is published until the owner resolves it. The
    record job then sets `youtube_video_id` and `published_at` together. `script_sha` is the git
    blob SHA of the approved script file. `run_id` and `run_attempt` are the GITHUB_RUN_ID and
    GITHUB_RUN_ATTEMPT of the run that wrote the claim, so a later run or attempt cannot upload
    against it. Times are UTC.
    """

    script_id: ScriptId
    script_sha: Annotated[str, Field(pattern=r"^[0-9a-f]{40}$")]
    claimed_at: AwareDatetime
    youtube_video_id: Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{11}$")] | None
    published_at: AwareDatetime | None
    run_id: Annotated[int, Field(gt=0)]
    run_attempt: Annotated[int, Field(ge=1)]

    @model_validator(mode="after")
    def _utc_and_complete(self) -> "PublishRecord":
        for moment in (self.claimed_at, self.published_at):
            if moment is not None and moment.utcoffset() != timedelta(0):
                raise ValueError(f"{moment.isoformat()} is not UTC")
        if (self.youtube_video_id is None) != (self.published_at is None):
            raise ValueError("youtube_video_id and published_at are set together or not at all")
        return self

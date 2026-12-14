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
    """One subject of a toon script: Flux draws `prompt` once as a line-art sprite (Phase 3g).
    `kind` says whether it is an object or a character (a person or an animal); only an object may
    be a scene's accent. None, the default, keeps older files parsing; validate rejects it."""

    id: CastId
    prompt: NonBlank
    kind: Literal["object", "character"] | None = None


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


class Scene(_Strict):
    """One narration line with its on-screen text, visual and the facts it rests on."""

    narration: NonBlank
    on_screen_text: str
    visual: Visual
    source_fact_ids: list[int]


class Script(_Strict):
    """One video script, as written to queue/approved/<id>.json. A script with a non-empty `cast` is
    a toon script (Phase 3g): each scene's visual.data is a ToonScene. Cast ids are unique; an empty
    cast (the default, so older files still parse) is a painted or diagram script."""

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

    @model_validator(mode="after")
    def _unique_cast_ids(self) -> "Script":
        ids = [member.id for member in self.cast]
        if len(ids) != len(set(ids)):
            raise ValueError(f"cast ids repeat: {ids}")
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

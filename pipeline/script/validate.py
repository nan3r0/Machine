"""Checks a script must pass before it is voiced or published (CSO P1-3, phase review N5).

Task p2-validate. The only IO is one cached read of assets/geo/world.json (toon place names).
Numbers come from pipeline/constants.py.
"""

import functools
import json
import re
import unicodedata
from collections.abc import Iterator
from pathlib import Path
from typing import Any, NamedTuple

from pydantic import ValidationError

from pipeline.constants import (
    BEAT_MIN_S,
    CAMERA_MOVES,
    CAST_ID_MAX_CHARS,
    CAST_MAX,
    CAST_PROMPT_MAX_CHARS,
    DESCRIPTION_MAX_CHARS,
    DIAGRAM_ITEMS,
    DIAGRAM_KINDS,
    DIAGRAM_TEXT_MAX_CHARS,
    HOOK_MAX_WORDS,
    IMAGE_PROMPT_MAX_CHARS,
    IMAGES_PER_VIDEO,
    MOTION_LAYERS,
    NARRATION_MAX_CHARS,
    ON_SCREEN_TEXT_MAX_CHARS,
    OVERLAY_KINDS,
    OVERLAY_TIMER_MAX_S,
    OVERLAY_UNIT_MAX_CHARS,
    PAINTED_TEMPLATES,
    SCENES_MAX,
    SHOT_MANY_MAX,
    SHOT_TEXT_MAX_CHARS,
    SHOT_YEAR_RANGE,
    SPEECH_QUESTION_PAUSE_S,
    SPEECH_SENTENCE_PAUSE_S,
    SPEECH_SYLLABLES_PER_MIN,
    TAG_MAX_CHARS,
    TAGS_MAX,
    TAGS_TOTAL_MAX_CHARS,
    TIKTOK_SECONDS,
    TIKTOK_WORDS,
    TITLE_MAX_CHARS,
    TOON_BEATS_MAX,
    TOON_COUNT,
    TOON_CUE_MAX_CHARS,
    TOON_DRY_WORD_S,
    TOON_GRID_CELLS_MAX,
    TOON_MEMBERS_MAX,
    TOON_PLACE_MAX_CHARS,
    TOON_THEORY_WORDS,
    TOON_YEAR_RANGE,
    VISUAL_DATA_SCENES_MAX,
    VISUAL_ITEMS_MAX,
    VISUAL_LABEL_MAX_CHARS,
    VISUAL_VALUE_MAX_CHARS,
)
from pipeline.factcheck.normalise import numbers
from pipeline.schema import Script, ToonScene

_WORLD = Path(__file__).resolve().parents[2] / "assets" / "geo" / "world.json"
# Every default-ignorable code point is Cf or Cn (rejected here), Mn (dropped by _normalised) or a
# Hangul filler (a letter, so it joins a domain rather than splitting it).
_BAD_CATEGORIES = {"Cf", "Cn", "Co", "Cs"}
_MARK_CATEGORIES = {"Mn", "Me"}
# The exact fact-check reads ASCII 0 to 9 only; NFKC would fold full-width digits but not Arabic-Indic ones.
_NUMBER_CATEGORIES = {"Nd", "Nl", "No"}
# A TLD needs 2+ letters, so "3.5", "U.S." and "a.m." pass; no letters follow the first dot in "wait...".
# Unicode letters count too, so an internationalised domain ("пример.рф") is caught.
_DOMAIN_LIKE = re.compile(r"[\w-]+\.[^\W\d_]{2,}")
_PAINTED_KEYS = {"image", "camera", "motion", "overlay"}
_DIAGRAM_KEYS = {"diagram", "items"}
# ASCII digits only, thousands commas and one decimal part, an optional "$" and a short unit.
_COUNTER = re.compile(rf"\$?[0-9][0-9,]*(\.[0-9]+)? ?([^\W\d_]{{1,{OVERLAY_UNIT_MAX_CHARS}}})?")
_VALUE_FORMATS = {
    "counter": _COUNTER,
    "compare": _COUNTER,
    "timer": re.compile(r"[0-9]+"),
    "percent": re.compile(r"[0-9]{1,3}%"),
}
_NUMBER = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")
# The lookbehind starts a match only at the head of a punctuation run, so a long run stays linear.
_SENTENCE_END = re.compile(r"(?<![.!?])[.!?]+[\"')”’]*(?=\s|$)")
# Looked through at the end of a loop line: whitespace, closing quotes and brackets.
_LOOP_TAIL = re.compile(r"[\s\"')\]”’]+$")
_VOWELS = re.compile(r"[aeiouy]+")
# A counter value that could be a year: no unit, no "$", no decimals.
_BARE_COUNT = re.compile(r"[0-9][0-9,]*")
_ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
         "fifteen sixteen seventeen eighteen nineteen").split()
_TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
_SCALES = ((10**12, "trillion"), (10**9, "billion"), (10**6, "million"), (1000, "thousand"))
_SCALE_WORDS = frozenset(("hundred", *(name for _, name in _SCALES)))
_NUMBER_WORDS = frozenset((*_ONES, *_TENS[2:], *_SCALE_WORDS, "oh"))
# A hook part ending like this is not a finished sentence.
_ELLIPSIS_END = re.compile(r"(\.\.|…)[\"')\]”’]*$")


def _cardinal(n: int) -> str:
    """`n` in words as Kokoro reads it: no "and", tens and units joined by a hyphen."""
    if n < 20:
        return _ONES[n]
    if n < 100:
        return _TENS[n // 10] + (f"-{_ONES[n % 10]}" if n % 10 else "")
    for size, name in (*_SCALES, (100, "hundred")):
        if n >= size:
            head, rest = divmod(n, size)
            return f"{_cardinal(head)} {name}" + (f" {_cardinal(rest)}" if rest else "")
    raise AssertionError(n)  # unreachable: n >= 100 always meets "hundred"


def _spell_number(match: re.Match[str]) -> str:
    whole, _, decimals = match.group().partition(".")
    n = int(whole.replace(",", ""))
    if not decimals and "," not in whole and len(whole) == 4 and (1100 <= n <= 1999 or n >= 2010):
        pairs, tail = divmod(n, 100)
        if tail == 0:
            return f"{_cardinal(pairs)} hundred"
        return f"{_cardinal(pairs)} {'oh ' if tail < 10 else ''}{_cardinal(tail)}"
    point = " point " + " ".join(_ONES[int(d)] for d in decimals) if decimals else ""
    return _cardinal(n) + point


def spell_numbers(text: str) -> str:
    """Every number in `text` spelled as Kokoro reads it (years as pairs), the rest unchanged."""
    return _NUMBER.sub(_spell_number, text)


class Year(NamedTuple):
    """A year on the timeline ruler: `value` (BC is negative) and the `label` it is shown as."""

    value: int
    label: str


_ERAS = {"bc": "BC", "bce": "BC", "ad": "AD", "ce": "AD"}
_MONTHS = set("january february march april may june july august september october november december".split())


def _number_words(text: str) -> tuple[str, ...]:
    """The words of `text` with its numbers spelled, without "and"; "o" is the "oh" of a year."""
    words = re.findall(r"\w+", spell_numbers(text).lower())
    return tuple("oh" if w == "o" else w for w in words if w != "and")


@functools.cache
def _spoken_years() -> dict[tuple[str, ...], int]:
    """Every year's spoken forms, in pairs ("nineteen eleven") and in full, to the year."""
    top = max(abs(year) for year in SHOT_YEAR_RANGE)
    return {_number_words(form): n for n in range(1, top + 1) for form in (str(n), f"{n:,}")}


def _parse_year(text: str) -> tuple[int, str]:
    """(year, era), the era "BC", "AD" or "" when `text` does not say."""
    words = _number_words(text)
    era = ""
    if words and words[-1] in _ERAS:
        era, words = _ERAS[words[-1]], words[:-1]
    elif words and words[0] in _ERAS:
        era, words = _ERAS[words[0]], words[1:]
    if words and words[0] in _MONTHS:
        words = words[1:]
    if words not in _spoken_years():
        raise ValueError(f"{text!r} is not a year")
    return _spoken_years()[words], era


def timeline_years(start: str, end: str = "") -> list[Year]:
    """The years of a timeline shot, as spoken or in digits ("two hundred five", "87 BC", "July 1976",
    "AD fifty"), start first, then end when it is set. When only the end says BC the start is BC too.
    Labels are digits with "BC" after or "AD" before when that is known ("205 BC", "1911"); a month is
    left out. Raises ValueError, naming the text, for anything else (a duration, a decade, a century, a
    full date), a year under TOON_YEAR_RANGE's first with no era (it could be BC, or no year at all), a year
    outside SHOT_YEAR_RANGE, or an end that is not after the start."""
    dates = [_parse_year(text) for text in (start, end) if text]
    if len(dates) == 2 and dates[1][1] == "BC" and not dates[0][1]:
        dates[0] = (dates[0][0], "BC")
    years = []
    for text, (n, era) in zip((start, end), dates, strict=False):
        value = -n if era == "BC" else n
        if not era and n < TOON_YEAR_RANGE[0]:
            raise ValueError(f"{text!r} needs BC or AD")
        if not SHOT_YEAR_RANGE[0] <= value <= SHOT_YEAR_RANGE[1]:
            raise ValueError(f"{text!r} is not a year on the ruler")
        years.append(Year(value, {"BC": f"{n} BC", "AD": f"AD {n}"}.get(era, str(n))))
    if len(years) == 2 and years[0].value >= years[1].value:
        raise ValueError(f"{end!r} is not after {start!r}")
    return years


def syllables(text: str) -> int:
    """Vowel groups of each word with a letter, at least 1 each, after spelling numbers.
    There is no silent-e rule: the fitted SPEECH_SYLLABLES_PER_MIN absorbs that bias."""
    words = spell_numbers(text).lower().split()
    return sum(max(1, len(_VOWELS.findall(w))) for w in words if any(c.isalpha() for c in w))


def sentence_pauses(text: str, sentence_s: float, question_s: float) -> list[tuple[str, float]]:
    """Split `text` into stripped sentences, each with the silence the voice puts after it.

    A sentence ends at a run of `.!?` (plus closing quotes or brackets) followed by whitespace or
    the end, so "3.5" never splits. The pause is `question_s` after `?` or `!`, `sentence_s` after
    anything else, and 0.0 after the last sentence. Blank text gives [].
    """
    parts: list[tuple[str, float]] = []
    start = 0
    for end in _SENTENCE_END.finditer(text):
        pause = question_s if set(end.group()) & {"?", "!"} else sentence_s
        parts.append((text[start:end.end()].strip(), pause))
        start = end.end()
    if text[start:].strip():
        parts.append((text[start:].strip(), 0.0))
    if parts:
        parts[-1] = (parts[-1][0], 0.0)
    return parts


class Beat(NamedTuple):
    """One director beat: its text and its words' [lo, hi) range in script.narration_words()."""

    text: str
    lo: int
    hi: int


def _hook_lengths(hook: str) -> list[int]:
    """Words of each hook beat: one per sentence; a part ending in an ellipsis joins the next."""
    lengths: list[int] = []
    pending = 0
    for sentence, _ in sentence_pauses(hook, 0.0, 0.0):
        pending += len(sentence.split())
        if not _ELLIPSIS_END.search(sentence):
            lengths.append(pending)
            pending = 0
    return [*lengths, pending] if pending else lengths


def _scene_lengths(text: str) -> list[int]:
    """Words of each scene beat: sentences joined up to BEAT_MIN_S, a short tail to the one before."""
    lengths: list[int] = []
    pending = 0
    for sentence, _ in sentence_pauses(text, 0.0, 0.0):
        pending += len(sentence.split())
        if pending * TOON_DRY_WORD_S >= BEAT_MIN_S:
            lengths.append(pending)
            pending = 0
    if pending and lengths:
        lengths[-1] += pending
    elif pending:
        lengths.append(pending)
    return lengths


def beats(script: Script) -> list[Beat]:
    """The director beats (Phase 3h, task p3h-director), from `sentence_pauses` (so the voice's pauses
    and the beats agree). Every sentence of the hook is its own beat, however short, and never joins a
    scene; a hook part ending in an ellipsis is not a finished sentence and joins the next hook part.
    Scene sentences (a sentence after an ellipsis starts one there) are each joined to the next while
    their words x TOON_DRY_WORD_S is under BEAT_MIN_S; a short tail joins the scene beat before it,
    never the hook. The loop line is never in a beat. Texts are the sentences joined by one space;
    ranges are contiguous from 0 and end where the loop line's words start."""
    words = script.narration_words()
    start = len(script.hook.split())
    stop = len(words) - len(script.loop_line.split())
    found: list[Beat] = []
    lo = 0
    for length in _hook_lengths(script.hook) + _scene_lengths(" ".join(words[start:stop])):
        found.append(Beat(" ".join(words[lo : lo + length]), lo, lo + length))
        lo += length
    return found


def shot_problems(script: Script) -> list[str]:
    """Problems of a script's `shots` that the schema cannot see ([] when shots is None): the plan's
    beat count is not len(beats(script)); a locate place is not a name in assets/geo/world.json or
    over TOON_PLACE_MAX_CHARS; a number, start or end is over SHOT_TEXT_MAX_CHARS, fails the text rules
    (control or invisible characters, ASS braces or backslashes), or is not the whole number or date in
    its beat (both sides through spell_numbers, lowercased; no number word joined before or after it,
    and "and" or punctuation ends a number); a many count is over SHOT_MANY_MAX, its `number` is not
    exactly the count, or `number` is empty while the beat states figures from 2 to SHOT_MANY_MAX and
    the count is none of them; a timeline is refused by `timeline_years`, its year without BC or AD is
    not in the beat, the beat follows it with "years" (a duration), or with "BC" when it is not BC, or
    it is BC in a beat that never says BC; an xray, versus or cause shot names the same cast id twice;
    a crack's inner is its subject. Each problem names the beat as "beat <i>". `problems(script)`
    includes these for a script with shots, and for such a script skips the ToonScene rules: its
    scenes' visual.data is ignored (Phase 3h plan, data model)."""
    if script.shots is None:
        return []
    found: list[str] = []
    plan = beats(script)
    if len(script.shots.beats) != len(plan):
        return [f"shots: {len(script.shots.beats)} beats in the plan, the script has {len(plan)}"]
    for i, (shot, beat) in enumerate(zip(script.shots.beats, plan, strict=True)):
        found += [f"beat {i} {m}" for m in _shot_problems(shot, beat.text)]
    return found


_SHOT_PAIRS = (("xray", "shell", "inner"), ("versus", "left", "right"), ("cause", "cause", "effect"),
               ("crack", "subject", "inner"))


class _Word(NamedTuple):
    text: str
    joined: bool  # to the word before, by one space or hyphen


def _beat_words(text: str) -> list[_Word]:
    spoken = spell_numbers(text).lower().replace("b.c.e.", "bce").replace("b.c.", "bc")
    words: list[_Word] = []
    end = 0
    for match in re.finditer(r"\w+", spoken):
        word = "oh" if match.group() == "o" else match.group()
        words.append(_Word(word, spoken[end : match.start()] in (" ", "-")))
        end = match.end()
    return words


def _is_number(words: list[_Word], i: int) -> bool:
    if words[i].text != "point":
        return words[i].text in _NUMBER_WORDS
    return 0 < i < len(words) - 1 and {words[i - 1].text, words[i + 1].text} <= _NUMBER_WORDS


def _without_and(words: list[_Word]) -> list[_Word]:
    """`words` without the "and" of "two hundred and five", which `spell_numbers` never writes."""
    kept: list[_Word] = []
    for i, word in enumerate(words):
        inside = (word.text == "and" and word.joined and kept and kept[-1].text in _SCALE_WORDS
                  and i + 1 < len(words) and words[i + 1].joined and _is_number(words, i + 1))
        if not inside:
            kept.append(word)
    return kept


def _whole_matches(want: tuple[str, ...], beat_text: str) -> Iterator[str]:
    """Each place `want` stands in the beat as a whole number, given as the word joined after it ("" if
    none). The beat is read as written and with the "and" inside a number left out."""
    if not want:
        return
    words = _beat_words(beat_text)
    for reading in (words, _without_and(words)):
        for i in range(len(reading) - len(want) + 1):
            j = i + len(want)
            if tuple(w.text for w in reading[i:j]) != want:
                continue
            after = j < len(reading) and reading[j].joined
            if want[0] in _NUMBER_WORDS and reading[i].joined and _is_number(reading, i - 1):
                continue
            if want[-1] in _NUMBER_WORDS and after and _is_number(reading, j):
                continue
            yield reading[j].text if after else ""


def _clean_problem(field: str, value: str) -> str | None:
    if len(value) > SHOT_TEXT_MAX_CHARS:
        return f"{field}: {len(value)} characters, at most {SHOT_TEXT_MAX_CHARS}"
    if message := _text_problem(field, value):
        return message
    if any(char in value for char in "{}\\"):
        return f"{field}: contains a brace or backslash"
    return None


def _many_problem(shot: Any, beat_text: str) -> str | None:
    if shot.count > SHOT_MANY_MAX:
        return f"count: {shot.count}, at most {SHOT_MANY_MAX}"
    if not shot.number:
        figures = [n for n in numbers(beat_text) if n.isdigit() and 2 <= int(n) <= SHOT_MANY_MAX]
        if figures and str(shot.count) not in figures:
            return f"count: {shot.count}, but the beat says {', '.join(figures)}"
        return None
    if message := _clean_problem("number", shot.number):
        return message
    words = _number_words(shot.number)
    if next(_whole_matches(words, beat_text), None) is None:
        return f"number: {shot.number!r} is not the whole number in the beat"
    if words != _number_words(str(shot.count)):
        return f"number: {shot.number!r} is not the count {shot.count}"
    return None


def _year_problem(field: str, value: str, year: Year, beat_text: str) -> str | None:
    words = _number_words(value)
    if words and words[-1] in _ERAS:
        words = words[:-1]
    elif words and words[0] in _ERAS:
        words = words[1:]
    after = list(_whole_matches(words, beat_text))
    if not after:
        return f"{field}: {value!r} is not the whole date in the beat"
    dated = [word for word in after if word not in ("year", "years")]
    if not dated:
        return f"{field}: {value!r} is a duration in the beat, not a year"
    if year.value >= 0 and all(_ERAS.get(word) == "BC" for word in dated):
        return f"{field}: {value!r} is BC in the beat"
    if year.value < 0 and not any(_ERAS.get(w.text) == "BC" for w in _beat_words(beat_text)):
        return f"{field}: {value!r} is BC, but the beat never says BC"
    return None


def _timeline_problem(shot: Any, beat_text: str) -> str | None:
    given = [(f, v) for f, v in (("start", shot.start), ("end", shot.end)) if v]
    # Clean, short text only reaches timeline_years, which quotes it in its errors.
    for field, value in given:
        if message := _clean_problem(field, value):
            return message
    try:
        years = timeline_years(shot.start, shot.end)
    except ValueError as error:
        return str(error)
    found = (_year_problem(f, v, year, beat_text) for (f, v), year in zip(given, years, strict=True))
    return next((message for message in found if message), None)


def _shot_problems(shot: Any, beat_text: str) -> Iterator[str]:
    if shot.kind == "locate":
        if len(shot.place) > TOON_PLACE_MAX_CHARS or shot.place.lower() not in _place_names():
            yield f"place: {shot.place[:TOON_PLACE_MAX_CHARS]!r} is not a known place"
    check = {"many": _many_problem, "timeline": _timeline_problem}.get(shot.kind)
    if check and (message := check(shot, beat_text)):
        yield message
    for kind, first, second in _SHOT_PAIRS:
        if shot.kind == kind and getattr(shot, first) == getattr(shot, second):
            yield f"{kind} names {getattr(shot, first)!r} twice"


def predicted_seconds(text: str) -> float:
    """Spoken length from syllables at SPEECH_SYLLABLES_PER_MIN plus the pauses the voice inserts."""
    pauses = sentence_pauses(text, SPEECH_SENTENCE_PAUSE_S, SPEECH_QUESTION_PAUSE_S)
    return syllables(text) / SPEECH_SYLLABLES_PER_MIN * 60 + sum(p for _, p in pauses)


def _fields(script: Script) -> Iterator[tuple[str, str]]:
    """Every spoken or published text with its label."""
    yield "title", script.title
    yield "description", script.description
    for number, tag in enumerate(script.tags, 1):
        yield f"tag {number}", tag
    yield "hook", script.hook
    for number, scene in enumerate(script.scenes, 1):
        yield f"scene {number} narration", scene.narration
        yield f"scene {number} on_screen_text", scene.on_screen_text
    yield "loop_line", script.loop_line


def _normalised(text: str) -> str:
    """NFKD folds full-width forms; it leaves the ideographic full stops alone, and IDNA treats
    them as dots, so they are mapped by hand. Marks (Mn, Me) are then dropped so an invisible one,
    such as a variation selector, cannot split a domain. Decomposing first means an accent leaves
    its letter behind ("café" reads as "cafe") and "<" + U+0338 reads as "<", where NFC would
    compose it into U+226E."""
    folded = unicodedata.normalize("NFKD", text).replace("。", ".").replace("｡", ".")
    return "".join(char for char in folded if unicodedata.category(char) not in _MARK_CATEGORIES)


def _hides_ascii_digit(char: str) -> bool:
    """Some symbols (U+32C0 "1月", U+3358 "0点") are not number categories but fold to ASCII digits."""
    return any("0" <= part <= "9" for part in unicodedata.normalize("NFKD", char))


def _text_problem(label: str, text: str) -> str | None:
    folded = _normalised(text)
    lowered = folded.lower()
    if "://" in lowered or "www." in lowered or _DOMAIN_LIKE.search(folded):
        return f"{label}: contains a URL"
    if "<" in folded or ">" in folded:
        return f"{label}: contains < or >"
    for char in text:
        category = unicodedata.category(char)
        newline_ok = char == "\n" and label == "description"
        if category in _BAD_CATEGORIES or (category == "Cc" and not newline_ok):
            return f"{label}: contains a control or invisible character (U+{ord(char):04X})"
        if char > "\x7f" and (category in _NUMBER_CATEGORIES or _hides_ascii_digit(char)):
            return f"{label}: contains a non-ASCII number character (U+{ord(char):04X})"
    return None


def _length_problems(script: Script) -> Iterator[str]:
    low, high = TIKTOK_WORDS
    words = len(script.narration_words())
    if not low <= words <= high:
        yield f"narration: {words} words, must be {low} to {high}"
    seconds = predicted_seconds(script.narration_text())
    if not TIKTOK_SECONDS[0] <= seconds <= TIKTOK_SECONDS[1]:
        yield (f"narration: predicted {seconds:.1f} seconds, must be "
               f"{TIKTOK_SECONDS[0]} to {TIKTOK_SECONDS[1]}")
    chars = len(script.narration_text())
    if chars > NARRATION_MAX_CHARS:
        yield f"narration: {chars} characters, at most {NARRATION_MAX_CHARS}"
    if len(script.scenes) > SCENES_MAX:
        yield f"scenes: {len(script.scenes)} scenes, at most {SCENES_MAX}"
    if len(script.title) > TITLE_MAX_CHARS:
        yield f"title: {len(script.title)} characters, at most {TITLE_MAX_CHARS}"
    if len(script.description) > DESCRIPTION_MAX_CHARS:
        yield f"description: {len(script.description)} characters, at most {DESCRIPTION_MAX_CHARS}"
    if len(script.tags) > TAGS_MAX:
        yield f"tags: {len(script.tags)} tags, at most {TAGS_MAX}"
    for number, tag in enumerate(script.tags, 1):
        if not tag.strip():
            yield f"tag {number}: blank"
        elif len(tag) > TAG_MAX_CHARS:
            yield f"tag {number}: {len(tag)} characters, at most {TAG_MAX_CHARS}"
    total = sum(len(tag) for tag in script.tags)
    if total > TAGS_TOTAL_MAX_CHARS:
        yield f"tags: {total} characters in total, at most {TAGS_TOTAL_MAX_CHARS}"
    for number, scene in enumerate(script.scenes, 1):
        if len(scene.on_screen_text) > ON_SCREEN_TEXT_MAX_CHARS:
            yield (f"scene {number} on_screen_text: {len(scene.on_screen_text)} characters, "
                   f"at most {ON_SCREEN_TEXT_MAX_CHARS}")


def _item_problems(where: str, kind: Any, items: Any) -> Iterator[str]:
    """Rules for one diagram scene's `items`; `where` is "scene N"."""
    if not isinstance(items, list):
        yield f"{where} items: must be a list of label and value pairs"
        return
    low, high = DIAGRAM_ITEMS.get(kind, (1, VISUAL_ITEMS_MAX))
    if not low <= len(items) <= high:
        yield f"{where} items: needs {low} to {high} label and value pairs"
        return
    for number, item in enumerate(items, 1):
        label = f"{where} item {number}"
        if not (isinstance(item, dict) and set(item) == {"label", "value"}
                and all(isinstance(item[k], str) for k in item)):
            yield f"{label}: items must be label and value strings only"
            continue
        yield from _item_text_problems(label, item)
        if message := _value_problem(label, kind, item["value"]):
            yield message
    values = [i["value"] for i in items if isinstance(i, dict) and isinstance(i.get("value"), str)]
    if kind == "steps" and len({bool(v) for v in values}) > 1:
        yield f"{where} items value: steps values must be all empty or all set"
    units = {_unit(v) for v in values} if kind == "compare" else set()
    if None not in units and len(units) > 1:
        yield f"{where} items value: compare values must share one unit"


def _unit(value: str) -> tuple[bool, str] | None:
    """The "$" prefix and the letters after the number of a counter-style value, None if it is not one."""
    match = _COUNTER.fullmatch(value)
    return (value.startswith("$"), match.group(2) or "") if match else None


def _value_problem(label: str, kind: Any, value: str) -> str | None:
    """Format of one value; `kind` is a diagram kind or an overlay kind."""
    if kind == "steps" or kind not in _VALUE_FORMATS:
        return None
    if not _VALUE_FORMATS[kind].fullmatch(value):
        return f"{label} value: not a valid {kind} value"
    if kind == "percent" and int(value.rstrip("%")) > 100:
        return f"{label} value: a percent is at most 100%"
    if kind == "timer" and not 1 <= int(value) <= OVERLAY_TIMER_MAX_S:
        return f"{label} value: a timer is 1 to {OVERLAY_TIMER_MAX_S} seconds"
    return None


def _item_text_problems(label: str, item: dict[str, str]) -> Iterator[str]:
    if not item["label"].strip():
        yield f"{label} label: blank"
    for field, cap in (("label", VISUAL_LABEL_MAX_CHARS), ("value", VISUAL_VALUE_MAX_CHARS)):
        if len(item[field]) > cap:
            yield f"{label} {field}: {len(item[field])} characters, at most {cap}"
        if message := _text_problem(f"{label} {field}", item[field]):
            yield message


def _overlay_problems(where: str, overlay: Any) -> Iterator[str]:
    label = f"{where} overlay"
    if not (isinstance(overlay, dict) and set(overlay) == {"kind", "label", "value"}
            and all(isinstance(v, str) for v in overlay.values())):
        yield f"{label}: must be kind, label and value strings only"
    elif overlay["kind"] not in OVERLAY_KINDS:
        yield f"{label} kind: not an approved overlay kind"
    else:
        yield from _item_text_problems(label, overlay)
        if message := _value_problem(label, overlay["kind"], overlay["value"]):
            yield message


def _painted_problems(script: Script) -> Iterator[str]:
    images = overlays = 0
    for number, scene in enumerate(script.scenes, 1):
        where = f"scene {number}"
        data = scene.visual.data
        images += "image" in data
        overlays += "overlay" in data
        if "image" in data:
            image = data["image"]
            if not isinstance(image, str) or not image.strip():
                yield f"{where} image: must be a non-blank prompt"
            elif len(image) > IMAGE_PROMPT_MAX_CHARS:
                yield f"{where} image: {len(image)} characters, at most {IMAGE_PROMPT_MAX_CHARS}"
            elif message := _text_problem(f"{where} image", image):
                yield message
        for key, choices in (("camera", CAMERA_MOVES), ("motion", MOTION_LAYERS)):
            if key in data and data[key] not in choices:
                yield f"{where} {key}: not an approved {key}"
        if "overlay" in data:
            yield from _overlay_problems(where, data["overlay"])
    if images > IMAGES_PER_VIDEO[1]:
        yield f"images: {images} images, at most {IMAGES_PER_VIDEO[1]}"
    if overlays > VISUAL_DATA_SCENES_MAX:
        yield f"overlays: {overlays} overlays, at most {VISUAL_DATA_SCENES_MAX}"
    if images and "image" not in script.scenes[0].visual.data:
        yield "scene 1 image: needed when any scene has an image"


def _diagram_problems(script: Script) -> Iterator[str]:
    text_chars = sum(len(scene.on_screen_text) for scene in script.scenes)
    for number, scene in enumerate(script.scenes, 1):
        where = f"scene {number}"
        data = scene.visual.data
        if "diagram" in data and data["diagram"] not in DIAGRAM_KINDS:
            yield f"{where} diagram: not an approved diagram"
        if "diagram" in data and "items" not in data:
            yield f"{where} items: a diagram needs items"
        if "items" in data and "diagram" not in data:
            yield f"{where} diagram: items need a diagram kind"
        if "items" not in data:
            continue
        items = data["items"]
        kind = data.get("diagram")
        yield from _item_problems(where, kind if kind in DIAGRAM_KINDS else None, items)
        if isinstance(items, list):
            text_chars += sum(
                len(item[k]) for item in items if isinstance(item, dict) for k in ("label", "value")
                if isinstance(item.get(k), str)
            )
    if text_chars > DIAGRAM_TEXT_MAX_CHARS:
        yield (f"visual items and on_screen_text: {text_chars} characters in total, "
               f"at most {DIAGRAM_TEXT_MAX_CHARS}")


def _visual_problems(script: Script) -> Iterator[str]:
    painted = script.template in PAINTED_TEMPLATES
    allowed = _PAINTED_KEYS if painted else _DIAGRAM_KEYS
    for number, scene in enumerate(script.scenes, 1):
        for key in scene.visual.data:
            if key not in allowed:
                yield f"scene {number} {key!r}: not an allowed visual key"
    yield from (_painted_problems if painted else _diagram_problems)(script)


@functools.cache
def _place_names() -> frozenset[str]:
    world = json.loads(_WORLD.read_text(encoding="utf-8"))
    return frozenset(place["name"].lower() for group in world.values() for place in group)


def _word_key(word: str) -> str:
    return "".join(char for char in word.lower() if char.isalnum())


def _cast_problems(script: Script) -> Iterator[str]:
    if len(script.cast) > CAST_MAX:
        yield f"cast: {len(script.cast)} members, at most {CAST_MAX}"
    for number, member in enumerate(script.cast, 1):
        label = f"cast {number}"
        if len(member.id) > CAST_ID_MAX_CHARS:
            yield f"{label} id: {len(member.id)} characters, at most {CAST_ID_MAX_CHARS}"
        if len(member.prompt) > CAST_PROMPT_MAX_CHARS:
            yield (f"{label} prompt: {len(member.prompt)} characters, "
                   f"at most {CAST_PROMPT_MAX_CHARS}")
        if message := _text_problem(f"{label} prompt", member.prompt):
            yield message
        if member.kind is None:
            yield f"{label} kind: missing"


def _cue_problems(where: str, scene: ToonScene, spoken: str) -> Iterator[str]:
    cues = [(f"beat {n} cue", beat.cue) for n, beat in enumerate(scene.beats, 1)]
    if scene.counter_kind != "none":
        cues.append(("counter_cue", scene.counter_cue))
    if scene.locate:
        cues.append(("locate cue", scene.locate.cue))
    words = {_word_key(word) for word in spoken.split()} - {""}
    for name, cue in cues:
        # _word_key drops punctuation, so the match below cannot catch markup or bidi marks.
        if message := _text_problem(f"{where} {name}", cue):
            yield message
        elif len(cue) > TOON_CUE_MAX_CHARS:
            yield f"{where} {name}: {len(cue)} characters, at most {TOON_CUE_MAX_CHARS}"
        elif _word_key(cue) not in words:
            yield f"{where} {name}: not a word of the scene's narration"


def _toon_scene_problems(where: str, scene: ToonScene, cast_ids: set[str]) -> Iterator[str]:
    if len(scene.members) > TOON_MEMBERS_MAX:
        yield f"{where} members: {len(scene.members)}, at most {TOON_MEMBERS_MAX}"
    if len(scene.beats) > TOON_BEATS_MAX:
        yield f"{where} beats: {len(scene.beats)}, at most {TOON_BEATS_MAX}"
    low, high = TOON_COUNT
    for member in scene.members:
        if member.id not in cast_ids:
            yield f"{where} member {member.id!r}: not in the cast"
        if not low <= member.count <= high:
            yield f"{where} member count: {member.count}, must be {low} to {high}"
    if (scene.grid_rows or 0) * (scene.grid_cols or 0) > TOON_GRID_CELLS_MAX:
        yield f"{where} grid: more than {TOON_GRID_CELLS_MAX} cells"
    if scene.locate:
        place = scene.locate.place
        if len(place) > TOON_PLACE_MAX_CHARS or place.lower() not in _place_names():
            yield f"{where} locate place: not a name in assets/geo/world.json"
    if scene.counter_kind != "none":
        label = f"{where} counter"
        item = {"label": scene.counter_label, "value": scene.counter_value}
        yield from _item_text_problems(label, item)
        if message := _value_problem(label, scene.counter_kind, scene.counter_value):
            yield message


def _beat_problems(where: str, scene: ToonScene, words: list[str]) -> Iterator[str]:
    """Beat order and camera sense; `words` are the scene's word keys in spoken order."""
    at = 0
    for number, beat in enumerate(scene.beats, 1):
        key = _word_key(beat.cue)
        if key in words[at:]:
            at = words.index(key, at)
        elif key in words:  # a word the scene never says is the cue rule's problem
            yield f"{where} beat {number} cue: out of spoken order"
        if beat.camera in ("pull_out", "follow") and beat.motion == "still":
            yield f"{where} beat {number} camera: {beat.camera} needs a moving subject"


def _counter_problems(where: str, scene: ToonScene, words: list[str], headline: str) -> Iterator[str]:
    if scene.counter_kind == "none":
        return
    low, high = TOON_YEAR_RANGE
    value = scene.counter_value
    if (scene.counter_kind == "counter" and _BARE_COUNT.fullmatch(value)
            and low <= int(value.replace(",", "")) <= high):
        yield f"{where} counter value: a year, not a count"
    label = [key for word in scene.counter_label.split() if (key := _word_key(word))]
    if set(label) - set(words):
        yield f"{where} counter label: uses a word the scene does not say"
    if label and label == [key for word in headline.split() if (key := _word_key(word))]:
        yield f"{where} counter label: repeats the headline"


def _meaning_problems(
    where: str, scene: ToonScene, spoken: str, headline: str, kinds: dict[str, str | None],
) -> Iterator[str]:
    """The T8 rules on one toon scene: what is shown must follow what is said."""
    words = [key for word in spoken.split() if (key := _word_key(word))]
    for member in scene.members:
        if member.accent and kinds.get(member.id) == "character":
            yield f"{where} member {member.id!r}: a character is never the accent"
    yield from _beat_problems(where, scene, words)
    yield from _counter_problems(where, scene, words, headline)
    theory = any(beat.frame == "theory" for beat in scene.beats)
    if theory and "?" not in spoken and not set(words) & set(TOON_THEORY_WORDS):
        yield f"{where} theory beat: the scene names no theory and asks no question"


def _toon_problems(script: Script) -> Iterator[str]:
    yield from _cast_problems(script)
    if not any(scene.visual.data for scene in script.scenes):
        return  # no specs at all: the director plans the shots. A mix is a damaged toon script.
    kinds: dict[str, str | None] = {member.id: member.kind for member in script.cast}
    for number, scene in enumerate(script.scenes, 1):
        where = f"scene {number}"
        try:
            toon = ToonScene.model_validate(scene.visual.data)
        except ValidationError as error:
            first = error.errors()[0]
            field = ".".join(str(part) for part in first["loc"])
            yield f"{where}: not a toon scene, {field!r}: {first['msg']}"
            continue
        hook = [script.hook] if number == 1 else []
        loop = [script.loop_line] if number == len(script.scenes) else []
        spoken = " ".join([*hook, scene.narration, *loop])
        yield from _cue_problems(where, toon, spoken)
        yield from _toon_scene_problems(where, toon, set(kinds))
        yield from _meaning_problems(where, toon, spoken, scene.on_screen_text, kinds)


def problems(script: Script) -> list[str]:
    """Every reason `script` may not be published, one short line each naming the field
    (for example "title: 104 characters, at most 100"). Empty means the script is fine.

    Rules:
    - Word count of `script.narration_words()` inside `TIKTOK_WORDS` (inclusive) as a size cap,
      `predicted_seconds(script.narration_text())` inside `TIKTOK_SECONDS`, and
      `len(script.narration_text())` at most `NARRATION_MAX_CHARS`.
    - At most `SCENES_MAX` scenes.
    - Title at most `TITLE_MAX_CHARS` characters, description at most `DESCRIPTION_MAX_CHARS`, at
      most `TAGS_MAX` tags, each non-blank and at most `TAG_MAX_CHARS`, `TAGS_TOTAL_MAX_CHARS` summed.
      Every scene's on_screen_text at most `ON_SCREEN_TEXT_MAX_CHARS`, any template.
    - Spoken and published fields (title, description, every tag, hook, every scene's narration and
      on_screen_text, loop_line) contain no URL: no `://`, no `www.` and no bare domain (Unicode
      letters, digits, underscores or hyphens, a dot, then a TLD of 2 or more letters), any case.
      Text is NFKD-normalised first, with U+3002 and U+FF61 read as dots, so full-width look-alikes
      count, and combining marks (Mn, Me) are dropped so an invisible one cannot split a domain.
      Decimals ("3.5") and one-letter abbreviations ("U.S.") are not domains.
    - The same fields contain no `<` or `>`, full-width forms and ones followed by a combining mark
      included (YouTube rejects them in titles and descriptions, and in the PR body they could hide
      text as HTML), no control character (Unicode category Cc, except a newline in the
      description), and no format, unassigned, private-use or surrogate character (Cf, Cn, Co, Cs:
      bidi controls, zero-width characters and reserved default-ignorables). The control and
      invisible check runs on the raw text, so normalisation cannot hide one.
    - The same fields contain no number character other than ASCII 0 to 9 (Unicode category Nd,
      Nl or No, or any character that NFKD-folds to an ASCII digit: full-width and Arabic-Indic
      digits, superscripts, fractions, Roman numerals, "1月" symbols), so the exact fact-check
      cannot be passed a wrong number it does not read. Checked on the raw text.
    - A script with a non-empty `cast` gets these rules in place of the visual.data rule below,
      whatever its template: at most `CAST_MAX` members, ids at most `CAST_ID_MAX_CHARS`, prompts at
      most `CAST_PROMPT_MAX_CHARS` and through the text checks, and every member has a `kind`. With
      every scene's visual.data empty it waits for its shots and only these cast rules apply.
      Otherwise it is a toon script: every scene's visual.data parses as a `ToonScene`; members are
      cast ids; at most `TOON_MEMBERS_MAX` members, `TOON_BEATS_MAX` beats, counts inside `TOON_COUNT` and
      `TOON_GRID_CELLS_MAX` grid cells. Each beat, counter and locate cue passes the text checks, is at most
      `TOON_CUE_MAX_CHARS` and one word of its scene's narration (scene 1 also the hook, the last
      scene also the loop line), lower-cased with all but letters and digits dropped. A locate place
      is a name in assets/geo/world.json, any case. A counter's value and label follow the overlay
      caps, value formats and text checks. Facts are matched by the batch, not here.
    - T8 rules on a toon script (task p3g-spec-rules, owner 2026-12-12). What a scene says is the
      hook (scene 1 only), then its narration, then the loop line (last scene only); words compare
      as the cue rule's do. Every cast member has a `kind` (None is a problem naming the cast
      member). A member whose cast kind is "character" is never the accent. Beats follow what the
      scene says: each cue matches the first word at or after the previous beat's matched word (two
      beats may share one). A pull_out or follow beat's motion is not "still". A "counter" value of
      digits and commas only that reads as a whole number inside `TOON_YEAR_RANGE` (inclusive) is a
      year and a problem. Every word of a counter label is a word the scene says, and the label's
      words never equal the headline's (on_screen_text). A scene with a theory beat says a word of
      `TOON_THEORY_WORDS` or holds a "?".
    - Without a cast: scene `visual.data` keys are all optional.
      A `PAINTED_TEMPLATES` script allows image (non-blank
      prompt, at most `IMAGE_PROMPT_MAX_CHARS`, at most `IMAGES_PER_VIDEO[1]` per script, scene 1
      needs one when any scene has one), camera, motion and overlay ({kind, label, value}, at most
      `VISUAL_DATA_SCENES_MAX` per script, value formats per kind). A `DIAGRAM_TEMPLATES` script
      allows diagram and items together (item count and value format per kind, a compare's two
      values sharing one unit: the same "$" prefix and the same letters after the number, exact
      case, a space before them ignored). Its labels, values and every scene's on_screen_text sum
      to at most `DIAGRAM_TEXT_MAX_CHARS`. Any other key, such as set or pose, is rejected. Labels and
      values go through the text checks above. Messages name the scene and the field.
    """
    found = list(_length_problems(script))
    found += [m for label, text in _fields(script) if (m := _text_problem(label, text))]
    if script.shots is not None:
        found += [*_cast_problems(script), *shot_problems(script)]
    else:
        found += _toon_problems(script) if script.cast else _visual_problems(script)
    return found


def loop_line_problem(script: Script) -> str | None:
    """Why the loop line ends a sentence, or None. It must stop mid-sentence so the hook's first
    words finish it on replay. Trailing whitespace, closing quotes and brackets are looked through;
    ".", "!", "?" or "…" is then a problem. New scripts only: `problems` does not call this."""
    if _LOOP_TAIL.sub("", script.loop_line).endswith((".", "!", "?", "…")):
        return "loop_line: ends a sentence; stop mid-sentence so the hook finishes it"
    return None


def hook_problem(script: Script) -> str | None:
    """Why the hook is too long, or None. Words are counted as spoken (`spell_numbers`), at most
    `HOOK_MAX_WORDS`. New scripts only: `problems` does not call this."""
    count = len(spell_numbers(script.hook).split())
    if count > HOOK_MAX_WORDS:
        return f"hook: {count} spoken words, at most {HOOK_MAX_WORDS}"
    return None

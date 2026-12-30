"""Word-by-word .ass captions for a 1080x1920 frame (task p1-captions-ass). Pure functions, no IO."""

from collections.abc import Callable

from pipeline.constants import (
    BOARD_CAPTION_OUTLINE_PX,
    BOARD_CAPTION_OUTLINE_RGB,
    BOARD_CAPTION_RGB,
    BOARD_CAPTION_SIZE,
    BOARD_CAPTION_TOP,
    CAPTION_FONT_NAME,
    CAPTION_FONT_SIZE,
    CAPTION_MAX_WORDS_PER_LINE,
    CAPTION_POS_Y,
    HEIGHT,
    SAFE_BOTTOM_PX,
    SAFE_LEFT_PX,
    SAFE_RIGHT_PX,
    TOON_CAP_BORD,
    TOON_CAPTION_Y,
    TOON_RGB,
    WIDTH,
)
from pipeline.schema import WordTiming

STYLE_NAME = "Caption"
# ASS colours are &HAABBGGRR; the current word is yellow, the rest white.
WHITE = "&H00FFFFFF"
HIGHLIGHT = "&H0000FFFF"
BLACK = "&H00000000"
POS_X = (SAFE_LEFT_PX + SAFE_RIGHT_PX) / 2
POS_Y = CAPTION_POS_Y
# Zero-width space: stops a backslash from forming a control code (\N, \n, \h) with the next character.
ZWSP = "​"


def escape_ass_text(word: str) -> str:
    """Make `word` safe as ASS dialogue text, so it shows exactly as written.

    `{` and `}` must not open or close an override block: each is written as `\\{` and `\\}`.
    A backslash must not form a control code such as `\\N`, `\\n` or `\\h`. Text without these
    characters, including any unicode, is returned unchanged.
    """
    # Backslash first, so the ones added for the braces are not touched. ASS has no escape for a
    # literal backslash, so a zero-width space after it keeps it from joining the next character.
    return word.replace("\\", "\\" + ZWSP).replace("{", "\\{").replace("}", "\\}")


def _ass_time(seconds: float) -> str:
    centiseconds = round(seconds * 100)
    hours, rest = divmod(centiseconds, 360000)
    minutes, rest = divmod(rest, 6000)
    return f"{hours}:{minutes:02d}:{rest // 100:02d}.{rest % 100:02d}"


def _header(text: str = WHITE, outline: str = BLACK, border: float = 6,
            size: int = CAPTION_FONT_SIZE) -> list[str]:
    style_format = (
        "Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, "
        "Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding"
    )
    style = (
        f"{STYLE_NAME},{CAPTION_FONT_NAME},{size},{text},{text},{outline},{BLACK},"
        f"1,0,0,0,100,100,0,0,1,{border},0,5,{SAFE_LEFT_PX},{WIDTH - SAFE_RIGHT_PX},0,1"
    )
    return [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {WIDTH}",
        f"PlayResY: {HEIGHT}",
        "",
        "[V4+ Styles]",
        f"Format: {style_format}",
        f"Style: {style}",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]


def _line_text(words: list[str], current: int, pos_y: float, highlight: str | None) -> str:
    shown = [
        f"{{\\1c{highlight}&}}{word}{{\\r}}" if i == current and highlight else word
        for i, word in enumerate(map(escape_ass_text, words))
    ]
    return f"{{\\pos({POS_X:g},{pos_y:g})}}" + " ".join(shown)


def build_ass(timings: list[WordTiming], words_per_line: int = CAPTION_MAX_WORDS_PER_LINE) -> str:
    """Return the text of a complete .ass file showing `timings` word by word.

    - `[Script Info]` sets `PlayResX: 1080` and `PlayResY: 1920` (WIDTH and HEIGHT).
    - `[Events]` holds exactly one `Dialogue:` line per word, in word order. Its Start is the
      word's start; its End is no earlier than the word's end and no later than the next word's
      start, or the word's own end if that is later (the last word ends at its own end). Times use
      `H:MM:SS.cc`, rounded to the nearest centisecond.
    - Each Dialogue shows the current line of at most `words_per_line` words with the current
      word highlighted; its text contains `escape_ass_text(word)` outside override blocks.
    - Each Dialogue places its text with one `\\pos(x,y)`, x and y plain numbers, at the
      horizontal centre of the safe zone (x == (SAFE_LEFT_PX + SAFE_RIGHT_PX) / 2) and with room
      for wrapped lines above and below (SAFE_TOP_PX + 2 * CAPTION_FONT_SIZE <= y <=
      SAFE_BOTTOM_PX - 2 * CAPTION_FONT_SIZE).
    - Nothing is cut off: libass wraps every event, `\\pos` or not, to the width the margins
      leave. So the style has Alignment 5 (centred), MarginL == SAFE_LEFT_PX and
      MarginR == WIDTH - SAFE_RIGHT_PX; each Dialogue's own MarginL and MarginR are 0 (use the
      style's); `WrapStyle` is not 2 and no override uses `\\q2` or `\\an`. A line too wide for
      the safe zone then wraps inside it instead of running past its edges.
    - The style uses CAPTION_FONT_NAME at CAPTION_FONT_SIZE.

    Raises ValueError if `timings` is empty or `words_per_line` is below 1.
    """
    return _build(timings, words_per_line, _header(), POS_Y, HIGHLIGHT)


def _fixed_lines(timings: list[WordTiming], words_per_line: int) -> list[int]:
    """The index of the first word of the line each word is on, cut every `words_per_line` words."""
    return [i - i % words_per_line for i in range(len(timings))]


# Quotes and brackets that can follow the full stop of a sentence's last word.
_CLOSERS = "\"'\u201d\u2019)]}\u00bb"


def _sentence_lines(timings: list[WordTiming], words_per_line: int) -> list[int]:
    """Like `_fixed_lines`, but a line also ends after a word that ends a sentence."""
    firsts: list[int] = []
    first = 0
    for i in range(len(timings)):
        if i - first == words_per_line or (i > 0 and _ends_sentence(timings[i - 1].word)):
            first = i
        firsts.append(first)
    return firsts


def _ends_sentence(word: str) -> bool:
    return word.rstrip(_CLOSERS).endswith((".", "?", "!"))


def _build(timings: list[WordTiming], words_per_line: int, lines: list[str], pos_y: float,
           highlight: str | None,
           cut_lines: Callable[[list[WordTiming], int], list[int]] = _fixed_lines) -> str:
    if not timings:
        raise ValueError("timings must not be empty")
    if words_per_line < 1:
        raise ValueError("words_per_line must be at least 1")
    firsts = cut_lines(timings, words_per_line)
    for i, timing in enumerate(timings):
        first = firsts[i]
        last = i + 1
        while last < len(timings) and firsts[last] == first:
            last += 1
        line_words = [t.word for t in timings[first:last]]
        # The caption stays up until the next word starts, so there is no flicker between words.
        end = max(timing.end, timings[i + 1].start) if i + 1 < len(timings) else timing.end
        text = _line_text(line_words, i - first, pos_y, highlight)
        lines.append(f"Dialogue: 0,{_ass_time(timing.start)},{_ass_time(end)},{STYLE_NAME},,0,0,0,,{text}")
    return "\n".join(lines) + "\n"


def _ass_colour(hex6: str) -> str:
    return f"&H00{hex6[4:6]}{hex6[2:4]}{hex6[0:2]}"


def _rgb_colour(rgb: tuple[int, int, int]) -> str:
    return _ass_colour("".join(f"{v:02X}" for v in rgb))


def build_toon_ass(timings: list[WordTiming], words_per_line: int = CAPTION_MAX_WORDS_PER_LINE) -> str:
    """`build_ass` as plain toon captions (spike plain_captions): every Dialogue has the same layer,
    times, style name and text, except that its `\\pos` y is TOON_CAPTION_Y and its highlight is
    TOON_RGB["accent"]. The one style differs only in its colours (primary and secondary
    TOON_RGB["text"], outline TOON_RGB["bg"], back BLACK), Outline TOON_CAP_BORD and Shadow 0: plain
    outlined words, no box. Built directly, not by editing build_ass's text. Raises ValueError as
    `build_ass` does."""
    header = _header(_ass_colour(TOON_RGB["text"]), _ass_colour(TOON_RGB["bg"]), TOON_CAP_BORD)
    return _build(timings, words_per_line, header, TOON_CAPTION_Y, _ass_colour(TOON_RGB["accent"]))


def build_board_ass(timings: list[WordTiming], words_per_line: int = CAPTION_MAX_WORDS_PER_LINE) -> str:
    """The whiteboard caption (docs/DESIGN.md, "Caption"; p3i-render): `build_ass`'s file, events, times and
    wrapping rules, with four changes. A line ends at a sentence end: lines are cut after every word
    whose text, closing quotes and brackets dropped, ends in ".", "?" or "!", and after `words_per_line`
    words since the last cut, whichever comes first (p3i-look-contracts: "of Antikythera. The").
    Known limit: an abbreviation ("Dr.", "B.C.") also ends a line; today's scripts have none mid-sentence.
    The one style uses CAPTION_FONT_NAME at BOARD_CAPTION_SIZE, primary
    and secondary colour BOARD_CAPTION_RGB, outline colour BOARD_CAPTION_OUTLINE_RGB, Outline
    BOARD_CAPTION_OUTLINE_PX, Shadow 0 and no box (BorderStyle 1). No word is marked: a Dialogue's text has
    no colour override. Each `\\pos` y is (BOARD_CAPTION_TOP + SAFE_BOTTOM_PX) / 2, so the centred line lies
    between BOARD_CAPTION_TOP and SAFE_BOTTOM_PX. Raises ValueError as `build_ass` does."""
    header = _header(_rgb_colour(BOARD_CAPTION_RGB), _rgb_colour(BOARD_CAPTION_OUTLINE_RGB),
                     BOARD_CAPTION_OUTLINE_PX, BOARD_CAPTION_SIZE)
    return _build(timings, words_per_line, header, (BOARD_CAPTION_TOP + SAFE_BOTTOM_PX) / 2, None,
                  _sentence_lines)

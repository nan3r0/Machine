"""The visible hashtag line, shared by the YouTube upload and the approval PR body."""

import unicodedata
from collections.abc import Sequence

from pipeline import constants


def _words(tag: str) -> list[str]:
    words: list[str] = []
    current = ""
    for char in tag:
        if unicodedata.category(char)[0] in "LMN":
            current += char
        elif current:
            words.append(current)
            current = ""
    if current:
        words.append(current)
    return words


def hashtag_line(tags: Sequence[str]) -> str:
    """HASHTAG_FIXED, then one hashtag per tag in order until HASHTAGS_FROM_TAGS are made.

    A hashtag is "#" plus the tag's words joined. A word is a run of letters, marks and numbers
    (Unicode categories L, M, N); every other character separates words and is dropped. Each
    word's first character is upper-cased, the rest kept. A tag with no word, or one whose hashtag
    equals one already in the line under str.casefold() (HASHTAG_FIXED included), is skipped and
    the next tag is used. The result is joined by single spaces.
    """
    line = [constants.HASHTAG_FIXED]
    seen = {constants.HASHTAG_FIXED.casefold()}
    made = 0
    for tag in tags:
        if made >= constants.HASHTAGS_FROM_TAGS:
            break
        words = _words(tag)
        if not words:
            continue
        hashtag = "#" + "".join(word[0].upper() + word[1:] for word in words)
        if hashtag.casefold() in seen:
            continue
        seen.add(hashtag.casefold())
        line.append(hashtag)
        made += 1
    return " ".join(line)

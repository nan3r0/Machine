"""Owner decision 2026-12-07: visible hashtags (task p5-hashtags, plan
.harness/handoffs/p5-hashtags-plan.md). One shared builder, so a later TikTok publisher reuses it.

Rule: HASHTAG_FIXED, then a hashtag per tag in order until HASHTAGS_FROM_TAGS are made. A word is a
run of letters, marks and numbers (Unicode categories L, M, N); anything else separates words and
is dropped. Each word's first character is upper-cased, the rest kept. A tag with no word, or one
that gives a hashtag already in the line (case-insensitive), is skipped and the next tag is used.
"""

from collections.abc import Sequence

import pytest

from pipeline import constants
from pipeline.script.validate import problems
from tests.script.scripts import make_script


def hashtag_line(tags: Sequence[str]) -> str:
    # Imported per call so main collects this file (and skips it) before the module exists.
    from pipeline.script import hashtags
    return hashtags.hashtag_line(tags)

CASES = [
    pytest.param(["ocean mysteries", "solved mysteries", "science"],
                 "#Shorts #OceanMysteries #SolvedMysteries #Science", id="three-tags"),
    pytest.param(["a", "b", "c", "d", "e"], "#Shorts #A #B #C", id="only-the-first-three"),
    pytest.param([], "#Shorts", id="no-tags"),
    pytest.param(["bermuda triangle"], "#Shorts #BermudaTriangle", id="one-tag"),
    pytest.param(["area 51", "rock & roll", "who's-there?"], "#Shorts #Area51 #RockRoll #WhoSThere",
                 id="digits-and-punctuation"),
    pytest.param(["🌊🌊", "deep 🌊 sea", "  ", "NASA"], "#Shorts #DeepSea #NASA", id="emoji-and-blank"),
    pytest.param(["mystères océan", "zürich", "東京"], "#Shorts #MystèresOcéan #Zürich #東京",
                 id="unicode-letters"),
    pytest.param(["café secrets"], "#Shorts #CaféSecrets", id="combining-mark-kept"),
    pytest.param(["iPhone"], "#Shorts #IPhone", id="first-letter-upper-rest-kept"),
    pytest.param(["ocean", "Ocean", "OCEAN", "deep sea", "deep-sea", "science"],
                 "#Shorts #Ocean #DeepSea #Science", id="duplicates-dropped"),
    pytest.param(["shorts", "the bloop", "sound", "extra"], "#Shorts #TheBloop #Sound #Extra",
                 id="fixed-tag-not-repeated"),
]


@pytest.mark.parametrize(("tags", "expected"), CASES)
def test_hashtag_line(tags: list[str], expected: str) -> None:
    assert hashtag_line(tags) == expected


def test_line_reads_the_constants_at_call_time(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(constants, "HASHTAG_FIXED", "#Mystery")
    monkeypatch.setattr(constants, "HASHTAGS_FROM_TAGS", 1)
    assert hashtag_line(["ocean", "science"]) == "#Mystery #Ocean"


def test_never_more_than_four_hashtags() -> None:
    tags = [f"tag {chr(ord('a') + n)}" for n in range(constants.TAGS_MAX)]
    line = hashtag_line(tags)
    assert line.split(" ") == ["#Shorts", "#TagA", "#TagB", "#TagC"]
    assert line.count("#") == 1 + constants.HASHTAGS_FROM_TAGS == 4


def test_line_passes_the_published_field_rules() -> None:
    """A tag that passed validate gives a line that passes it too, as a description line."""
    tags = ["ocean mysteries", "rock & roll", "who's-there?"]
    line = hashtag_line(tags)
    assert problems(make_script(tags=tags)) == []
    assert problems(make_script(tags=tags, description=line)) == []
    assert "<" not in line and ">" not in line and "\n" not in line


def test_acceptance() -> None:
    assert constants.HASHTAG_FIXED == "#Shorts"
    assert constants.HASHTAGS_FROM_TAGS == 3
    assert hashtag_line(["ocean mysteries", "solved mysteries", "science", "the bloop"]) == (
        "#Shorts #OceanMysteries #SolvedMysteries #Science")

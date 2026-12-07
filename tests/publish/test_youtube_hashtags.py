"""Owner decision 2026-12-07: the uploaded description ends with a visible hashtag line (task
p5-hashtags). Added at publish time, so the committed script keeps its own description.

Description sent = script description, YOUTUBE_CREDIT_SEPARATOR, YOUTUBE_CREDIT_LINE,
YOUTUBE_CREDIT_SEPARATOR, hashtag line. Hashtag rule in tests/script/test_hashtags.py. Expected
values are written out here, never taken from the code under test.
"""

import json
import urllib.request
from pathlib import Path
from typing import Any

import pytest

from pipeline import constants
from pipeline.publish import youtube
from pipeline.schema import Script
from pipeline.script import validate
from tests.publish.youtube_fakes import FakeOpen, session, token, video
from tests.script.scripts import make_script

CREDIT = "Sources: Wikipedia (CC BY-SA 4.0) or public records. Narrated with a synthetic voice."
ENV = {"YOUTUBE_CLIENT_ID": "1234567890-fakeclient.apps.googleusercontent.com",
       "YOUTUBE_CLIENT_SECRET": "GOCSPX-FAKE-client-secret-0123456789",
       "YOUTUBE_REFRESH_TOKEN": "1//0FAKE-refresh-token-abcdefghijklmnop"}
PROXY_VARS = ["http_proxy", "https_proxy", "all_proxy", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY",
              "no_proxy", "NO_PROXY"]


@pytest.fixture(autouse=True)
def credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    for name, value in ENV.items():
        monkeypatch.setenv(name, value)
    for name in PROXY_VARS:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def mp4(tmp_path: Path) -> Path:
    path = tmp_path / "final.mp4"
    path.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"\x01" * constants.MIN_FILE_BYTES)
    return path


def install(monkeypatch: pytest.MonkeyPatch, *outcomes: Any) -> FakeOpen:
    fake = FakeOpen(*outcomes)
    monkeypatch.setattr(urllib.request.OpenerDirector, "open", fake)
    return fake


def sent_description(monkeypatch: pytest.MonkeyPatch, mp4: Path, script: Script) -> str:
    assert validate.problems(script) == []
    fake = install(monkeypatch, token(), session(), video())
    youtube.upload(script, mp4)
    data = fake.requests[1].data
    assert isinstance(data, bytes)
    description = json.loads(data.decode("utf-8"))["snippet"]["description"]
    assert isinstance(description, str)
    return description


def test_exact_description(monkeypatch: pytest.MonkeyPatch, mp4: Path) -> None:
    script = make_script(description="Source: NOAA National Ocean Service, Ocean Facts.\n#mystery #ocean",
                         tags=["ocean mysteries", "solved mysteries", "science", "the bloop"])
    assert sent_description(monkeypatch, mp4, script) == (
        "Source: NOAA National Ocean Service, Ocean Facts.\n#mystery #ocean\n\n"
        f"{CREDIT}\n\n"
        "#Shorts #OceanMysteries #SolvedMysteries #Science")


TAG_CASES = [
    pytest.param(["science"], "#Shorts #Science", id="one-tag"),
    pytest.param([], "#Shorts", id="no-tags"),
    pytest.param(["rock & roll", "🌊 deep sea", "area 51"], "#Shorts #RockRoll #DeepSea #Area51",
                 id="punctuation-emoji-digits"),
    pytest.param(["ocean", "OCEAN", "shorts", "océan"], "#Shorts #Ocean #Océan", id="duplicates"),
]


@pytest.mark.parametrize(("tags", "line"), TAG_CASES)
def test_last_line_is_the_hashtag_line(monkeypatch: pytest.MonkeyPatch, mp4: Path, tags: list[str],
                                       line: str) -> None:
    script = make_script(description="Plain description.", tags=tags)
    assert sent_description(monkeypatch, mp4, script) == f"Plain description.\n\n{CREDIT}\n\n{line}"


def test_tags_and_committed_script_are_unchanged(monkeypatch: pytest.MonkeyPatch, mp4: Path) -> None:
    script = make_script(tags=["ocean mysteries", "solved mysteries", "science"])
    before = script.model_dump()
    fake = install(monkeypatch, token(), session(), video())
    youtube.upload(script, mp4)
    data = fake.requests[1].data
    assert isinstance(data, bytes)
    assert json.loads(data)["snippet"]["tags"] == ["ocean mysteries", "solved mysteries", "science"]
    assert script.model_dump() == before


def test_longest_description_fits_youtube_bytes(monkeypatch: pytest.MonkeyPatch, mp4: Path) -> None:
    """Every capped field at 4 UTF-8 bytes a character: a 1000-character description and three
    30-character tags of one 4-byte letter each."""
    letter = "\U0001d400"  # MATHEMATICAL BOLD CAPITAL A, a letter (Lu) of 4 UTF-8 bytes
    tags = [letter * constants.TAG_MAX_CHARS, "b" + letter * (constants.TAG_MAX_CHARS - 1),
            "c" + letter * (constants.TAG_MAX_CHARS - 1)]
    script = make_script(description="\U0001f30a" * constants.DESCRIPTION_MAX_CHARS, tags=tags)
    description = sent_description(monkeypatch, mp4, script)
    line = f"#Shorts #{tags[0]} #B{tags[1][1:]} #C{tags[2][1:]}"
    assert description.endswith(f"{CREDIT}\n\n{line}")
    assert len(description.encode("utf-8")) <= constants.YOUTUBE_DESCRIPTION_MAX_BYTES


def test_worst_case_tail_fits_by_arithmetic() -> None:
    """The longest hashtag line: the fixed tag plus HASHTAGS_FROM_TAGS hashtags of TAG_MAX_CHARS
    4-byte characters, each after a space and a '#'."""
    line = len(constants.HASHTAG_FIXED.encode("utf-8")) + constants.HASHTAGS_FROM_TAGS * (
        2 + 4 * constants.TAG_MAX_CHARS)
    tail = 2 * len(constants.YOUTUBE_CREDIT_SEPARATOR) + len(constants.YOUTUBE_CREDIT_LINE.encode("utf-8"))
    assert constants.DESCRIPTION_MAX_CHARS * 4 + tail + line <= constants.YOUTUBE_DESCRIPTION_MAX_BYTES


def test_description_has_no_url_or_angle_bracket(monkeypatch: pytest.MonkeyPatch, mp4: Path) -> None:
    script = make_script(tags=["deep sea", "who's-there?", "rock & roll"])
    description = sent_description(monkeypatch, mp4, script)
    assert description.endswith("\n\n#Shorts #DeepSea #WhoSThere #RockRoll")
    assert validate.problems(make_script(description=description)) == []
    lowered = description.lower()
    assert "://" not in lowered and "www." not in lowered
    assert "<" not in description and ">" not in description


def test_acceptance(monkeypatch: pytest.MonkeyPatch, mp4: Path) -> None:
    """The default test script, uploaded: hashtag line last, at most 60 hashtags in all, the
    committed script's own description first."""
    script = make_script()
    description = sent_description(monkeypatch, mp4, script)
    assert description == (f"{script.description}\n\n{CREDIT}\n\n"
                           "#Shorts #OceanMysteries #SolvedMysteries #Science")
    assert description.count("#") <= 60

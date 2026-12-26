"""Locked tests of validate.timeline_years (contract of p3h-shots-fix and p3h-director-fix, which both use
it). No task lists this file, so it always runs.
"""

import pytest

from pipeline.script.validate import timeline_years


@pytest.mark.parametrize(("text", "value", "label"), [
    ("sixty BC", -60, "60 BC"),
    ("AD two hundred five", 205, "AD 205"),
    ("two hundred and five BCE", -205, "205 BC"),
    ("fourteen fifty BC", -1450, "1450 BC"),
    ("three thousand BC", -3000, "3000 BC"),
    ("five BC", -5, "5 BC"),
    ("AD fifty", 50, "AD 50"),
    ("50 AD", 50, "AD 50"),
    ("2021", 2021, "2021"),
    ("twenty twenty-one", 2021, "2021"),
    ("two thousand and one", 2001, "2001"),
    ("nineteen eleven", 1911, "1911"),
    ("nineteen hundred", 1900, "1900"),
    ("nineteen-o-four", 1904, "1904"),
    ("nineteen oh four", 1904, "1904"),
    ("September nineteen-o-four", 1904, "1904"),
    ("July 1976", 1976, "1976"),
])
def test_a_year_in_words_or_digits(text: str, value: int, label: str) -> None:
    assert timeline_years(text) == [(value, label)]


def test_a_start_with_no_era_takes_the_bc_of_its_end() -> None:
    assert timeline_years("two hundred five", "eighty seven BC") == [(-205, "205 BC"), (-87, "87 BC")]
    assert timeline_years("50 BC", "AD 50") == [(-50, "50 BC"), (50, "AD 50")]
    assert timeline_years("sixty BC", "1901") == [(-60, "60 BC"), (1901, "1901")]
    assert timeline_years("1998", "2015") == [(1998, "1998"), (2015, "2015")]


@pytest.mark.parametrize("text", [
    "", "BC", "long ago", "the nineteen fifties", "1950s", "third century BC", "24 September 1998",
    "two hundred five", "eighty-four", "one hundred", "999",
    "two thousand years", "two million", "nineteen eleven or so", "0", "2500", "13000 BC", "3.5", "1911 1912",
])
def test_anything_else_is_not_a_year(text: str) -> None:
    with pytest.raises(ValueError):
        timeline_years(text or " ")


@pytest.mark.parametrize(("start", "end"), [
    ("eighty seven BC", "two hundred five BC"), ("2015", "1998"), ("1911", "nineteen eleven"),
    ("1911", "today"), ("two hundred five", "1901"),
])
def test_an_end_must_be_a_later_year(start: str, end: str) -> None:
    with pytest.raises(ValueError):
        timeline_years(start, end)

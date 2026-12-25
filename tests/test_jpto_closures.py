"""JPTO: the days on which banks in Tokyo are closed."""

from __future__ import annotations

import pytest
from predict import tokyo
from reference import OutOfRange, ask, built_calendars, entry, is_business_day

CALENDAR = built_calendars()["JPTO"]


@pytest.mark.parametrize(
    ("day", "is_open"),
    [
        ("2026-01-02", False),  # a Friday: a bank holiday, and not a national one
        ("2026-05-06", False),  # the substitute for Sunday 3 May, after two more holidays
        ("2026-05-07", True),
        ("2026-09-22", False),  # between two national holidays
        ("2026-12-30", True),
        ("2026-12-31", False),
        ("2027-01-04", True),
        ("2027-03-22", False),  # the substitute for the equinox, a Sunday
        ("2027-05-06", True),
        ("2027-09-21", True),  # two days before the equinox: not between two holidays
    ],
)
def test_days(day: str, is_open: bool) -> None:
    assert is_business_day(CALENDAR, day) == is_open


def test_weekend_dates_are_recorded_and_change_nothing() -> None:
    assert entry(CALENDAR, "closures", "2026-01-03")["evidence"] == "published"  # a Saturday
    assert entry(CALENDAR, "closures", "2026-05-03")["name"] == "Constitution Memorial Day"


def test_the_published_names_are_those_of_the_predictor() -> None:
    listed = {c["date"]: c["name"] for c in CALENDAR["closures"] if c["evidence"] == "published"}
    assert listed == {p.day.isoformat(): p.name for year in (2026, 2027) for p in tokyo(year)}


def test_each_date_cites_the_text_that_closes_it() -> None:
    for closure in CALENDAR["closures"]:
        bank = closure["name"].startswith("Bank holiday")
        assert ("japaneselawtranslation" in closure["source_url"]) == bank
        assert ("cao.go.jp" in closure["source_url"]) != bank


@pytest.mark.parametrize(
    ("day", "name", "confidence"),
    [
        ("2028-01-03", "Bank holiday, 31 December to 3 January", "high"),
        ("2028-03-20", "Vernal Equinox Day", "medium"),
        ("2032-09-21", "Holiday between two national holidays", "medium"),
        ("2033-01-02", "Bank holiday, 31 December to 3 January", "high"),
        ("2034-01-02", "Substitute holiday", "high"),  # 1 January is a Sunday
        ("2074-09-23", "Autumnal Equinox Day", "low"),
        ("2099-12-31", "Bank holiday, 31 December to 3 January", "high"),
    ],
)
def test_predicted_dates(day: str, name: str, confidence: str) -> None:
    closure = entry(CALENDAR, "closures", day)
    assert (closure["name"], closure["prediction_confidence"]) == (name, confidence)
    assert (closure["predicted_as_of"], closure["recheck_date"]) == ("2026-12-25", "2027-03-15")
    assert ask(CALENDAR, day) == (False, True, "predicted")


def test_an_open_day_after_the_list_says_that_it_is_predicted() -> None:
    assert ask(CALENDAR, "2030-06-03") == (True, False, "predicted")
    assert ask(CALENDAR, "2027-06-01") == (True, False, "published")


def test_range() -> None:
    assert CALENDAR["generation_range"] == ["2026-01-01", "2099-12-31"]
    for day in ("2025-12-31", "2100-01-01"):
        with pytest.raises(OutOfRange):
            ask(CALENDAR, day)
    spans = CALENDAR["verification"]["coverage"]["sources"]
    assert [(s["to"], s["evidence"], s["recheck_date"]) for s in spans] == [
        ("2027-12-31", "published", "2027-03-15"),
        ("2099-12-31", "predicted", "2027-03-15"),
    ]

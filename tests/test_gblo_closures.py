"""GBLO: the bank holidays of London, which are those of England and Wales."""

from __future__ import annotations

import pytest
from predict import london
from reference import OutOfRange, ask, built_calendars, entry, is_business_day

CALENDAR = built_calendars()["GBLO"]


@pytest.mark.parametrize(
    ("day", "is_open"),
    [
        ("2025-04-21", False),  # Easter Monday
        ("2026-12-25", False),
        ("2026-12-28", False),  # Boxing Day falls on a Saturday
        ("2026-12-29", True),
        ("2027-12-24", True),
        ("2027-12-27", False),  # Christmas Day falls on a Saturday
        ("2027-12-28", False),  # and Boxing Day on a Sunday
        ("2028-01-03", False),  # New Year's Day falls on a Saturday
        ("2026-08-03", True),  # a bank holiday in Scotland only
    ],
)
def test_days(day: str, is_open: bool) -> None:
    assert is_business_day(CALENDAR, day) == is_open


def test_only_the_substitute_of_a_weekend_day_is_recorded() -> None:
    dates = {closure["date"] for closure in CALENDAR["closures"]}
    assert not dates & {"2026-12-26", "2027-12-25", "2027-12-26", "2028-01-01"}


def test_the_published_names_are_those_of_the_predictor() -> None:
    listed = {c["date"]: c["name"] for c in CALENDAR["closures"] if c["evidence"] == "published"}
    assert listed == {p.day.isoformat(): p.name for year in range(2025, 2030) for p in london(year)}


@pytest.mark.parametrize(
    ("day", "name", "confidence"),
    [
        ("2030-05-27", "Spring bank holiday", "medium"),
        ("2033-01-03", "New Year's Day (substitute day)", "high"),
        ("2033-12-27", "Christmas Day (substitute day)", "high"),
        ("2099-12-28", "Boxing Day (substitute day)", "high"),
    ],
)
def test_predicted_dates(day: str, name: str, confidence: str) -> None:
    closure = entry(CALENDAR, "closures", day)
    assert (closure["name"], closure["prediction_confidence"]) == (name, confidence)
    assert (closure["predicted_as_of"], closure["recheck_date"]) == ("2026-12-25", "2027-06-30")
    assert ask(CALENDAR, day) == (False, True, "predicted")


def test_range() -> None:
    assert CALENDAR["generation_range"] == ["2025-01-01", "2099-12-31"]
    for day in ("2024-12-31", "2100-01-01"):
        with pytest.raises(OutOfRange):
            ask(CALENDAR, day)
    spans = CALENDAR["verification"]["coverage"]["sources"]
    assert [(s["to"], s["evidence"], s["recheck_date"]) for s in spans] == [
        ("2029-12-31", "published", "2027-06-30"),
        ("2099-12-31", "predicted", "2027-06-30"),
    ]


def test_the_weekend_comes_from_the_bank_of_england() -> None:
    (weekend,) = CALENDAR["weekend"]
    (chaps,) = built_calendars()["GB-CHAPS"]["weekend"]
    assert weekend == chaps and weekend["weekend_days"] == [5, 6]
    for span in CALENDAR["verification"]["coverage"]["sources"]:
        assert weekend["source_url"] in {document["source_url"] for document in span["documents"]}

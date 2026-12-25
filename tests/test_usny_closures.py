"""USNY: the days that the State of New York lists and on which the Reserve Bank is closed."""

from __future__ import annotations

from datetime import date

import pytest
from predict import new_york
from reference import OutOfRange, ask, built_calendars, entry, is_business_day

CALENDAR = built_calendars()["USNY"]


@pytest.mark.parametrize(
    ("day", "is_open"),
    [
        ("2025-02-12", True),  # Lincoln's Birthday, when the Reserve Bank is open
        ("2026-02-12", True),
        ("2025-11-04", True),  # Election Day, the same
        ("2026-11-03", True),
        ("2026-04-03", True),  # Good Friday is not on the State's list
        ("2026-06-19", False),
        ("2026-07-03", True),  # Independence Day falls on a Saturday
        ("2027-07-05", False),  # Independence Day falls on a Sunday
        ("2027-06-18", True),
        ("2027-12-24", True),
        ("2028-02-11", True),  # Lincoln's Birthday is on the Saturday after it
        ("2028-11-23", False),  # the fourth Thursday, and not the last
    ],
)
def test_days(day: str, is_open: bool) -> None:
    assert is_business_day(CALENDAR, day) == is_open


def test_a_saturday_is_recorded_and_a_sunday_is_not() -> None:
    for day in ("2026-07-04", "2027-06-19", "2027-12-25"):
        assert date.fromisoformat(day).weekday() == 5
        assert entry(CALENDAR, "closures", day)["evidence"] == "published"
    assert all(date.fromisoformat(c["date"]).weekday() != 6 for c in CALENDAR["closures"])


def test_the_published_names_are_those_of_the_predictor() -> None:
    listed = {c["date"]: c["name"] for c in CALENDAR["closures"] if c["evidence"] == "published"}
    assert listed == {p.day.isoformat(): p.name for year in range(2025, 2028) for p in new_york(year)}


def test_each_year_cites_the_page_that_lists_it() -> None:
    pages = {"2025": "bank-holidays-2025", "2026": "bank_holidays_2026", "2027": "bank_holidays_2027"}
    for closure in CALENDAR["closures"]:
        wanted = pages.get(closure["date"][:4], "laws/GCN/24")
        assert closure["source_url"].endswith(wanted), closure["date"]


def test_range() -> None:
    assert CALENDAR["generation_range"] == ["2025-01-01", "2099-12-31"]
    for day in ("2024-12-31", "2100-01-01"):
        with pytest.raises(OutOfRange):
            ask(CALENDAR, day)
    spans = CALENDAR["verification"]["coverage"]["sources"]
    assert [(s["to"], s["evidence"], s["recheck_date"]) for s in spans] == [
        ("2027-12-31", "published", "2027-12-15"),
        ("2099-12-31", "predicted", "2027-12-15"),
    ]
    assert ask(CALENDAR, "2028-01-17") == (False, True, "predicted")


def test_the_weekend_comes_from_the_reserve_banks() -> None:
    (weekend,) = CALENDAR["weekend"]
    (reserve_banks,) = built_calendars()["NYFD"]["weekend"]
    assert weekend == reserve_banks and weekend["weekend_days"] == [5, 6]
    for span in CALENDAR["verification"]["coverage"]["sources"]:
        assert weekend["source_url"] in {document["source_url"] for document in span["documents"]}

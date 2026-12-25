"""EUTA: TARGET closing days, from the ECB's decision of 2000 and its list for 2026 to 2028."""

from __future__ import annotations

from datetime import date

import pytest
from reference import OutOfRange, ask, built_calendars, days, entry, is_business_day

EUTA = built_calendars()["EUTA"]


@pytest.mark.parametrize(
    ("day", "evidence"),
    [
        ("2026-01-01", "published"),  # New Year's Day
        ("2027-03-26", "published"),  # Good Friday
        ("2028-04-17", "published"),  # Easter Monday
        ("2026-05-01", "published"),  # Labour Day
        ("2028-12-25", "published"),  # Christmas Day
        ("2028-12-26", "published"),  # 26 December
        ("2026-12-26", "published"),  # a closing day on a Saturday
        ("2027-12-26", "published"),  # a closing day on a Sunday
        ("2025-01-01", "rule_derived"),
        ("2025-04-18", "rule_derived"),  # Good Friday, two days before Easter on 20 April
        ("2025-04-21", "rule_derived"),
        ("2025-05-01", "rule_derived"),
        ("2025-12-25", "rule_derived"),
        ("2025-12-26", "rule_derived"),
        ("2038-04-23", "rule_derived"),  # Good Friday in the year of the latest possible Easter
        ("2060-12-26", "rule_derived"),  # a Sunday
        ("2099-12-26", "rule_derived"),  # a Saturday, the last closing day of the range
    ],
)
def test_closing_days(day: str, evidence: str) -> None:
    closure = entry(EUTA, "closures", day)
    assert closure["status"] == "closed" and closure["evidence"] == evidence
    assert closure["predicted"] is (evidence == "rule_derived")
    assert closure["source_url"].startswith("https://www.ecb.europa.eu/")
    assert ask(EUTA, day) == (False, False, evidence)


@pytest.mark.parametrize(
    "day",
    [
        "2026-05-14",  # Ascension Day: an ECB holiday, and not a TARGET closing day
        "2026-05-25",  # Whit Monday, the same
        "2026-12-24",
        "2026-12-31",
        "2026-12-28",  # the Monday after a closing day on a Saturday: no substitute day
        "2027-05-03",
        "2027-12-27",  # the Monday after two closing days on a weekend
    ],
)
def test_open_days(day: str) -> None:
    assert is_business_day(EUTA, day)


def test_six_closing_days_every_year() -> None:
    dates = [closure["date"] for closure in EUTA["closures"]]
    for year in range(2025, 2100):
        assert sum(day.startswith(f"{year}-") for day in dates) == 6, year
    assert len(dates) == 6 * 75


def test_closed_weekdays_are_exactly_the_closures() -> None:
    closures = {closure["date"] for closure in EUTA["closures"]}
    for day in days(*EUTA["generation_range"]):
        weekday = date.fromisoformat(day).weekday() < 5
        assert is_business_day(EUTA, day) == (weekday and day not in closures)


def test_range() -> None:
    assert EUTA["generation_range"] == ["2025-01-01", "2099-12-31"]
    for day in ("2024-12-31", "2100-01-01"):
        with pytest.raises(OutOfRange):
            ask(EUTA, day)


def test_the_list_is_read_again_before_it_ends() -> None:
    spans = EUTA["verification"]["coverage"]["sources"]
    assert [(s["to"], s["evidence"], s["recheck_date"]) for s in spans] == [
        ("2025-12-31", "rule_derived", None),
        ("2028-12-31", "published", "2027-12-15"),
        ("2099-12-31", "rule_derived", None),
    ]

"""US-FEDWIRE-SECURITIES: the Fedwire Securities Service."""

from __future__ import annotations

from datetime import date

import pytest
from reference import OutOfRange, ask, built_calendars, entry, is_business_day

CALENDAR = built_calendars()["US-FEDWIRE-SECURITIES"]


@pytest.mark.parametrize(
    ("day", "is_open"),
    [
        ("2025-01-09", True),  # a national day of mourning, which the Reserve Banks do not list
        ("2025-12-25", False),
        ("2026-04-03", True),  # Good Friday
        ("2026-07-03", True),  # Independence Day falls on a Saturday
        ("2027-07-05", False),  # Independence Day falls on a Sunday
        ("2027-06-18", True),  # Juneteenth falls on a Saturday
        ("2027-12-24", True),  # Christmas Day falls on a Saturday
        ("2027-12-31", True),  # 1 January 2028 is a Saturday
        ("2026-11-26", False),  # Thanksgiving Day
        ("2026-11-27", True),
    ],
)
def test_days(day: str, is_open: bool) -> None:
    assert is_business_day(CALENDAR, day) == is_open


def test_no_closure_on_a_weekend() -> None:
    """A holiday on a Saturday is not observed, and one on a Sunday is recorded on the Monday."""
    assert all(date.fromisoformat(c["date"]).weekday() < 5 for c in CALENDAR["closures"])
    assert entry(CALENDAR, "closures", "2027-07-05")["name"] == "Independence Day"


@pytest.mark.parametrize(
    ("day", "evidence"),
    [
        ("2028-02-21", "published"),
        ("2030-10-14", "published"),
        ("2032-07-05", "rule_derived"),  # Independence Day falls on a Sunday
        ("2060-09-06", "rule_derived"),  # Labor Day
        ("2099-12-25", "rule_derived"),  # the last closed day of the range
    ],
)
def test_evidence(day: str, evidence: str) -> None:
    assert entry(CALENDAR, "closures", day)["evidence"] == evidence
    assert ask(CALENDAR, day) == (False, False, evidence)


def test_range() -> None:
    assert CALENDAR["generation_range"] == ["2025-01-01", "2099-12-31"]
    assert is_business_day(CALENDAR, "2028-01-03")
    with pytest.raises(OutOfRange):
        ask(CALENDAR, "2024-12-31")
    published = CALENDAR["verification"]["coverage"]["sources"][1]
    assert (published["to"], published["recheck_date"]) == ("2030-12-31", "2027-12-15")


def test_the_weekend_comes_from_the_service_itself() -> None:
    assert "fedwire-securities-service-schedule" in CALENDAR["weekend"][0]["source_url"]

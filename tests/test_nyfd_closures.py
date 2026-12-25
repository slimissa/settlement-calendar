"""NYFD: the Federal Reserve Banks' holiday schedule."""

from __future__ import annotations

from datetime import date

import pytest
from reference import OutOfRange, ask, built_calendars, entry, is_business_day

CALENDAR = built_calendars()["NYFD"]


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
        ("2025-06-19", "published"),
        ("2029-11-12", "published"),  # Veterans Day falls on a Sunday
        ("2030-12-25", "published"),
        ("2031-01-01", "rule_derived"),
        ("2031-01-20", "rule_derived"),  # third Monday of January
        ("2031-05-26", "rule_derived"),  # last Monday of May
        ("2031-11-27", "rule_derived"),  # fourth Thursday of November
        ("2032-07-05", "rule_derived"),  # Independence Day falls on a Sunday
        ("2060-11-25", "rule_derived"),
        ("2076-05-25", "rule_derived"),  # Memorial Day, 50 years on
        ("2099-12-25", "rule_derived"),  # the last closed day of the range
    ],
)
def test_evidence(day: str, evidence: str) -> None:
    assert entry(CALENDAR, "closures", day)["evidence"] == evidence
    assert ask(CALENDAR, day) == (False, False, evidence)
def test_each_year_cites_the_page_that_lists_it() -> None:
    for closure in CALENDAR["closures"]:
        archived = closure["source_url"].startswith("https://web.archive.org/")
        assert archived == closure["date"].startswith("2025-")
def test_range() -> None:
    assert CALENDAR["generation_range"] == ["2025-01-01", "2099-12-31"]
    with pytest.raises(OutOfRange):
        ask(CALENDAR, "2100-01-04")
    spans = CALENDAR["verification"]["coverage"]["sources"]
    assert [(s["to"], s["evidence"], s["recheck_date"]) for s in spans] == [
        ("2025-12-31", "published", None),
        ("2030-12-31", "published", "2027-12-15"),
        ("2099-12-31", "rule_derived", None),
    ]

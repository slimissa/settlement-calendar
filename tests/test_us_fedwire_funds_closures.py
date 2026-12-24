"""US-FEDWIRE-FUNDS: the Fedwire Funds Service, up to the change planned for 2028 or 2029."""

from __future__ import annotations

import copy
from datetime import date
from typing import Any

import pytest
from reference import OutOfRange, ask, built_calendars, entry, is_business_day

CALENDAR = built_calendars()["US-FEDWIRE-FUNDS"]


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


def test_the_calendar_stops_before_the_planned_change() -> None:
    assert CALENDAR["generation_range"] == ["2025-01-01", "2027-12-31"]
    assert is_business_day(CALENDAR, "2027-12-31")
    for day in ("2028-01-01", "2028-01-03"):
        with pytest.raises(OutOfRange):
            ask(CALENDAR, day)
    last = CALENDAR["verification"]["coverage"]["sources"][-1]
    assert (last["to"], last["evidence"], last["recheck_date"]) == (
        "2027-12-31", "published", "2027-06-30",
    )


def test_sunday_operation_needs_data_and_no_code() -> None:
    """On a copy: a longer range, and a second weekend entry on an invented date."""
    changed: dict[str, Any] = copy.deepcopy(CALENDAR)
    changed["generation_range"][1] = "2028-12-31"
    changed["verification"]["coverage"]["sources"][-1]["to"] = "2028-12-31"
    changed["weekend"].append(
        {**changed["weekend"][0], "effective_from": "2028-06-01", "weekend_days": [5]}
    )
    sundays = {"2027-06-06": False, "2028-05-28": False, "2028-06-04": True, "2028-12-31": True}
    for day, is_open in sundays.items():
        assert date.fromisoformat(day).weekday() == 6
        assert is_business_day(changed, day) == is_open
    for saturday in ("2028-05-27", "2028-06-03"):
        assert not is_business_day(changed, saturday)
    assert is_business_day(changed, "2028-05-31") and is_business_day(changed, "2028-06-01")

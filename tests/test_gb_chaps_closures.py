"""GB-CHAPS: the days on which CHAPS does not run, up to the change proposed for 2029."""

from __future__ import annotations

import pytest
from reference import OutOfRange, ask, built_calendars, is_business_day

CALENDAR = built_calendars()["GB-CHAPS"]


@pytest.mark.parametrize("day", ["2026-12-28", "2027-12-27", "2027-12-28", "2028-01-03"])
def test_closed_days(day: str) -> None:
    assert ask(CALENDAR, day) == (False, False, "published")


def test_the_calendar_stops_before_the_proposed_change() -> None:
    assert CALENDAR["generation_range"] == ["2025-01-01", "2028-12-31"]
    assert is_business_day(CALENDAR, "2028-12-29")
    with pytest.raises(OutOfRange):
        ask(CALENDAR, "2029-01-02")
    (span,) = CALENDAR["verification"]["coverage"]["sources"]
    assert (span["evidence"], span["recheck_date"]) == ("published", "2027-06-30")


def test_the_days_of_operation_come_from_the_bank_of_england() -> None:
    chaps = "https://www.bankofengland.co.uk/payments/chaps"
    assert CALENDAR["weekend"][0]["source_url"] == chaps
    (span,) = CALENDAR["verification"]["coverage"]["sources"]
    assert chaps in {document["source_url"] for document in span["documents"]}

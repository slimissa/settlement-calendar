"""JP-BOJNET: the days on which the Bank of Japan's payment and bond system does not run."""

from __future__ import annotations

import pytest
from reference import OutOfRange, ask, built_calendars, is_business_day

CALENDAR = built_calendars()["JP-BOJNET"]


@pytest.mark.parametrize("day", ["2026-01-02", "2026-05-06", "2026-09-22", "2027-03-22"])
def test_closed_days(day: str) -> None:
    assert ask(CALENDAR, day) == (False, False, "published")


def test_every_date_cites_the_bank_of_japan() -> None:
    assert {c["source_url"] for c in CALENDAR["closures"]} == {
        "https://www.boj.or.jp/en/about/outline/holi.htm"
    }


def test_range() -> None:
    assert CALENDAR["generation_range"] == ["2026-01-01", "2099-12-31"]
    assert is_business_day(CALENDAR, "2026-01-05")
    with pytest.raises(OutOfRange):
        ask(CALENDAR, "2025-12-31")

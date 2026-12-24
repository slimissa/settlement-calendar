"""tools/recurrence.py: every rule type, both edges of the effective dates, and Easter."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import pytest
from recurrence import WEEKDAYS, easter_sunday, rule_date, rule_dates

FIXED = ("fixed_date", "fixed_with_sunday_observance", "fixed_with_weekend_adjustment",
         "fixed_with_thursday_observance")


def rule(
    kind: str, start: str = "1900-01-01", end: str | None = None, **fields: Any
) -> dict[str, Any]:
    return {"rule": kind, "effective_from": start, "effective_to": end, **fields}


def easter_by_tables(year: int) -> date:
    """The same day from the church's tables: golden number, epact and the full moon after them.

    Written from the 1582 definition (Clavius; Knuth, volume 1, exercise 1.3.2-14), so it shares no
    step with the algorithm it checks.
    """
    golden = year % 19 + 1
    century = year // 100 + 1
    dropped_leap_years = 3 * century // 4 - 12
    moon_correction = (8 * century + 5) // 25 - 5
    sunday = 5 * year // 4 - dropped_leap_years - 10
    epact = (11 * golden + 20 + moon_correction - dropped_leap_years) % 30
    if epact == 24 or (epact == 25 and golden > 11):
        epact += 1
    full_moon = 44 - epact
    if full_moon < 21:
        full_moon += 30
    march_day = full_moon + 7 - (sunday + full_moon) % 7
    return date(year, 3, 1) + timedelta(days=march_day - 1)


@pytest.mark.parametrize(
    ("year", "month", "day"),
    [
        (2000, 4, 23), (2008, 3, 23), (2011, 4, 24), (2024, 3, 31), (2025, 4, 20), (2026, 4, 5),
        (2027, 3, 28), (2028, 4, 16), (2038, 4, 25), (2049, 4, 18), (2076, 4, 19),
    ],
)
def test_easter(year: int, month: int, day: int) -> None:
    assert easter_sunday(year) == date(year, month, day) == easter_by_tables(year)


def test_easter_agrees_with_the_tables_every_year() -> None:
    for year in range(1583, 4100):
        found = easter_sunday(year)
        assert found == easter_by_tables(year), year
        assert found.weekday() == 6
        assert date(year, 3, 22) <= found <= date(year, 4, 25)


def test_easter_before_the_gregorian_calendar_raises() -> None:
    with pytest.raises(ValueError, match="1583"):
        easter_sunday(1582)


# 15 March falls on each weekday once in these years, from Monday to Sunday.
YEARS = (2021, 2022, 2023, 2018, 2019, 2025, 2026)
MOVED = {
    "fixed_date": (0, 0, 0, 0, 0, 0, 0),
    "fixed_with_sunday_observance": (0, 0, 0, 0, 0, None, 1),
    "fixed_with_weekend_adjustment": (0, 0, 0, 0, 0, -1, 1),
    "fixed_with_thursday_observance": (3, 2, 1, 0, -1, 0, 4),
}


@pytest.mark.parametrize("kind", FIXED)
def test_fixed_dates_on_each_weekday(kind: str) -> None:
    for weekday, (year, move) in enumerate(zip(YEARS, MOVED[kind], strict=True)):
        holiday = date(year, 3, 15)
        assert holiday.weekday() == weekday
        expected = None if move is None else holiday + timedelta(days=move)
        assert rule_date(rule(kind, month=3, day=15), year) == expected


@pytest.mark.parametrize("kind", FIXED)
def test_29_february_and_a_day_no_year_has(kind: str) -> None:
    assert rule_date(rule(kind, month=2, day=29), 2027) is None
    assert rule_date(rule("fixed_date", month=2, day=29), 2028) == date(2028, 2, 29)
    with pytest.raises(ValueError):
        rule_date(rule(kind, month=4, day=31), 2027)


@pytest.mark.parametrize("weekday", WEEKDAYS)
@pytest.mark.parametrize("month", range(1, 13))
def test_weekdays_of_a_month_agree_with_a_plain_count(weekday: str, month: int) -> None:
    day, days = date(2027, month, 1), []
    while day.month == month:
        if day.weekday() == WEEKDAYS.index(weekday):
            days.append(day)
        day += timedelta(days=1)
    for n in range(1, 6):
        found = rule_date(rule("nth_weekday", month=month, weekday=weekday, n=n), 2027)
        assert found == (days[n - 1] if n <= len(days) else None)
    assert rule_date(rule("last_weekday", month=month, weekday=weekday), 2027) == days[-1]


def test_easter_offsets() -> None:
    assert rule_date(rule("easter_offset", offset_days=-2), 2026) == date(2026, 4, 3)
    assert rule_date(rule("easter_offset", offset_days=1), 2026) == date(2026, 4, 6)
    assert rule_date(rule("easter_offset", offset_days=0), 2026) == date(2026, 4, 5)


def test_unknown_rule_raises() -> None:
    with pytest.raises(ValueError, match="invented"):
        rule_date(rule("invented"), 2026)


def test_effective_dates_are_inclusive() -> None:
    span = date(2020, 1, 1), date(2030, 12, 31)
    days = {"month": 5, "day": 1}

    def years(start: str, end: str | None) -> list[int]:
        return [day.year for day in rule_dates(rule("fixed_date", start, end, **days), *span)]

    assert years("2024-05-01", "2026-05-01") == [2024, 2025, 2026]
    assert years("2024-05-02", "2026-04-30") == [2025]
    assert years("2029-01-01", None) == [2029, 2030]
    assert years("1999-01-01", "2019-12-31") == []
    assert years("2031-01-01", None) == []


def test_effective_dates_apply_to_the_observed_date() -> None:
    sunday = {"month": 7, "day": 4}  # 2027-07-04 is a Sunday, observed on the 5th.
    span = date(2027, 1, 1), date(2027, 12, 31)
    kind = "fixed_with_sunday_observance"
    assert rule_dates(rule(kind, "2027-07-05", **sunday), *span) == [date(2027, 7, 5)]
    assert rule_dates(rule(kind, end="2027-07-04", **sunday), *span) == []


def test_an_observed_date_in_another_year() -> None:
    new_year = rule("fixed_with_weekend_adjustment", month=1, day=1)  # 2028-01-01 is a Saturday.
    assert rule_dates(new_year, date(2027, 6, 1), date(2027, 12, 31)) == [date(2027, 12, 31)]
    assert rule_dates(new_year, date(2028, 1, 1), date(2028, 12, 31)) == []
    last_day = rule("fixed_with_weekend_adjustment", month=12, day=31)  # 2028-12-31: a Sunday.
    assert rule_dates(last_day, date(2029, 1, 1), date(2029, 6, 30)) == [date(2029, 1, 1)]
    before_easter = rule("easter_offset", offset_days=-120)
    assert rule_dates(before_easter, date(2025, 12, 1), date(2025, 12, 31)) == [date(2025, 12, 6)]

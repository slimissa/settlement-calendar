"""Dates from standing rules: one rule and one year give one date, or none.

This is a library, not a check, so it has no command line. tools/build.py uses it. It reads no
clock, no locale and no file, and weekday names are looked up in a fixed table. The seven rule
types are those of schema.json, and docs/recurrence_rules.md explains them to a reader.

How a date on a weekend day is treated, where the weekend is Saturday and Sunday:

  fixed_date                      the date itself, on any weekday
  fixed_with_sunday_observance    Sunday moves to the Monday after it; a Saturday gives no date
  fixed_with_weekend_adjustment   Saturday moves to the Friday before it, Sunday to the Monday
                                  after it
  fixed_with_thursday_observance  Friday moves to the Thursday before it; Sunday to Wednesday move
                                  to the Thursday after them; a Saturday stays
  nth_weekday                     n = 5 in a month with no fifth such weekday gives no date
  last_weekday, easter_offset     the date itself

29 February gives no date in a common year. An observed date can fall in another year than the
holiday: 1 January 2028 is a Saturday, and the weekend adjustment moves it to 31 December 2027.
rule_dates therefore also asks the years next to a span, and keeps the dates inside it.

effective_from and effective_to are both inclusive, and apply to the observed date.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
THURSDAY, FRIDAY, SATURDAY, SUNDAY = 3, 4, 5, 6
DAY = timedelta(days=1)
LEAP_YEAR = 2000


def easter_sunday(year: int) -> date:
    """Western Easter, by the anonymous Gregorian algorithm (Meeus, Jones and Butcher)."""
    if year < 1583:
        raise ValueError(f"{year} is before the first full year of the Gregorian calendar, 1583")
    golden = year % 19
    century, in_century = divmod(year, 100)
    leap_centuries, century_rest = divmod(century, 4)
    lunar = (century - (century + 8) // 25 + 1) // 3
    epact = (19 * golden + century - leap_centuries - lunar + 15) % 30
    leaps, leap_rest = divmod(in_century, 4)
    to_sunday = (32 + 2 * century_rest + 2 * leaps - epact - leap_rest) % 7
    late = (golden + 11 * epact + 22 * to_sunday) // 451
    month, day = divmod(epact + to_sunday - 7 * late + 114, 31)
    return date(year, month, day + 1)


def fixed(rule: dict[str, Any], year: int) -> date | None:
    """The rule's month and day in this year. None only for 29 February in a common year."""
    month, day = rule["month"], rule["day"]
    date(LEAP_YEAR, month, day)  # Raises ValueError for a day no year has, such as 31 April.
    try:
        return date(year, month, day)
    except ValueError:
        return None


def nth_weekday(year: int, month: int, weekday: int, n: int) -> date | None:
    first = date(year, month, 1)
    found = first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))
    return found if found.month == month else None


def last_weekday(year: int, month: int, weekday: int) -> date:
    last = date(year, 12, 31) if month == 12 else date(year, month + 1, 1) - DAY
    return last - timedelta(days=(last.weekday() - weekday) % 7)


def observed(kind: str, day: date) -> date | None:
    """Where a fixed date is observed, under one of the three rules that move it."""
    weekday = day.weekday()
    if kind == "fixed_with_sunday_observance":
        if weekday == SATURDAY:
            return None
        return day + DAY if weekday == SUNDAY else day
    if kind == "fixed_with_weekend_adjustment":
        return day + {SATURDAY: -DAY, SUNDAY: DAY}.get(weekday, 0 * DAY)
    if weekday == FRIDAY:
        return day - DAY
    return day if weekday == SATURDAY else day + timedelta(days=(THURSDAY - weekday) % 7)


def rule_date(rule: dict[str, Any], year: int) -> date | None:
    """The date the rule gives for the holiday of this year, whatever its effective dates.

    The date itself can be in the year before or after. A rule that no year satisfies raises
    ValueError, and so does an unknown rule type.
    """
    kind = rule["rule"]
    if kind == "easter_offset":
        return easter_sunday(year) + timedelta(days=rule["offset_days"])
    if kind == "nth_weekday":
        return nth_weekday(year, rule["month"], WEEKDAYS.index(rule["weekday"]), rule["n"])
    if kind == "last_weekday":
        return last_weekday(year, rule["month"], WEEKDAYS.index(rule["weekday"]))
    if kind == "fixed_date":
        return fixed(rule, year)
    if kind in ("fixed_with_sunday_observance", "fixed_with_weekend_adjustment",
                "fixed_with_thursday_observance"):
        day = fixed(rule, year)
        return None if day is None else observed(kind, day)
    raise ValueError(f"{kind!r} is not a rule type")


def rule_dates(rule: dict[str, Any], first: date, last: date) -> list[date]:
    """Every date the rule gives from first to last, both inclusive, while it is in effect."""
    first = max(first, date.fromisoformat(rule["effective_from"]))
    if rule["effective_to"] is not None:
        last = min(last, date.fromisoformat(rule["effective_to"]))
    given = (rule_date(rule, year) for year in range(first.year - 1, last.year + 2))
    return sorted(day for day in given if day is not None and first <= day <= last)

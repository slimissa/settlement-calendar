"""What must hold for every rule of the seven types, whatever its month, day or year."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import pytest
from build import LIST_OF, expand, generated_entry
from common import Report
from hypothesis import assume, given, settings
from hypothesis import strategies as st
from predict import Withdrawals
from recurrence import WEEKDAYS, rule_date, rule_dates

Rule = dict[str, Any]
FIRST, LAST = date(1901, 1, 1), date(2199, 12, 31)
ONE_DAY = timedelta(days=1)
LENGTHS = (31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
# The least and the most days between a fixed date and the day it is observed on, as
# docs/recurrence_rules.md describes the four types.
MOVES = {
    "fixed_date": (0, 0),
    "fixed_with_sunday_observance": (0, 1),
    "fixed_with_weekend_adjustment": (-1, 1),
    "fixed_with_thursday_observance": (-1, 4),
}

years = st.integers(FIRST.year, LAST.year)
month_days = st.one_of(
    st.sampled_from([(1, 1), (12, 31), (2, 29), (12, 28)]),  # where a date can change year
    st.integers(1, 12).flatmap(
        lambda month: st.tuples(st.just(month), st.integers(1, LENGTHS[month - 1]))
    ),
)
year_ends = st.builds(
    lambda year, days: date(year, 12, 31) + timedelta(days=days),
    st.integers(FIRST.year, LAST.year - 1), st.integers(-3, 3),
)
any_date = st.one_of(st.dates(FIRST, LAST), year_ends)


@st.composite
def fixed_rules(draw: st.DrawFn, *kinds: str) -> Rule:
    month, day = draw(month_days)
    return {"rule": draw(st.sampled_from(kinds or tuple(MOVES))), "month": month, "day": day}


nth_rules = st.fixed_dictionaries({
    "rule": st.just("nth_weekday"), "month": st.integers(1, 12),
    "weekday": st.sampled_from(WEEKDAYS), "n": st.integers(1, 5),
})
last_rules = st.fixed_dictionaries({
    "rule": st.just("last_weekday"), "month": st.integers(1, 12),
    "weekday": st.sampled_from(WEEKDAYS),
})
easter_rules = st.fixed_dictionaries({
    "rule": st.just("easter_offset"),
    "offset_days": st.one_of(st.integers(-3, 60), st.integers(-120, 280)),
})
any_rule = st.one_of(fixed_rules(), nth_rules, last_rules, easter_rules)


def in_effect(rule: Rule, start: date = FIRST, end: date | None = None) -> Rule:
    return {**rule, "effective_from": start.isoformat(),
            "effective_to": None if end is None else end.isoformat()}


@st.composite
def spans(draw: st.DrawFn, days: int = 4000) -> tuple[date, date]:
    first = draw(any_date)
    return first, min(first + timedelta(days=draw(st.integers(0, days))), LAST)


def near(draw: st.DrawFn, found: list[date], first: date, last: date) -> date:
    """A day of the span, and often one of the dates found or the day beside it."""
    day = draw(st.dates(first, last))
    if found and draw(st.booleans()):
        day = draw(st.sampled_from(found)) + draw(st.integers(-1, 1)) * ONE_DAY
    return min(max(day, first), last)


@given(any_rule, spans(), spans())
def test_dates_are_sorted_unique_and_inside_every_limit(
    rule: Rule, span: tuple[date, date], effect: tuple[date, date]
) -> None:
    for start, end in (effect, span, (FIRST, LAST)):
        found = rule_dates(in_effect(rule, start, end), *span)
        assert found == sorted(set(found))
        assert all(max(span[0], start) <= day <= min(span[1], end) for day in found)


@given(any_rule, spans(), st.data())
def test_a_span_cut_in_two_gives_the_same_dates(
    rule: Rule, span: tuple[date, date], data: st.DataObject
) -> None:
    first, last = span
    limited = in_effect(rule)
    whole = rule_dates(limited, first, last)
    cuts = [near(data.draw, whole, first, last)]
    cuts += [end for year in range(first.year, last.year)
             for end in [date(year, 12, 31)] if year < first.year + 3]
    for cut in cuts:
        parts = [*rule_dates(limited, first, cut), *rule_dates(limited, cut + ONE_DAY, last)]
        assert parts == whole, cut


@given(any_rule, spans(), st.data())
def test_narrower_effective_dates_filter_the_wider_result(
    rule: Rule, span: tuple[date, date], data: st.DataObject
) -> None:
    wide = rule_dates(in_effect(rule), *span)
    start, end = sorted(near(data.draw, wide, *span) for _ in range(2))
    assert rule_dates(in_effect(rule, start, end), *span) == [d for d in wide if start <= d <= end]
    assert rule_dates(in_effect(rule, start), *span) == [d for d in wide if start <= d]


@given(nth_rules, years)
def test_nth_weekday(rule: Rule, year: int) -> None:
    day = rule_date(rule, year)
    if day is None:
        assert rule["n"] == 5
        fourth = rule_date({**rule, "n": 4}, year)
        assert fourth is not None and (fourth + timedelta(days=7)).month != rule["month"]
        return
    assert (day.year, day.month) == (year, rule["month"])
    assert WEEKDAYS[day.weekday()] == rule["weekday"]
    assert 7 * (rule["n"] - 1) + 1 <= day.day <= 7 * rule["n"]


@given(last_rules, years)
def test_last_weekday(rule: Rule, year: int) -> None:
    day = rule_date(rule, year)
    assert day is not None and (day.year, day.month) == (year, rule["month"])
    assert WEEKDAYS[day.weekday()] == rule["weekday"]
    assert (day + timedelta(days=7)).month != rule["month"]


@given(fixed_rules("fixed_with_sunday_observance", "fixed_with_weekend_adjustment"), years)
def test_an_observed_day_is_never_on_a_weekend(rule: Rule, year: int) -> None:
    day = rule_date(rule, year)
    assert day is None or day.weekday() < 5


@given(fixed_rules(), years)
def test_no_rule_moves_a_holiday_further_than_documented(rule: Rule, year: int) -> None:
    day = rule_date(rule, year)
    leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
    if (rule["month"], rule["day"]) == (2, 29) and not leap:
        assert day is None
        return
    holiday = date(year, rule["month"], rule["day"])
    if day is None:
        assert rule["rule"] == "fixed_with_sunday_observance" and holiday.weekday() == 5
        return
    least, most = MOVES[rule["rule"]]
    assert least <= (day - holiday).days <= most


@given(easter_rules, years)
def test_easter_offset(rule: Rule, year: int) -> None:
    day = rule_date(rule, year)
    assert day is not None
    easter = day - timedelta(days=rule["offset_days"])
    assert easter.weekday() == 6
    assert date(year, 3, 22) <= easter <= date(year, 4, 25)


@st.composite
def calendars(draw: st.DrawFn) -> dict[str, Any]:
    """A calendar whose one published span lists exactly the dates that its rules give."""
    first, last = draw(spans(days=1200))
    calendar: dict[str, Any] = {"rules": [], "closures": [], "early_closes": []}
    taken: set[tuple[str, date]] = set()
    for number in range(draw(st.integers(1, 5))):
        status = draw(st.sampled_from(sorted(LIST_OF)))
        rule = {**in_effect(draw(any_rule)), "name": f"Invented rule {number}", "status": status,
                "source_title": "Invented", "source_url": "https://example.org/rules",
                "checked_on": "2050-01-02"}
        if status == "early_close":
            rule |= {"early_close_time": "13:00", "scope": "trading"}
        found = rule_dates(rule, first, last)
        if any((status, day) in taken for day in found):
            continue  # Two rules on one date are refused: that is another test.
        taken |= {(status, day) for day in found}
        calendar["rules"].append(rule)
        calendar[LIST_OF[status]] += [
            {**generated_entry(rule, day), "evidence": "published", "predicted": False}
            for day in found
        ]
    for field in LIST_OF.values():
        calendar[field].sort(key=lambda entry: entry["date"])
    span = {"from": first.isoformat(), "to": last.isoformat(), "evidence": "published"}
    calendar["verification"] = {"coverage": {"sources": [span]}}
    return calendar


@given(calendars(), st.data())
def test_a_published_list_must_be_exactly_what_the_rules_give(
    calendar: dict[str, Any], data: st.DataObject
) -> None:
    report = Report("test")
    assert expand("a.json", calendar, report, Withdrawals([])) == calendar
    assert report.problems == []
    listed = [(field, index) for field in LIST_OF.values() for index in range(len(calendar[field]))]
    assume(listed)
    field, index = data.draw(st.sampled_from(listed))
    gone = calendar[field][index]["date"]
    shorter = [entry for place, entry in enumerate(calendar[field]) if place != index]
    expand("a.json", {**calendar, field: shorter}, report, Withdrawals([]))
    assert len(report.problems) == 1 and f"gives {gone}" in report.problems[0]


@pytest.mark.parametrize(
    ("profile", "derandomize", "examples"), [("gate", True, 300), ("weekly", False, 20_000)]
)
def test_profiles(profile: str, derandomize: bool, examples: int) -> None:
    found: Any = settings.get_profile(profile)
    assert (found.derandomize, found.max_examples) == (derandomize, examples)
    assert (found.database, found.deadline) == (None, None)

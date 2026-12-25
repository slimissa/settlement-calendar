"""Calendars that follow one schedule close on the same days."""

from __future__ import annotations

from reference import built_calendars, days, is_business_day

RESERVE_BANKS = ("NYFD", "US-FEDWIRE-FUNDS", "US-FEDWIRE-SECURITIES")


def shared_days(identities: tuple[str, ...]) -> list[str]:
    ranges = [built_calendars()[identity]["generation_range"] for identity in identities]
    return days(max(start for start, _ in ranges), min(end for _, end in ranges))


def test_the_reserve_banks_calendars_agree() -> None:
    calendars = [built_calendars()[identity] for identity in RESERVE_BANKS]
    compared = shared_days(RESERVE_BANKS)
    assert (compared[0], compared[-1]) == ("2025-01-01", "2027-12-31")
    for day in compared:
        assert len({is_business_day(calendar, day) for calendar in calendars}) == 1, day


def test_the_two_long_ones_agree_to_the_end() -> None:
    long_ones = ("NYFD", "US-FEDWIRE-SECURITIES")
    assert shared_days(long_ones)[-1] == "2099-12-31"
    first, second = (built_calendars()[identity] for identity in long_ones)
    assert [c["date"] for c in first["closures"]] == [c["date"] for c in second["closures"]]


def test_the_two_tokyo_calendars_agree_to_the_end() -> None:
    first, second = (built_calendars()[identity] for identity in ("JPTO", "JP-BOJNET"))
    assert first["generation_range"] == second["generation_range"]
    for field in ("date", "name", "evidence"):
        assert [c[field] for c in first["closures"]] == [c[field] for c in second["closures"]]


def test_the_two_london_calendars_agree_while_both_run() -> None:
    pair = ("GBLO", "GB-CHAPS")
    compared = shared_days(pair)
    assert (compared[0], compared[-1]) == ("2025-01-01", "2028-12-31")
    first, second = (built_calendars()[identity] for identity in pair)
    for day in compared:
        assert is_business_day(first, day) == is_business_day(second, day), day


def test_new_york_banks_close_with_the_reserve_bank() -> None:
    """USNY also records Saturdays, as the State does, and no answer differs."""
    pair = ("USNY", "NYFD")
    compared = shared_days(pair)
    assert (compared[0], compared[-1]) == ("2025-01-01", "2099-12-31")
    first, second = (built_calendars()[identity] for identity in pair)
    assert [d for d in compared if is_business_day(first, d) != is_business_day(second, d)] == []


# Typed from paragraph 60.52 of the Federal Reserve's Financial Accounting Manual, January 2026.
MANUAL = "https://www.federalreserve.gov/aboutthefed/chapter-6-reporting-requirements.htm"
PATTERN = [
    {"month": 1, "day": 1},
    {"month": 1, "weekday": "monday", "n": 3},
    {"month": 2, "weekday": "monday", "n": 3},
    {"month": 5, "weekday": "monday"},  # the last one
    {"month": 6, "day": 19},
    {"month": 7, "day": 4},
    {"month": 9, "weekday": "monday", "n": 1},
    {"month": 10, "weekday": "monday", "n": 2},
    {"month": 11, "day": 11},
    {"month": 11, "weekday": "thursday", "n": 4},
    {"month": 12, "day": 25},
]


def test_the_reserve_banks_rules_are_those_of_the_manual() -> None:
    for identity in RESERVE_BANKS:
        rules = built_calendars()[identity]["rules"]
        assert [{f: r[f] for f in ("month", "day", "weekday", "n") if f in r}
                for r in rules] == PATTERN, identity
        assert {r["source_url"] for r in rules} == {MANUAL}
        for rule in rules:  # Open on the Friday before a Saturday, closed on the Monday after a Sunday.
            wanted = "fixed_with_sunday_observance" if "day" in rule else (
                "nth_weekday" if "n" in rule else "last_weekday")
            assert rule["rule"] == wanted, (identity, rule["name"])

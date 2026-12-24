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
    assert shared_days(long_ones)[-1] == "2060-12-31"
    first, second = (built_calendars()[identity] for identity in long_ones)
    assert [c["date"] for c in first["closures"]] == [c["date"] for c in second["closures"]]

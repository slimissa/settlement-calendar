"""US-SIFMA-SETTLEMENT: the three groups of closures of ADR 0003, D17."""

from __future__ import annotations

from datetime import date

import pytest
from reference import OutOfRange, ask, built_calendars, days, entry, is_business_day
from test_usgs_closures import GOOD_FRIDAY_2026

SETTLEMENT = built_calendars()["US-SIFMA-SETTLEMENT"]
USGS = built_calendars()["USGS"]
NYFD = built_calendars()["NYFD"]
UNSETTLED = {  # SIFMA closes, the Reserve Banks are open, and no document speaks about settlement
    "2025-04-18": "2027-02-24",
    "2026-07-03": "2027-02-24",
    "2027-03-26": "2027-02-24",
    "2027-06-18": "2027-05-19",
    "2027-12-24": "2027-11-24",
    "2028-04-14": "2028-03-15",
}


def test_good_friday_2026_is_not_a_settlement_day() -> None:
    closure = entry(SETTLEMENT, "closures", "2026-04-03")
    assert closure["name"] == "Good Friday"
    assert closure["status"] == "closed"
    assert closure["predicted"] is False
    assert closure["evidence"] == "published"
    assert closure["source_url"] == GOOD_FRIDAY_2026
    assert not is_business_day(SETTLEMENT, "2026-04-03")


def test_independence_day_2026() -> None:
    day = "2026-07-03"
    assert ask(USGS, day) == (False, False, "published")
    assert ask(SETTLEMENT, day) == (False, True, "published")
    assert entry(USGS, "closures", day)["evidence"] == "published"
    assert entry(SETTLEMENT, "closures", day)["evidence"] == "unconfirmed"
    assert is_business_day(NYFD, day)


def test_the_unconfirmed_days_are_derived_from_the_other_calendars() -> None:
    derived = [
        closure["date"] for closure in USGS["closures"]
        if date.fromisoformat(closure["date"]).weekday() < 5
        and is_business_day(NYFD, closure["date"])
    ]
    assert derived == sorted(UNSETTLED)
    unconfirmed = {
        c["date"]: c["recheck_date"] for c in SETTLEMENT["closures"]
        if c["evidence"] == "unconfirmed" and c["predicted"] is False
    }
    assert unconfirmed == UNSETTLED
    spans = SETTLEMENT["verification"]["coverage"]["sources"]
    assert sorted(day for span in spans for day in span["unconfirmed"]) == sorted(UNSETTLED)


def test_every_other_closure_is_a_reserve_bank_holiday() -> None:
    end = SETTLEMENT["generation_range"][1]
    others = {
        c["date"]: (c["evidence"], c["source_url"]) for c in SETTLEMENT["closures"]
        if c["date"] not in UNSETTLED and c["date"] != "2026-04-03"
    }
    assert others == {
        c["date"]: ("published", c["source_url"]) for c in NYFD["closures"] if c["date"] <= end
    }


def test_it_differs_from_usgs_on_good_friday_2026_only() -> None:
    assert SETTLEMENT["generation_range"] == USGS["generation_range"]
    differing = [day for day in days(*USGS["generation_range"])
                 if is_business_day(USGS, day) != is_business_day(SETTLEMENT, day)]
    assert differing == ["2026-04-03"]


def test_trading_hours_are_not_recorded_here() -> None:
    assert SETTLEMENT["early_closes"] == [] and SETTLEMENT["ad_hoc_closures"] == []
    assert is_business_day(SETTLEMENT, "2025-01-09")


def test_range() -> None:
    assert SETTLEMENT["generation_range"] == ["2025-01-01", "2028-12-31"]
    with pytest.raises(OutOfRange):
        ask(SETTLEMENT, "2029-01-02")

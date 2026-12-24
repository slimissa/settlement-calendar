"""USGS: what SIFMA recommends for trading in the United States."""

from __future__ import annotations

import pytest
from reference import OutOfRange, ask, built_calendars, entry, is_business_day

USGS = built_calendars()["USGS"]
GOOD_FRIDAY_2026 = (
    "https://www.sifma.org/news/press-releases/sifma-fixed-income-market-close-recommendations-in-"
    "the-u-s-the-u-k-and-japan-for-good-friday-easter-monday-holidays-2026"
)


def test_good_friday_2026_is_an_early_close() -> None:
    close = entry(USGS, "early_closes", "2026-04-03")
    assert close["name"] == "Good Friday"
    assert close["status"] == "early_close"
    assert close["early_close_time"] == "12:00"
    assert close["scope"] == "trading"
    assert close["predicted"] is False
    assert close["evidence"] == "published"
    assert close["source_url"] == GOOD_FRIDAY_2026
    assert is_business_day(USGS, "2026-04-03")


@pytest.mark.parametrize("day", ["2025-04-18", "2027-03-26", "2028-04-14"])
def test_the_other_good_fridays_are_full_closes(day: str) -> None:
    assert entry(USGS, "closures", day)["evidence"] == "published"
    assert not is_business_day(USGS, day)


def test_the_day_of_mourning_is_an_ad_hoc_early_close() -> None:
    close = entry(USGS, "ad_hoc_closures", "2025-01-09")
    assert (close["status"], close["early_close_time"], close["scope"]) == (
        "early_close", "14:00", "trading",
    )
    assert close["evidence"] == "published" and "january-9-2025" in close["source_url"]
    assert ask(USGS, "2025-01-09") == (True, False, "published")


def test_presidents_day_2028_is_tentative() -> None:
    closure = entry(USGS, "closures", "2028-02-21")
    assert (closure["evidence"], closure["recheck_date"]) == ("tentative", "2027-12-31")
    assert ask(USGS, "2028-02-21") == (False, True, "published")
    others = [c for c in USGS["closures"] if c["evidence"] != "published"]
    assert others == [closure]


@pytest.mark.parametrize(
    ("day", "is_open"),
    [
        ("2026-07-03", False),  # the Friday before a holiday on a Saturday
        ("2026-07-02", True),  # an early close
        ("2027-12-31", True),  # an early close: no full close for 1 January 2028, a Saturday
        ("2028-01-03", True),
        ("2028-11-10", True),  # the Friday before Veterans Day, which SIFMA lists on the Saturday
        ("2028-11-11", False),
        ("2028-12-26", True),
    ],
)
def test_days(day: str, is_open: bool) -> None:
    assert is_business_day(USGS, day) == is_open


def test_early_closes() -> None:
    dates = [close["date"] for close in USGS["early_closes"]]
    assert {year: sum(d.startswith(year) for d in dates) for year in
            ("2025", "2026", "2027", "2028")} == {"2025": 6, "2026": 6, "2027": 6, "2028": 4}
    assert all(close["scope"] == "trading" for close in USGS["early_closes"])
    noon = [c["date"] for c in USGS["early_closes"] if c["early_close_time"] != "14:00"]
    assert noon == ["2026-04-03"]


def test_range_and_no_rules() -> None:
    assert USGS["generation_range"] == ["2025-01-01", "2028-12-31"]
    assert USGS["rules"] == []
    with pytest.raises(OutOfRange):
        ask(USGS, "2029-01-02")

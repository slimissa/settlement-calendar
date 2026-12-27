"""TN-SGMT: two lists that disagree, days that await the moon, and the numbers of the bulletins."""

from __future__ import annotations

import contextlib
import io
from datetime import date, timedelta
from itertools import combinations
from pathlib import Path

import check_recheck_dates
import pytest
import settlement_calendar
from reference import ROOT, built_calendars, entry

CALENDAR = built_calendars()["TN-SGMT"]
REGISTRY = settlement_calendar.load()
EXCHANGE = "https://tunis-stockexchange.com/en/jours-feries"
DEPOSITORY = "https://www.tunisieclearing.com/tc/fr/jours-feries"

# Typed from the first page of each bulletin. There is one bulletin for each session.
BULLETINS = {"2026-03-18": 8801, "2026-05-22": 8845, "2026-05-29": 8848, "2026-06-17": 8860,
             "2026-07-30": 8891, "2026-08-26": 8908}
# Typed from the two lists of 2027: the feasts that carry a mark.
MARKED = {
    EXCHANGE: {"2027-03-09", "2027-03-10", "2027-03-11", "2027-05-16", "2027-05-17", "2027-06-06",
               "2027-08-14"},
    DEPOSITORY: {"2027-03-10", "2027-03-11", "2027-03-12", "2027-05-17", "2027-05-18", "2027-06-06",
                 "2027-08-14"},
}
DISPUTED = ["2027-03-09", "2027-03-12", "2027-05-16", "2027-05-18"]


@pytest.mark.parametrize(("first", "last"), list(combinations(BULLETINS, 2)))
def test_the_sessions_between_two_bulletins(first: str, last: str) -> None:
    count = REGISTRY.business_days_between("TN-SGMT", first, last)
    assert count.days == BULLETINS[last] - BULLETINS[first]
    assert count.evidence == "published"


def weekdays(first: str, last: str) -> list[str]:
    """The weekdays after the first day, up to the last one."""
    day, end = date.fromisoformat(first), date.fromisoformat(last)
    days = [day + timedelta(days=n) for n in range(1, (end - day).days + 1)]
    return [str(day) for day in days if day.weekday() < 5]


def test_eid_al_fitr_of_2026_did_not_move() -> None:
    """A day earlier it closes 19 March, a day later 23 March. The numbers leave room for neither."""
    closed = {c["date"] for c in CALENDAR["closures"]}
    between = weekdays("2026-03-18", "2026-05-22")
    sessions = BULLETINS["2026-05-22"] - BULLETINS["2026-03-18"]
    assert len([day for day in between if day not in closed]) == sessions == 44
    for moved in ("2026-03-19", "2026-03-23"):
        assert moved in between and moved not in closed
        assert len([day for day in between if day not in closed | {moved}]) == 43
    for day in ("2026-03-21", "2026-03-22"):
        found = entry(CALENDAR, "closures", day)
        assert found["evidence"] == "published" and "recheck_date" not in found


@pytest.mark.parametrize(
    ("day", "is_open", "evidence"),
    [
        ("2026-03-21", False, "published"),
        ("2026-06-16", False, "published"),
        ("2027-03-08", True, "published"),
        ("2027-03-09", False, "unconfirmed"),
        ("2027-03-10", False, "tentative"),
        ("2027-03-12", False, "unconfirmed"),
        ("2027-03-15", True, "published"),
        ("2027-05-03", True, "published"),  # 1 May is a Saturday, and no day replaces it
        ("2027-05-17", False, "tentative"),
        ("2027-05-18", False, "unconfirmed"),
        ("2027-06-07", True, "predicted"),
        ("2027-06-08", True, "published"),
        ("2027-07-26", True, "published"),
    ],
)
def test_answers_through_the_wrapper(day: str, is_open: bool, evidence: str) -> None:
    answer = REGISTRY.is_business_day("TN-SGMT", day)
    assert (answer.open, answer.evidence) == (is_open, evidence)
    assert answer.doubtful is (evidence != "published")


def test_a_count_over_march_2027_is_doubtful() -> None:
    count = REGISTRY.business_days_between("TN-SGMT", "2027-03-01", "2027-04-01")
    assert (count.days, count.evidence, count.doubtful) == (19, "unconfirmed", True)
    assert not REGISTRY.business_days_between("TN-SGMT", "2027-04-01", "2027-05-01").doubtful


def test_the_marked_days_follow_the_two_lists() -> None:
    both = MARKED[EXCHANGE] & MARKED[DEPOSITORY]
    assert sorted(MARKED[EXCHANGE] ^ MARKED[DEPOSITORY]) == DISPUTED
    for day in both | set(DISPUTED):
        closure = entry(CALENDAR, "closures", day)
        assert closure["evidence"] == ("tentative" if day in both else "unconfirmed")
        assert day in MARKED[closure["source_url"]], "it cites a list that names it"
    others = [c for c in CALENDAR["closures"]
              if c["date"].startswith("2027") and c["date"] not in both | set(DISPUTED)]
    assert {(c["evidence"], c["source_url"]) for c in others} == {("published", DEPOSITORY)}


def test_the_disagreement_is_recorded() -> None:
    spans = {span["from"]: span for span in CALENDAR["verification"]["coverage"]["sources"]}
    assert list(spans) == ["2026-01-01", "2027-01-01", "2027-06-06", "2027-06-08"]
    assert spans["2027-01-01"]["unconfirmed"] == spans["2027-01-01"]["contradicted_by"] == DISPUTED
    assert spans["2026-01-01"]["unconfirmed"] == []
    assert (spans["2027-06-06"]["to"], spans["2027-06-06"]["evidence"]) == ("2027-06-07", "predicted")
    assert {start: span["recheck_date"] for start, span in spans.items()} == {
        "2026-01-01": None, "2027-01-01": "2027-03-09", "2027-06-06": "2027-06-07",
        "2027-06-08": "2027-12-15"}


def test_each_feast_is_looked_at_again() -> None:
    found: dict[str, set[str]] = {}
    for closure in CALENDAR["closures"]:
        if closure["date"].startswith("2027") and "recheck_date" in closure:
            found.setdefault(closure["name"], set()).add(closure["recheck_date"])
    assert found == {
        "Eid al-Fitr": {"2027-03-09"}, "Eid al-Adha": {"2027-05-13"},
        "Islamic New Year": {"2027-06-07"}, "Mawlid al-Nabawi (Prophet's Birthday)": {"2027-08-12"}}


def test_the_first_day_on_which_the_check_fails_because_of_it(tmp_path: Path) -> None:
    (tmp_path / "calendars").mkdir()
    source = ROOT / "calendars/TN-SGMT.json"
    (tmp_path / "calendars/TN-SGMT.json").write_bytes(source.read_bytes())
    day = date(2026, 12, 27)
    while True:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            code = check_recheck_dates.main(["--root", str(tmp_path), "--today", day.isoformat()])
        if code:
            break
        day += timedelta(days=1)
    assert (code, day) == (1, date(2027, 3, 10))


def test_what_it_is() -> None:
    about = REGISTRY.calendar("TN-SGMT")
    assert (about.kind, about.country, about.currencies, about.timezone) == (
        "payment_system", "TN", ("TND",), "Africa/Tunis")
    assert CALENDAR["fpml_business_center"] is None
    assert "TNTU" not in REGISTRY.calendar_ids
    with pytest.raises(settlement_calendar.OutOfRange):
        REGISTRY.is_business_day("TN-SGMT", "2028-01-03")

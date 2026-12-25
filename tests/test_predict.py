"""tools/predict.py, against the lists that were read and against a second method.

The published lists are typed here from the authorities' pages. The equinoxes are
computed again with an astronomical method that shares nothing with the formula of the build.
"""

from __future__ import annotations

import json
import math
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import gen_sentinel_sources
import pytest
import repo_tree
from build import OUTPUT, main
from hypothesis import given
from hypothesis import strategies as st
from predict import (
    EQUINOX_YEARS,
    EXCEPTIONS,
    NEAR_MIDNIGHT,
    PREDICTED_AS_OF,
    PREDICTORS,
    equinox,
    london,
    national_holidays,
    new_york,
    predicted_closures,
    tokyo,
)
from reference import ask
from repo_tree import MINIMAL, read, write
from schema_rules import validator

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = json.loads((ROOT / "schema.json").read_text(encoding="utf-8"))
SUNDAY = 6
ONE_DAY = timedelta(days=1)
years = st.integers(EQUINOX_YEARS.start, EQUINOX_YEARS.stop - 1)


# The lists. The Bank of Japan's page: month, and the days of the month.
BANK_OF_JAPAN = {
    2026: {1: (1, 2, 3, 12), 2: (11, 23), 3: (20,), 4: (29,), 5: (3, 4, 5, 6), 7: (20,), 8: (11,),
           9: (21, 22, 23), 10: (12,), 11: (3, 23), 12: (31,)},
    2027: {1: (1, 2, 3, 11), 2: (11, 23), 3: (21, 22), 4: (29,), 5: (3, 4, 5), 7: (19,), 8: (11,),
           9: (20, 23), 10: (11,), 11: (3, 23), 12: (31,)},
}
# The Cabinet Office's page: the national holidays, and the days it calls only a holiday.
CABINET_OFFICE = {
    2026: ("01-01 01-12 02-11 02-23 03-20 04-29 05-03 05-04 05-05 07-20 08-11 09-21 09-23 10-12 "
           "11-03 11-23", "05-06 09-22"),
    2027: ("01-01 01-11 02-11 02-23 03-21 04-29 05-03 05-04 05-05 07-19 08-11 09-20 09-23 10-11 "
           "11-03 11-23", "03-22"),
}


@pytest.mark.parametrize("year", [2026, 2027])
def test_tokyo_gives_the_bank_of_japans_list(year: int) -> None:
    listed = [date(year, month, day) for month, days in BANK_OF_JAPAN[year].items() for day in days]
    assert [prediction.day for prediction in tokyo(year)] == listed


@pytest.mark.parametrize("year", [2026, 2027])
def test_tokyo_gives_the_cabinet_offices_list(year: int) -> None:
    named, others = (
        [date.fromisoformat(f"{year}-{day}") for day in days.split()]
        for days in CABINET_OFFICE[year]
    )
    assert sorted(national_holidays(year)) == named
    given_too = [p.day for p in tokyo(year) if p.basis == "national" and p.day not in named]
    assert given_too == others


def test_the_two_examples_of_the_cabinet_office() -> None:
    """The page shows a substitute holiday in 2019 and a day between two holidays in 2015."""
    names = {p.day: p.name for year in (2015, 2019) for p in tokyo(year)}
    assert names[date(2019, 5, 6)] == "Substitute holiday"
    assert names[date(2015, 9, 22)] == "Holiday between two national holidays"


# GOV.UK, England and Wales: the two tables of each year, in date order.
GOV_UK = {
    2021: "01-01 04-02 04-05 05-03 05-31 08-30 12-27 12-28",
    2022: "01-03 04-15 04-18 05-02 06-02 06-03 08-29 09-19 12-26 12-27",
    2023: "01-02 04-07 04-10 05-01 05-08 05-29 08-28 12-25 12-26",
    2024: "01-01 03-29 04-01 05-06 05-27 08-26 12-25 12-26",
    2025: "01-01 04-18 04-21 05-05 05-26 08-25 12-25 12-26",
    2026: "01-01 04-03 04-06 05-04 05-25 08-31 12-25 12-28",
    2027: "01-01 03-26 03-29 05-03 05-31 08-30 12-27 12-28",
    2028: "01-03 04-14 04-17 05-01 05-29 08-28 12-25 12-26",
    2029: "01-01 03-30 04-02 05-07 05-28 08-27 12-25 12-26",
}
# The only differences allowed, each with its reason.
LISTED_ONLY = {
    "2022-06-02": "the Spring bank holiday, moved from 30 May",
    "2022-06-03": "a day added for the Platinum Jubilee",
    "2022-09-19": "a day added for a State Funeral",
    "2023-05-08": "a day added for a coronation",
}
PREDICTED_ONLY = {"2022-05-30": "the Spring bank holiday, moved to 2 June"}


def test_london_gives_the_published_list_but_for_five_days() -> None:
    listed = {f"{year}-{day}" for year, days in GOV_UK.items() for day in days.split()}
    predicted = {p.day.isoformat() for year in GOV_UK for p in london(year)}
    assert listed - predicted == set(LISTED_ONLY)
    assert predicted - listed == set(PREDICTED_ONLY)


@pytest.mark.parametrize(
    ("year", "names"),
    [
        (2026, {"12-25": "Christmas Day", "12-28": "Boxing Day (substitute day)"}),
        (2021, {"12-27": "Christmas Day (substitute day)", "12-28": "Boxing Day (substitute day)"}),
        (2022, {"12-26": "Boxing Day", "12-27": "Christmas Day (substitute day)",
                "01-03": "New Year's Day (substitute day)"}),
        (2023, {"01-02": "New Year's Day (substitute day)", "05-01": "Early May bank holiday",
                "05-29": "Spring bank holiday", "08-28": "Summer bank holiday"}),
    ],
)
def test_london_uses_the_names_of_the_list(year: int, names: dict[str, str]) -> None:
    found = {p.day.isoformat()[5:]: p.name for p in london(year)}
    assert {day: found[day] for day in names} == names


# The State of New York, without the two days marked as days on which the Reserve Bank is open.
NEW_YORK = {
    2025: "01-01 01-20 02-17 05-26 06-19 07-04 09-01 10-13 11-11 11-27 12-25",
    2026: "01-01 01-19 02-16 05-25 06-19 07-04 09-07 10-12 11-11 11-26 12-25",
    2027: "01-01 01-18 02-15 05-31 06-19 07-05 09-06 10-11 11-11 11-25 12-25",
}
MARKED = ("2025-02-12", "2025-11-04", "2026-02-12", "2026-11-03", "2027-02-12", "2027-11-02")


def test_new_york_gives_the_lists_of_the_state() -> None:
    predicted = [p.day.isoformat() for year in NEW_YORK for p in new_york(year)]
    assert predicted == [f"{year}-{day}" for year, days in NEW_YORK.items() for day in days.split()]
    assert not set(MARKED) & set(predicted)


# The equinoxes by a second method: Meeus, Astronomical Algorithms, chapter 27.
# (amplitude, phase and rate in degrees) of the periodic terms, table 27.C.
TERMS = (
    (485, 324.96, 1934.136), (203, 337.23, 32964.467), (199, 342.08, 20.186),
    (182, 27.85, 445267.112), (156, 73.14, 45036.886), (136, 171.52, 22518.443),
    (77, 222.54, 65928.934), (74, 296.72, 3034.906), (70, 243.58, 9037.513),
    (58, 119.81, 33718.147), (52, 297.17, 150.678), (50, 21.02, 2281.226),
    (45, 247.54, 29929.562), (44, 325.15, 31555.956), (29, 60.93, 4443.417),
    (18, 155.12, 67555.328), (17, 288.79, 4562.452), (16, 198.04, 62894.029),
    (14, 199.76, 31436.921), (12, 95.39, 14577.848), (12, 287.11, 31931.756),
    (12, 320.81, 34777.259), (9, 227.73, 1222.114), (8, 15.45, 16859.074),
)
MEAN = {
    3: (2451623.80984, 365242.37404, 0.05169, -0.00411, -0.00057),
    9: (2451810.21715, 365242.01767, -0.11575, 0.00337, 0.00078),
}


def delta_t(year: float) -> float:
    """Seconds between the uniform time of astronomy and universal time (Espenak and Meeus)."""
    if year < 1986:
        t = year - 1975
        return 45.45 + 1.067 * t - t**2 / 260 - t**3 / 718
    t = year - 2000
    if year < 2005:
        return (63.86 + 0.3345 * t - 0.060374 * t**2 + 0.0017275 * t**3 + 0.000651814 * t**4
                + 0.00002373599 * t**5)
    if year < 2050:
        return 62.92 + 0.32217 * t + 0.005589 * t**2
    return -20 + 32 * ((year - 1820) / 100) ** 2 - 0.5628 * (2150 - year)


def equinox_in_japan(year: int, month: int) -> datetime:
    """The moment of the equinox, on a clock in Japan."""
    thousands = (year - 2000) / 1000
    mean = sum(factor * thousands**power for power, factor in enumerate(MEAN[month]))
    centuries = (mean - 2451545.0) / 36525
    w = math.radians(35999.373 * centuries - 2.47)
    scale = 1 + 0.0334 * math.cos(w) + 0.0007 * math.cos(2 * w)
    periodic = sum(a * math.cos(math.radians(b + c * centuries)) for a, b, c in TERMS)
    julian = mean + 0.00001 * periodic / scale
    seconds = (julian - 2451545.0) * 86400 - delta_t(year + month / 12) + 9 * 3600
    return datetime(2000, 1, 1, 12) + timedelta(seconds=seconds)


def minutes_from_midnight(moment: datetime) -> float:
    minutes = moment.hour * 60 + moment.minute + moment.second / 60
    return min(minutes, 1440 - minutes)


EQUINOXES = {(year, month): equinox_in_japan(year, month)
             for year in EQUINOX_YEARS for month in (3, 9)}


def test_the_second_method_gives_a_known_equinox() -> None:
    """20 March 2000 at 7:35 in universal time, which every almanac gives."""
    moment = EQUINOXES[2000, 3]
    assert abs(moment - datetime(2000, 3, 20, 16, 35)) < timedelta(minutes=1)


def test_both_methods_give_the_same_day_for_every_equinox() -> None:
    assert len(EQUINOXES) == 240
    for (year, month), moment in EQUINOXES.items():
        assert equinox(year, month) == moment.date(), moment


def test_the_equinoxes_near_midnight_are_listed() -> None:
    near = {key for key, moment in EQUINOXES.items() if minutes_from_midnight(moment) < 30}
    assert near == NEAR_MIDNIGHT


@pytest.mark.parametrize("year", [1979, 2100])
def test_no_equinox_outside_the_checked_years(year: int) -> None:
    with pytest.raises(ValueError, match=f"the equinoxes of {year} were not checked"):
        equinox(year, 3)


def test_the_days_between_two_holidays() -> None:
    found = [p.day for year in range(2028, 2100) for p in tokyo(year)
             if p.name.startswith("Holiday between")]
    assert [day.year for day in found] == [
        2032, 2037, 2043, 2049, 2054, 2060, 2071, 2077, 2088, 2094, 2099,
    ]
    assert {day.month for day in found} == {9}


# What must hold in every year.


@given(years)
def test_sixteen_national_holidays_and_no_day_twice(year: int) -> None:
    assert len(national_holidays(year)) == 16
    days = [prediction.day for prediction in tokyo(year)]
    assert days == sorted(set(days))
    assert {day.year for day in days} == {year}
    assert {date(year, 1, 1), date(year, 1, 2), date(year, 1, 3), date(year, 12, 31)} <= set(days)


@given(years)
def test_london_has_eight_weekdays_a_year(year: int) -> None:
    days = [prediction.day for prediction in london(year)]
    assert len(days) == 8 and days == sorted(set(days))
    assert all(day.year == year and day.weekday() < 5 for day in days)
    assert [p.confidence for p in london(year)].count("medium") == 2
    assert {p.day.month for p in london(year) if p.confidence == "medium"} == {5}


@given(years)
def test_new_york_has_eleven_days_a_year_and_no_sunday(year: int) -> None:
    days = [prediction.day for prediction in new_york(year)]
    assert len(days) == 11 and days == sorted(set(days))
    assert all(day.year == year and day.weekday() != SUNDAY for day in days)
    assert {p.confidence for p in new_york(year)} == {"high"}
    (thanksgiving,) = [p.day for p in new_york(year) if p.name == "Thanksgiving Day"]
    assert 22 <= thanksgiving.day <= 28, "the fourth Thursday, and not always the last"


@given(years)
def test_a_national_holiday_on_a_sunday_has_its_substitute(year: int) -> None:
    national = set(national_holidays(year))
    closed = {prediction.day: prediction for prediction in tokyo(year)}
    substitutes = set()
    for day in national:
        if day.weekday() == SUNDAY:
            after = min(d for d in (day + ONE_DAY * n for n in range(1, 8)) if d not in national)
            assert closed[after].name == "Substitute holiday"
            substitutes.add(after)
    assert substitutes == {d for d, p in closed.items() if p.name == "Substitute holiday"}


@given(years)
def test_a_day_between_two_national_holidays_is_closed(year: int) -> None:
    national = set(national_holidays(year))
    closed = {prediction.day: prediction for prediction in tokyo(year)}
    for day in national:
        if day + 2 * ONE_DAY in national:
            assert day + ONE_DAY in closed
    for day, prediction in closed.items():
        if prediction.name.startswith("Holiday between"):
            assert {day - ONE_DAY, day + ONE_DAY} <= national and day not in national


@given(years)
def test_confidence_follows_the_equinoxes(year: int) -> None:
    """Without its equinox, a date that depends on one is no longer given."""
    sure = [day for day, p in national_holidays(year).items() if "Equinox" not in p.name]
    for prediction in tokyo(year):
        near = (year, prediction.day.month) in NEAR_MIDNIGHT
        if prediction.day.month not in (3, 9) or prediction.day in sure:
            assert prediction.confidence == "high", prediction
        elif prediction.day - ONE_DAY in sure and prediction.day.weekday() == 0:
            assert prediction.confidence == "high", prediction
        else:
            assert prediction.confidence == ("low" if near else "medium"), prediction


def test_low_confidence_reaches_the_dates_that_depend_on_the_equinox() -> None:
    low = {p.day for year in EQUINOX_YEARS for p in tokyo(year) if p.confidence == "low"}
    assert low >= {equinox(*key) for key in NEAR_MIDNIGHT}
    assert date(2088, 9, 21) not in low  # 2088-09 is not near midnight: only 2088-03 is


# The entries, and the build.

CITED = [
    {"source_title": f"Invented title {n}", "source_url": url, "checked_on": "2050-01-02",
     "covers_to": "2099-12-31"}
    for n, url in enumerate(sorted({u for p in PREDICTORS.values() for u in p.documents.values()}))
]


def span(first: date, last: date) -> dict[str, Any]:
    return {"from": first.isoformat(), "to": last.isoformat(), "source": "invented",
            "evidence": "predicted", "documents": CITED, "unconfirmed": [], "contradicted_by": [],
            "recheck_date": "2050-03-01"}


@given(st.sampled_from(sorted(PREDICTORS)), years)
def test_every_entry_follows_the_schema(identity: str, year: int) -> None:
    closure = validator(SCHEMA, "closure")
    for entry in predicted_closures(identity, span(date(year, 1, 1), date(year, 12, 31))):
        assert list(closure.iter_errors(entry)) == []
        assert entry["predicted_as_of"] == PREDICTED_AS_OF
        assert entry["recheck_date"] == "2050-03-01"


in_range = st.dates(date(EQUINOX_YEARS.start, 1, 1), date(EQUINOX_YEARS.stop - 1, 12, 30))


@given(in_range, in_range, in_range)
def test_a_span_cut_in_two_gives_the_same_entries(a: date, b: date, c: date) -> None:
    first, cut, last = sorted((a, b, c))
    whole = predicted_closures("JPTO", span(first, last))
    halves = [span(first, cut)] + ([span(cut + ONE_DAY, last)] if cut < last else [])
    assert whole == [entry for half in halves for entry in predicted_closures("JPTO", half)]


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    """An invented repository with JPTO: 2050 is published, and 2051 predicted."""
    root = repo_tree.build(tmp_path / "repo")
    data = read(root / MINIMAL)
    (root / MINIMAL).unlink()
    data.update(calendar_id="JPTO", generation_range=["2050-01-01", "2051-12-31"])
    coverage = data["verification"]["coverage"]
    coverage["to"] = "2051-12-31"
    coverage["sources"].append(span(date(2051, 1, 1), date(2051, 12, 31)))
    write(root / "calendars/JPTO.json", data)
    return root


def change(tree: Path, edit: Any) -> int:
    data = read(tree / "calendars/JPTO.json")
    edit(data)
    write(tree / "calendars/JPTO.json", data)
    return main(["--root", str(tree)])


def built(tree: Path) -> dict[str, Any]:
    (found,) = [c for c in read(tree / OUTPUT)["calendars"] if c["calendar_id"] == "JPTO"]
    return dict(found)


def test_build_fills_a_predicted_span_only(tree: Path) -> None:
    assert main(["--root", str(tree)]) == 0
    closures = built(tree)["closures"]
    assert [c["date"] for c in closures] == [p.day.isoformat() for p in tokyo(2051)]
    assert {(c["evidence"], c["predicted"]) for c in closures} == {("predicted", True)}


def typed(day: str, evidence: str = "published") -> dict[str, Any]:
    entry = {"date": day, "name": "Invented", "status": "closed", "predicted": False,
             "evidence": evidence, "source_title": "Invented", "checked_on": "2050-01-02",
             "source_url": "https://example.org/list"}
    if evidence == "predicted":
        entry.update(predicted=True, predicted_reason="Invented.", predicted_as_of="2050-01-02",
                     prediction_confidence="low", recheck_date="2050-03-01")
    return entry


def test_build_keeps_a_published_date_that_no_prediction_gives(tree: Path) -> None:
    assert change(tree, lambda d: d["closures"].append(typed("2051-06-01"))) == 0
    closures = [c["date"] for c in built(tree)["closures"]]
    assert "2051-06-01" in closures and closures == sorted(closures)


@pytest.mark.parametrize(("day", "evidence"), [("2051-05-04", "published"),
                                               ("2051-06-01", "predicted")])
def test_build_refuses_a_typed_prediction(
    tree: Path, capsys: pytest.CaptureFixture[str], day: str, evidence: str
) -> None:
    assert change(tree, lambda d: d["closures"].append(typed(day, evidence))) == 1
    assert capsys.readouterr().err.splitlines() == [
        f"calendars/JPTO.json: $.closures[0]: {day} is typed, but tools/predict.py gives the dates "
        "of a predicted span"
    ]


def test_build_needs_the_document_that_a_prediction_cites(
    tree: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def drop(data: Any) -> None:
        documents = data["verification"]["coverage"]["sources"][1]["documents"]
        documents[:] = [d for d in documents if "japaneselawtranslation" not in d["source_url"]]

    assert change(tree, drop) == 2
    assert "the predicted span from 2051-01-01 does not list https://www.japaneselaw" in (
        capsys.readouterr().err)


def test_a_calendar_without_a_predictor_gets_nothing(tree: Path) -> None:
    data = read(tree / "calendars/JPTO.json")
    (tree / "calendars/JPTO.json").unlink()
    write(tree / "calendars/ZZAA.json", {**data, "calendar_id": "ZZAA"})
    assert main(["--root", str(tree)]) == 0
    (found,) = [c for c in read(tree / OUTPUT)["calendars"] if c["calendar_id"] == "ZZAA"]
    assert found["closures"] == []


# Withdrawn predictions (D32), on the London year 2022.

MOVED = {"calendar_id": "GBLO", "date": "2022-05-30", "reason": "Moved to 2 June by proclamation.",
         "source_title": "Invented proclamation", "source_url": "https://example.org/proclamation",
         "checked_on": "2050-01-02"}
ADDED = ("2022-06-02", "2022-06-03", "2022-09-19")


def london_2022(root: Path, exceptions: list[dict[str, Any]], added: tuple[str, ...] = ADDED) -> int:
    """Build an invented repository where the London year 2022 is predicted."""
    tree = repo_tree.build(root)
    data = read(tree / MINIMAL)
    (tree / MINIMAL).unlink()
    data.update(calendar_id="GBLO", fpml_business_center="GBLO",
                generation_range=["2022-01-01", "2022-12-31"],
                closures=[typed(day) for day in added])
    data["weekend"][0]["effective_from"] = "2022-01-01"
    data["verification"]["coverage"].update({
        "from": "2022-01-01", "to": "2022-12-31",
        "sources": [span(date(2022, 1, 1), date(2022, 12, 31))],
    })
    write(tree / "calendars/GBLO.json", data)
    write(tree / EXCEPTIONS, {"exceptions": exceptions})
    return main(["--root", str(tree)])


def answers(root: Path, *days: str) -> list[bool]:
    (found,) = [c for c in read(root / OUTPUT)["calendars"] if c["calendar_id"] == "GBLO"]
    return [ask(found, day).is_open for day in days]


def test_a_moved_day_opens_and_its_new_date_closes(tmp_path: Path) -> None:
    moved = ("2022-05-30", "2022-06-02")
    assert london_2022(tmp_path / "before", [], ()) == 0
    assert answers(tmp_path / "before", *moved) == [False, True]
    assert london_2022(tmp_path / "after", [MOVED]) == 0
    assert answers(tmp_path / "after", *moved) == [True, False]
    closures = read(tmp_path / "after" / OUTPUT)["calendars"]
    (found,) = [c["closures"] for c in closures if c["calendar_id"] == "GBLO"]
    assert [c["date"][5:] for c in found] == GOV_UK[2022].split()


def test_an_authority_can_confirm_a_predicted_day(tmp_path: Path) -> None:
    """The prediction is withdrawn, and the same day is typed with the authority's citation."""
    confirmed = {**MOVED, "date": "2022-05-02", "reason": "Confirmed."}
    assert london_2022(tmp_path / "typed", [], ("2022-05-02",)) == 1
    assert london_2022(tmp_path / "both", [confirmed], ("2022-05-02",)) == 0
    assert answers(tmp_path / "both", "2022-05-02") == [False]


@pytest.mark.parametrize(
    "change",
    [{"date": "2022-05-31"}, {"date": "2023-05-29"}, {"calendar_id": "ZZZZ"},
     {"calendar_id": "JPTO"}],
    ids=["not predicted", "outside the span", "unknown calendar", "calendar not in the tree"],
)
def test_an_exception_that_matches_nothing_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], change: dict[str, str]
) -> None:
    entry = {**MOVED, **change}
    assert london_2022(tmp_path / "repo", [MOVED, entry]) == 1
    assert capsys.readouterr().err.splitlines() == [
        f"{EXCEPTIONS}: $.exceptions[1]: {entry['calendar_id']} {entry['date']} matches no "
        "predicted date; remove it, or correct it"
    ]
    assert not answers_exist(tmp_path / "repo")


def answers_exist(root: Path) -> bool:
    return any(c["calendar_id"] == "GBLO" for c in read(root / OUTPUT)["calendars"])


@pytest.mark.parametrize(
    ("exceptions", "message"),
    [
        ([MOVED, MOVED], "GBLO 2022-05-30 is there twice"),
        ([{**MOVED, "note": "x"}], "needs text in calendar_id, date, reason"),
        ([{k: v for k, v in MOVED.items() if k != "reason"}], "needs text in calendar_id"),
        ([{**MOVED, "reason": " "}], "needs text in calendar_id"),
        ([{**MOVED, "date": "2022-05-32"}], ".date: is not a YYYY-MM-DD date"),
        ([{**MOVED, "source_url": "http://example.org"}], ".source_url: is not an https address"),
        ("none", 'is not {"exceptions": [...]}'),
    ],
)
def test_a_malformed_exception_cannot_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], exceptions: Any, message: str
) -> None:
    assert london_2022(tmp_path / "repo", exceptions) == 2
    assert message in capsys.readouterr().err


def test_the_source_of_an_exception_is_watched(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    assert london_2022(root, [MOVED]) == 0
    assert gen_sentinel_sources.main(["--root", str(root)]) == 0
    listed = {e["url"]: e["used_by"] for e in read(root / "tools/sentinel_sources.json")["sources"]}
    assert listed["https://example.org/proclamation"] == [EXCEPTIONS]

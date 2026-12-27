"""The built calendars against closed days typed by hand from the authorities' documents.

tests/ground_truth/<calendar_id>_<year>.json was typed before the calendar files were written, so
that the two are independent. A file is never corrected from a calendar: read the document again.
"""

from __future__ import annotations

import copy
import json
import re
from datetime import date
from pathlib import Path
from typing import Any

import pytest
import repo_tree
from build import main as build
from reference import ROOT, OutOfRange, ask, built_calendars, days, is_business_day
from repo_tree import COMPLETE, built_calendar, read

FOLDER = ROOT / "tests" / "ground_truth"
YEARS = ("2026", "2027")
NAMES = sorted(path.stem for path in FOLDER.glob("*.json"))


def truth(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((FOLDER / f"{name}.json").read_text(encoding="utf-8"))
    return data


def without_truth(identities: set[str], names: list[str]) -> list[str]:
    return sorted(f"{i}_{year}" for i in identities for year in YEARS if f"{i}_{year}" not in names)


def differences(calendar: dict[str, Any], year: str, expected: dict[str, Any]) -> list[str]:
    closed = set(expected["closed_weekdays"])
    found = []
    for day in days(f"{year}-01-01", f"{year}-12-31"):
        should_open = date.fromisoformat(day).weekday() < 5 and day not in closed
        if is_business_day(calendar, day) != should_open:
            found.append(f"{day} should be {'open' if should_open else 'closed'}")
    early = {
        (e["date"], e["early_close_time"], e["scope"])
        for e in [*calendar["early_closes"], *calendar["ad_hoc_closures"]]
        if e["status"] == "early_close" and e["date"].startswith(year)
    }
    wanted = {(e["date"], e["time"], e["scope"]) for e in expected["early_closes"]}
    found += [f"{' '.join(e)} is not in the document" for e in sorted(early - wanted)]
    found += [f"{' '.join(e)} is missing" for e in sorted(wanted - early)]
    return found


@pytest.mark.parametrize("name", NAMES)
def test_ground_truth_is_well_formed(name: str) -> None:
    data = truth(name)
    year = name.rpartition("_")[2]
    assert set(data) - {"evidence"} == {"source", "closed_weekdays", "early_closes"}
    assert list(data.get("evidence", data["closed_weekdays"])) == data["closed_weekdays"]
    assert data["source"]
    for source in data["source"]:
        assert re.fullmatch(r"[PQ]\d+", source["document"]) and source["url"].startswith("https://")
        assert re.fullmatch(r"[eq]\d+\.pdf", source["file"])
    early = [e["date"] for e in data["early_closes"]]
    for listed in (data["closed_weekdays"], early):
        assert listed == sorted(set(listed))
        assert all(day.startswith(year) and date.fromisoformat(day).weekday() < 5 for day in listed)
    assert not set(early) & set(data["closed_weekdays"])


@pytest.mark.parametrize("name", NAMES)
def test_built_calendar_matches_the_ground_truth(name: str) -> None:
    identity, _, year = name.rpartition("_")
    if identity in built_calendars():
        assert differences(built_calendars()[identity], year, truth(name)) == []


def test_the_evidence_of_each_closed_day_matches_the_ground_truth() -> None:
    """A file may also say how each day is known, typed by hand from the same pages."""
    checked = 0
    for name in NAMES:
        calendar = built_calendars()[name.rpartition("_")[0]]
        found = {closure["date"]: closure["evidence"] for closure in calendar["closures"]}
        for day, evidence in truth(name).get("evidence", {}).items():
            assert found[day] == evidence, day
            checked += 1
    assert checked >= 22


def test_every_calendar_has_a_ground_truth() -> None:
    identities = {path.stem for path in (ROOT / "calendars").glob("*.json")}
    assert identities == set(built_calendars())
    assert without_truth(identities, NAMES) == []


def test_a_calendar_without_ground_truth_is_noticed() -> None:
    assert without_truth({"ZZAA"}, ["ZZAA_2026"]) == ["ZZAA_2027"]


# --- the reference itself, on the invented calendar -------------------------------------------


@pytest.fixture
def invented(tmp_path: Path) -> dict[str, Any]:
    root = repo_tree.build(tmp_path / "repo")
    assert build(["--root", str(root)]) == 0
    calendar: dict[str, Any] = built_calendar(root, read(root / COMPLETE)["calendar_id"])
    return calendar


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        ("2050-01-10", (True, False, "published")),  # an ordinary Monday
        ("2050-01-11", (False, False, "published")),  # a published closure
        ("2050-01-15", (True, False, "published")),  # a published opening on a Saturday
        ("2050-01-16", (False, False, "published")),  # a Sunday
        ("2050-02-05", (False, True, "published")),  # a predicted opening on a Saturday
        ("2050-03-14", (False, True, "published")),  # a predicted closure
        ("2050-04-14", (False, False, "rule_derived")),  # a date only the rules give
        ("2050-04-21", (False, True, "rule_derived")),  # a tentative closure
        ("2050-05-09", (True, False, "rule_derived")),  # an early close
        ("2050-06-08", (False, False, "rule_derived")),  # an ad hoc closure
        ("2050-06-09", (True, False, "rule_derived")),  # a delayed open
        ("2050-07-02", (True, True, "predicted")),  # a Saturday, once there is no weekend
    ],
)
def test_reference(invented: dict[str, Any], day: str, expected: tuple[bool, bool, str]) -> None:
    assert ask(invented, day) == expected


def test_reference_raises_out_of_range(invented: dict[str, Any]) -> None:
    for day in ("2049-12-31", "2051-01-01"):
        with pytest.raises(OutOfRange):
            ask(invented, day)


def test_differences_are_found(invented: dict[str, Any]) -> None:
    calendar = {**copy.deepcopy(invented), "weekend": invented["weekend"][:1]}
    last = calendar["verification"]["coverage"]["sources"][-1]
    assert last["evidence"] == "unpublished"
    last["evidence"] = "published"  # Every day must have an answer here.
    closed = [d for d in days("2050-01-01", "2050-12-31")
              if date.fromisoformat(d).weekday() < 5 and not is_business_day(calendar, d)]
    early = [{"date": e["date"], "time": e["early_close_time"], "scope": e["scope"]}
             for e in [*calendar["early_closes"], calendar["ad_hoc_closures"][2]]]
    openings = ["2050-01-15 should be closed"]  # a Saturday, which a ground truth cannot list
    right = {"closed_weekdays": closed, "early_closes": early}
    assert differences(calendar, "2050", right) == openings
    wrong = {"closed_weekdays": [*closed[1:], "2050-01-12"],
             "early_closes": [{**early[0], "time": "15:59"}, *early[1:]]}
    assert differences(calendar, "2050", wrong) == [
        "2050-01-11 should be open",
        "2050-01-12 should be closed",
        *openings,
        f"{early[0]['date']} {early[0]['time']} {early[0]['scope']} is not in the document",
        f"{early[0]['date']} 15:59 {early[0]['scope']} is missing",
    ]

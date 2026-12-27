"""tools/divergence.py, with invented references. No test here imports a library.

One test runs the real comparison with the environment that `make divergence` made, and is skipped
where there is none.
"""

from __future__ import annotations

import shutil
import subprocess
from datetime import date
from pathlib import Path
from typing import Any

import divergence
import pytest
from built_format import BUILT
from divergence import (
    COMPARISONS,
    PAGE,
    PINS,
    REFERENCES,
    RESULT,
    TRIAGE,
    Day,
    Reference,
    compare,
    our_days,
)
from reference import Unpublished, built_calendars, member
from repo_tree import ROOT, read, write

Capture = pytest.CaptureFixture[str]
PINNED = {name: divergence.pins(ROOT)[name] for name in ("quantlib", "holidays")}
OWN_PYTHON = ROOT / ".venv-divergence/bin/python"


def library(*closed: str, years: tuple[int, int] = (1900, 2200)) -> Reference:
    """An invented library that is closed on these days. Each has the name "Day"."""
    return Reference(*years, lambda day: "Day" if day.isoformat() in closed else None)


def closure(day: str, evidence: str = "published", status: str = "closed") -> dict[str, str]:
    return {"date": day, "evidence": evidence, "status": status}


def calendar(first: str = "2050-01-03", last: str = "2050-01-09", **fields: Any) -> dict[str, Any]:
    """One invented week, Monday to Sunday, with nothing closed."""
    return {
        "generation_range": [first, last],
        "weekend": [{"effective_from": first, "weekend_days": [5, 6]}],
        "closures": [], "ad_hoc_closures": [], "early_closes": [],
        "verification": {"coverage": {"sources": [
            {"from": first, "to": last, "evidence": "published"}]}},
        **fields,
    }


def found(data: dict[str, Any], reference: Reference) -> list[tuple[str, str, str]]:
    result = compare(our_days(data), reference)
    return [(item["date"], item["registry"], item["library"]) for item in result["disagreements"]]


def test_a_day_closed_on_one_side_only() -> None:
    ours = calendar(closures=[closure("2050-01-04")])
    assert found(ours, library("2050-01-04")) == []
    assert found(ours, library()) == [("2050-01-04", "closed", "open")]
    assert found(calendar(), library("2050-01-05")) == [("2050-01-05", "open", "closed")]
    (item,) = compare(our_days(calendar()), library("2050-01-05"))["disagreements"]
    assert (item["evidence"], item["library_name"]) == ("published", "Day")


def test_an_early_close_is_an_open_day() -> None:
    ours = calendar(early_closes=[closure("2050-01-04", status="early_close")],
                    ad_hoc_closures=[closure("2050-01-05", status="early_close")])
    assert found(ours, library()) == []
    ours["ad_hoc_closures"] = [closure("2050-01-05")]
    assert found(ours, library()) == [("2050-01-05", "closed", "open")]


def test_a_weekend_other_than_saturday_and_sunday() -> None:
    """2050-01-07 is a Friday. The weekend changes on the second Monday."""
    ours = calendar(last="2050-01-16", weekend=[
        {"effective_from": "2050-01-10", "weekend_days": [6]},
        {"effective_from": "2050-01-03", "weekend_days": [4, 5]},
    ])
    days = [day.date[-2:] for day in our_days(ours)]
    assert days == ["03", "04", "05", "06", "09", "10", "11", "12", "13", "14", "15"]
    assert found(ours, library("2050-01-07", "2050-01-09")) == [("2050-01-09", "open", "closed")]


def test_a_doubtful_day_is_compared_and_shows_its_evidence() -> None:
    ours = calendar(closures=[closure("2050-01-04", "unconfirmed"), closure("2050-01-05", "tentative")],
                    ad_hoc_closures=[closure("2050-01-05", "published")])
    items = compare(our_days(ours), library())["disagreements"]
    assert [item["evidence"] for item in items] == ["unconfirmed", "published"]
    ours["verification"]["coverage"]["sources"][0]["evidence"] = "predicted"
    assert our_days(ours)[0] == Day("2050-01-03", True, "predicted")


def test_a_year_that_the_library_does_not_know_is_counted_and_not_compared() -> None:
    ours = calendar("2049-12-30", "2050-01-04", closures=[closure("2049-12-31"), closure("2050-01-04")])
    result = compare(our_days(ours), library(years=(2050, 2060)))
    assert (result["days_compared"], result["days_not_known"]) == (2, 2)
    assert [item["date"] for item in result["disagreements"]] == ["2050-01-04"]
    assert compare(our_days(ours), library(years=(1990, 2049)))["days_compared"] == 2


def test_an_unpublished_period_is_not_compared() -> None:
    ours = calendar()
    ours["verification"]["coverage"]["sources"] = [
        {"from": "2050-01-03", "to": "2050-01-04", "evidence": "published"},
        {"from": "2050-01-05", "to": "2050-01-09", "evidence": "unpublished"}]
    assert [day.date for day in our_days(ours)] == ["2050-01-03", "2050-01-04"]


@pytest.mark.parametrize("identity", ["USGS", "TN-SGMT", "GB-CHAPS", "US-SIFMA-SETTLEMENT"])
def test_our_days_are_those_of_the_second_engine(identity: str) -> None:
    ours = {day.date: day for day in our_days(built_calendars()[identity])}
    first, last = (date.fromisoformat(d) for d in built_calendars()[identity]["generation_range"])
    for number in range(first.toordinal(), last.toordinal() + 1):
        day = date.fromordinal(number)
        try:
            answer = member(built_calendars()[identity], day.isoformat())
        except Unpublished:
            assert day.isoformat() not in ours
            continue
        if day.weekday() >= 5:
            assert day.isoformat() not in ours
        else:
            assert ours[day.isoformat()][1:] == (answer["open"], answer["evidence"])


# --- the command ----------------------------------------------------------------------------


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    for name in (BUILT, REFERENCES, PINS, RESULT, PAGE, TRIAGE):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / name, root / name)
    return root


def invent_a_verdict(root: Path) -> None:
    """On a day that is open in EUTA, so that a library that never closes agrees."""
    write(root / TRIAGE, {"comment": "Invented.", "verdicts": [{
        "calendar_id": "EUTA", "libraries": ["holidays"], "dates": ["2027-03-25"],
        "verdict": "library_error", "reason": "Invented.", "sources": []}]})


def versions(names: list[str], **other: str) -> dict[str, str]:
    known = {**{name: line.partition("==")[2]
                for line in (ROOT / PINS).read_text("utf-8").splitlines()
                for name in [line.partition("==")[0]]}, **other}
    return {name: known[name.lower()] for name in names}


def nothing(_library: str, _reference: dict[str, Any]) -> Reference:
    """A library that is always open."""
    return library()


def run(root: Path, *options: str, load: divergence.Loader = nothing, **other: str) -> int:
    return divergence.main(["--root", str(root), *options], load,
                           lambda names: versions(names, **other))


def test_the_same_bytes_twice(tree: Path) -> None:
    outputs = []
    for _ in range(2):
        assert run(tree) == 1, "an invented library that never closes"
        outputs.append([(tree / name).read_bytes() for name in (RESULT, PAGE, COMPARISONS)])
    assert outputs[0] == outputs[1]
    data = read(tree / RESULT)
    assert data["libraries"] == {"QuantLib": PINNED["quantlib"], "holidays": PINNED["holidays"]}
    assert "### Without a verdict" in (tree / PAGE).read_text("utf-8")


def test_a_verdict_that_is_no_longer_needed_is_named(tree: Path, capsys: Capture) -> None:
    invent_a_verdict(tree)
    assert run(tree) == 1
    told = capsys.readouterr().err
    assert ("docs/divergence_triage.json: $.verdicts[0]: covers a day that is no disagreement: holidays "
            f"{PINNED['holidays']} agrees with the registry on EUTA, 2027-03-25") in told


def test_a_disagreement_without_a_verdict_is_named(tree: Path, capsys: Capture) -> None:
    write(tree / TRIAGE, {"comment": "None.", "verdicts": []})
    assert run(tree) == 1
    errors = capsys.readouterr().err
    assert ("docs/divergence_triage.json: $.verdicts: has no verdict on EUTA, 2027-03-26: the registry "
            f"says closed (published), and QuantLib {PINNED['quantlib']} says open") in errors


@pytest.mark.parametrize("package", ["quantlib", "holidays", "tzdata"])
def test_another_version_cannot_run(tree: Path, capsys: Capture, package: str) -> None:
    before = (tree / RESULT).read_bytes()
    assert run(tree, **{package: "0.0.1"}) == 2
    assert "and 0.0.1 is installed; run make divergence" in capsys.readouterr().err
    assert (tree / RESULT).read_bytes() == before


def test_the_newest_versions_write_nothing(tree: Path, capsys: Capture) -> None:
    """The date with a verdict agrees in the invented version, and other days do not."""
    invent_a_verdict(tree)
    before = {name: (tree / name).read_bytes() for name in (RESULT, PAGE)}
    assert run(tree, "--newest", quantlib="9.9", holidays="9.9") == 1
    told = capsys.readouterr()
    assert "note: holidays 9.9 agrees with the registry on EUTA, 2027-03-25" in told.out
    assert "and QuantLib 9.9 says open" in told.err
    assert {name: (tree / name).read_bytes() for name in before} == before


def test_a_library_that_is_missing_cannot_run() -> None:
    with pytest.raises(divergence.CannotRun, match="is not installed; run make divergence"):
        divergence.installed(["no-such-package"])
    with pytest.raises(divergence.CannotRun, match="no_such_library: cannot load"):
        divergence.load_reference("no_such_library", {"none": "x"})


UNUSABLE: dict[str, tuple[str, Any]] = {
    "a lock without a version": (PINS, "holidays\n"),
    "a lock without a library": (PINS, "holidays==1\n"),
    "a reference of the other library": (REFERENCES, ("QuantLib", {"financial": "XECB"})),
    "a calendar without one of the libraries": (REFERENCES, ("QuantLib", None)),
    "a verdict without a source field": (TRIAGE, {"comment": "x", "verdicts": [{"verdict": "x"}]}),
    "a triage of another shape": (TRIAGE, []),
}


@pytest.mark.parametrize("name", UNUSABLE)
def test_an_unusable_input_cannot_run(tree: Path, name: str) -> None:
    file, content = UNUSABLE[name]
    if isinstance(content, str):
        (tree / file).write_text(content, encoding="utf-8")
    elif isinstance(content, tuple):
        data = read(tree / file)
        data["calendars"]["EUTA"][content[0]] = content[1]
        if content[1] is None:
            del data["calendars"]["EUTA"][content[0]]
        write(tree / file, data)
    else:
        write(tree / file, content)
    assert run(tree) == 2


def test_a_calendar_that_has_no_reference_and_no_reason_cannot_run(tree: Path, capsys: Capture) -> None:
    data = read(tree / REFERENCES)
    del data["calendars"]["EUTA"]
    write(tree / REFERENCES, data)
    assert run(tree) == 2
    assert "$.calendars: has no EUTA" in capsys.readouterr().err


# --- the environment and the committed result -----------------------------------------------


def test_the_libraries_stay_in_their_own_environment() -> None:
    for name in ("requirements.txt", "requirements-dev.txt", "constraints.txt"):
        assert not any(package in (ROOT / name).read_text("utf-8").lower() for package in PINNED), name
    pinned = divergence.pins(ROOT)
    assert pinned.keys() > PINNED.keys(), "and what they bring"
    assert "\n.venv-divergence/\n" in (ROOT / ".gitignore").read_text("utf-8")


def test_the_page_starts_with_what_is_not_proved() -> None:
    sections = (ROOT / PAGE).read_text("utf-8").split("\n## ")
    assert [part.split("\n")[0] for part in sections[1:]] == [
        "What this comparison cannot prove", "What was compared", "Each disagreement"]
    assert "**Agreement is not proof.**" in sections[1]


@pytest.mark.skipif(not OWN_PYTHON.is_file(), reason="make divergence has not been run here")
def test_the_real_comparison_gives_the_committed_result(tree: Path) -> None:
    for name in (RESULT, PAGE, COMPARISONS):
        (tree / name).unlink(missing_ok=True)
    done = subprocess.run([OWN_PYTHON, ROOT / "tools/divergence.py", "--root", tree],
                          capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr
    for name in (RESULT, PAGE, COMPARISONS):
        assert (tree / name).read_bytes() == (ROOT / name).read_bytes(), name
    assert read(tree / RESULT)["calendars"].keys() == built_calendars().keys()

"""tools/check_divergence.py: a fault for each line of ADR 0010, D58, on a copy of the real files.

The three disagreements of the copy, and their verdicts, are invented. The real ones change when a
feast is settled or when a library is corrected, and these tests must not.
"""

from __future__ import annotations

import ast
import shutil
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from built_format import BUILT
from check_divergence import main
from divergence import COMPARISONS, PAGE, PINS, REFERENCES, RESULT, TRIAGE, outputs, pins
from repo_tree import ROOT, read, write

Capture = pytest.CaptureFixture[str]
Edit = Callable[[Any], object]
HOLIDAYS = pins(ROOT)["holidays"]
SOURCE = {"source_title": "x", "checked_on": "2026-12-27"}
AUTHORITY = {**SOURCE, "source_url": "https://example.org/list"}
WRONG, DOUBT, DIFFERENT = 0, 1, 2  # the places of the verdicts in the triage


def invented() -> tuple[dict[str, list[dict[str, Any]]], list[dict[str, Any]]]:
    """The disagreements, by "calendar library", and one verdict on each."""
    def item(day: str, registry: str, library: str, evidence: str) -> dict[str, Any]:
        return {"date": day, "registry": registry, "library": library, "evidence": evidence,
                "library_name": None}

    def judged(identity: str, libraries: list[str], day: str, verdict: str,
               **more: Any) -> dict[str, Any]:
        return {"calendar_id": identity, "libraries": libraries, "dates": [day], "verdict": verdict,
                "reason": "It says so.", "sources": [AUTHORITY], **more}

    difference = item("2026-04-03", "closed", "open", "published")
    return {
        "EUTA holidays": [item("2027-03-25", "open", "closed", "published")],
        "GBLO holidays": [item("2050-06-20", "open", "closed", "predicted")],
        "US-SIFMA-SETTLEMENT QuantLib": [difference],
        "US-SIFMA-SETTLEMENT holidays": [difference],
    }, [
        judged("EUTA", ["holidays"], "2027-03-25", "library_error"),
        judged("GBLO", ["holidays"], "2050-06-20", "unpublished"),
        judged("US-SIFMA-SETTLEMENT", ["QuantLib", "holidays"], "2026-04-03", "convention_difference",
               two_things=["trading", "settlement"], reason="Trading there, and settlement here."),
    ]


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    for name in (BUILT, REFERENCES, PINS, RESULT, PAGE, TRIAGE, COMPARISONS):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / name, root / name)
    items, verdicts = invented()
    result = read(root / RESULT)
    for identity, calendar in result["calendars"].items():
        for library, comparison in calendar["references"].items():
            comparison["disagreements"] = items.get(f"{identity} {library}", [])
    write(root / RESULT, result)
    write(root / TRIAGE, {"comment": "Invented.", "verdicts": verdicts})
    return root


def edit(root: Path, name: str, change: Edit) -> None:
    data = read(root / name)
    change(data)
    write(root / name, data)


def problems(root: Path, capsys: Capture, regenerate: bool = True) -> list[str]:
    """What the check says. The two pages are written again first, unless they are the subject."""
    if regenerate:
        for name, content in outputs(read(root / RESULT), read(root / REFERENCES),
                                     read(root / TRIAGE)["verdicts"]).items():
            (root / name).write_bytes(content)
    capsys.readouterr()
    code = main(["--root", str(root)])
    lines = capsys.readouterr().err.splitlines()
    assert code == (1 if lines else 0)
    return lines


def built(identity: str, change: Edit) -> tuple[str, Edit]:
    return BUILT, lambda data: change(
        next(c for c in data["calendars"] if c["calendar_id"] == identity))


def verdict(index: int, change: Edit) -> tuple[str, Edit]:
    return TRIAGE, lambda data: change(data["verdicts"][index])


def without_day(day: str) -> Edit:
    return lambda c: c.update(closures=[e for e in c["closures"] if e["date"] != day])


def settled(span: Any) -> None:
    span.update(evidence="published")


FAULTS: dict[str, tuple[tuple[str, Edit], list[str]]] = {
    "a disagreement without a verdict": ((TRIAGE, lambda t: t["verdicts"].pop(DOUBT)), [
        "docs/divergence_triage.json: $.verdicts: has no verdict on GBLO, holidays, 2050-06-20"]),
    "a verdict on one of the two libraries only": (
        verdict(DIFFERENT, lambda v: v.update(libraries=["holidays"])), [
            "docs/divergence_triage.json: $.verdicts: has no verdict on US-SIFMA-SETTLEMENT, QuantLib, "
            "2026-04-03"]),
    "two verdicts": ((TRIAGE, lambda t: t["verdicts"].append(t["verdicts"][DOUBT])), [
        "docs/divergence_triage.json: $.verdicts: has 2 verdicts on GBLO, holidays, 2050-06-20"]),
    "a verdict on a day that is no disagreement": (
        verdict(WRONG, lambda v: v["dates"].append("2027-03-24")), [
            "docs/divergence_triage.json: $.verdicts[0]: covers EUTA, holidays, 2027-03-24, which is "
            "no disagreement"]),
    "a verdict on a library that agrees": (
        verdict(DOUBT, lambda v: v["libraries"].append("QuantLib")), [
            "docs/divergence_triage.json: $.verdicts[1]: covers GBLO, QuantLib, 2050-06-20, which is "
            "no disagreement"]),
    "a verdict without a source": (verdict(WRONG, lambda v: v.update(sources=[])), [
        "docs/divergence_triage.json: $.verdicts[0]: has no source"]),
    "an error of the library, by the library itself": (
        verdict(WRONG, lambda v: v.update(sources=[
            {**SOURCE, "source_url": "https://www.GitHub.com/vacanza/holidays/issues/1"}])), [
            "docs/divergence_triage.json: $.verdicts[0]: is a library_error, and its only source is the "
            "library"]),
    "a difference that names one thing": (
        verdict(DIFFERENT, lambda v: v.update(two_things=["trading", "Trading"])), [
            "docs/divergence_triage.json: $.verdicts[2]: is a convention_difference, and two_things has "
            "not two different things"]),
    "a difference whose reason names one thing": (
        verdict(DIFFERENT, lambda v: v.update(two_things=["trading", "clearing"])), [
            "docs/divergence_triage.json: $.verdicts[2]: is a convention_difference, and its reason does "
            "not name clearing"]),
    "a difference without its two things": (
        verdict(DIFFERENT, lambda v: v.pop("two_things")), [
            "docs/divergence_triage.json: $.verdicts[2]: two_things belongs to a convention_difference, "
            "and to nothing else"]),
    "unpublished, for a day that is not doubtful": (
        verdict(WRONG, lambda v: v.update(verdict="unpublished")), [
            "docs/divergence_triage.json: $.verdicts[0]: is unpublished, and the registry says published "
            "of 2027-03-25"]),
    "an error of ours on file": (verdict(DOUBT, lambda v: v.update(verdict="registry_error")), [
        "docs/divergence_triage.json: $.verdicts[1]: is a registry_error, which is never on file: "
        "correct the date"]),
    "a verdict that is none": (verdict(DOUBT, lambda v: v.update(verdict="fine")), [
        "docs/divergence_triage.json: $.verdicts[1]: fine is not a verdict"]),
    "a closed weekday that is gone": (built("EUTA", without_day("2027-03-26")), [
        "docs/divergence.json: $.calendars.EUTA.closed_weekdays: the number of closed weekdays is no "
        "longer the one that was compared; run make divergence",
        "docs/divergence.json: $.calendars.EUTA.closed_weekdays_sha256: the SHA-256 of the closed "
        "weekdays is no longer the one that was compared; run make divergence"]),
    "a closed weekday that moved": (
        built("EUTA", lambda c: [e.update(date="2027-03-25") for e in c["closures"]
                                 if e["date"] == "2027-03-26"]), [
            "docs/divergence.json: $.calendars.EUTA.closed_weekdays_sha256: the SHA-256 of the closed "
            "weekdays is no longer the one that was compared; run make divergence"]),
    "a longer range": (built("EUTA", lambda c: (
        c["generation_range"].__setitem__(1, "2100-01-04"),
        c["verification"]["coverage"]["sources"][-1].update(to="2100-01-04"))), [
            "docs/divergence.json: $.calendars.EUTA.range: the range is no longer the one that was "
            "compared; run make divergence",
            "docs/divergence.json: $.calendars.EUTA.weekdays: the number of weekdays is no longer the "
            "one that was compared; run make divergence"]),
    "a doubt that is settled": (
        built("GBLO", lambda c: settled(c["verification"]["coverage"]["sources"][-1])), [
            "docs/divergence.json: $.calendars.GBLO.references.holidays: 2050-06-20 is published now, "
            "and was predicted when it was compared; run make divergence",
            "docs/divergence_triage.json: $.verdicts[1]: is unpublished, and the registry says published "
            "of 2050-06-20"]),
    "a version that is not the pinned one": (
        (RESULT, lambda r: r["libraries"].update(holidays="0.1")), [
            "docs/divergence.json: $.libraries.holidays: is 0.1, and constraints-divergence.txt pins "
            f"{HOLIDAYS}; run make divergence"]),
    "a reference that changed": (
        (REFERENCES, lambda r: r["calendars"]["USNY"].update(holidays={"country": "US"})), [
            "docs/divergence.json: $.calendars.USNY.references.holidays: is financial XFED, and "
            "tools/divergence_references.json says country US; run make divergence"]),
    "a comparison that is gone": (
        (RESULT, lambda r: r["calendars"]["USNY"]["references"].pop("QuantLib")), [
            "docs/divergence.json: $.calendars.USNY.references.QuantLib: is None, and "
            "tools/divergence_references.json says UnitedStates(FederalReserve); run make divergence"]),
    "a calendar with neither": ((REFERENCES, lambda r: r["calendars"].pop("USNY")), [
        "tools/divergence_references.json: $.calendars: has no USNY, so it has neither a comparison nor "
        "a reason"]),
    "a calendar that was not compared": ((RESULT, lambda r: r["calendars"].pop("USNY")), [
        "docs/divergence.json: $.calendars: has no USNY; run make divergence"]),
    "a calendar that is gone": ((BUILT, lambda b: b["calendars"].pop(0)), [
        "tools/divergence_references.json: $.calendars.EUTA: is not a calendar",
        "docs/divergence.json: $.calendars.EUTA: is not a calendar"]),
}


@pytest.mark.parametrize("name", FAULTS)
def test_a_fault_for_each_line(tree: Path, capsys: Capture, name: str) -> None:
    (file, change), expected = FAULTS[name]
    edit(tree, file, change)
    assert problems(tree, capsys) == expected


def test_a_source_beside_the_library_is_enough(tree: Path, capsys: Capture) -> None:
    edit(*(tree, *verdict(WRONG, lambda v: v["sources"].append(
        {**SOURCE, "source_url": "https://quantlib.org/"}))))
    assert problems(tree, capsys) == []


@pytest.mark.parametrize("name", [PAGE, COMPARISONS])
def test_a_generated_file_that_was_edited(tree: Path, capsys: Capture, name: str) -> None:
    assert problems(tree, capsys) == []
    text = (tree / name).read_text("utf-8")
    (tree / name).write_text(text.replace("EUTA", "EUTB"), encoding="utf-8")
    assert problems(tree, capsys, regenerate=False) == [
        f"{name}: $: is not what docs/divergence.json gives; run make divergence"]


def test_a_new_lock_asks_for_a_new_comparison(tree: Path, capsys: Capture) -> None:
    text = (tree / PINS).read_text("utf-8")
    (tree / PINS).write_text(text.replace(f"holidays=={HOLIDAYS}", "holidays==9.9"), encoding="utf-8")
    (line,) = problems(tree, capsys)
    assert f"is {HOLIDAYS}, and constraints-divergence.txt pins 9.9; run make divergence" in line


UNUSABLE: dict[str, Callable[[Path], object]] = {
    **{f"no {name}": lambda root, name=name: (root / name).unlink()
       for name in (BUILT, REFERENCES, PINS, RESULT, PAGE, TRIAGE, COMPARISONS)},
    "a result of another shape": lambda root: write(root / RESULT, {"calendars": {}}),
    "a triage of another shape": lambda root: write(root / TRIAGE, {"verdicts": []}),
    "a date that is none": lambda root: edit(
        root, TRIAGE, lambda t: t["verdicts"][0].update(dates=["soon"])),
}


@pytest.mark.parametrize("break_it", UNUSABLE.values(), ids=UNUSABLE)
def test_an_unusable_input_cannot_run(tree: Path, break_it: Callable[[Path], object]) -> None:
    break_it(tree)
    assert main(["--root", str(tree)]) == 2


def test_repository_has_a_verdict_on_every_disagreement() -> None:
    assert main([]) == 0


def test_the_check_needs_the_standard_library_only() -> None:
    """D58. The two tools, and every tool that they import, at the top of the file or below."""
    waiting, seen, outside = ["check_divergence"], set(), set()
    while waiting:
        name = waiting.pop()
        seen.add(name)
        for node in ast.walk(ast.parse((ROOT / f"tools/{name}.py").read_text("utf-8"))):
            if isinstance(node, ast.Import):
                found = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                found = [node.module or ""]
            else:
                continue
            for module in (full.partition(".")[0] for full in found):
                if (ROOT / f"tools/{module}.py").is_file():
                    waiting += [module] if module not in seen else []
                elif module not in sys.stdlib_module_names:
                    outside.add(module)
    assert seen == {"check_divergence", "divergence", "built_format", "common"} and not outside

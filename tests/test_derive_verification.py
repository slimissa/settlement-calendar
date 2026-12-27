"""tools/derive_verification.py, on invented calendars and on the real ones."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import repo_tree
from derive_verification import CLASSES, COMPARISONS, main
from repo_tree import COMPLETE, MINIMAL, ROOT, read, write

DAY = ("--date", "2050-02-01")
FOUR = {"class", "basis", "last_checked", "reference_note"}
QUANT = {"calendar_id": "ZZAA", "library": "Invented", "library_version": "1.2"}


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    """Two calendars, derived on 2050-02-01, with one year of ground truth for the first."""
    root = repo_tree.build(tmp_path / "repo")
    for file in (MINIMAL, COMPLETE):
        write(root / file, read(root / file))
    (root / "tests/ground_truth/ZZAA_2050.json").write_text("{}\n", encoding="utf-8")
    assert run(root, *DAY) == 0
    return root


def run(root: Path, *args: str) -> int:
    return main(["--root", str(root), *args])


def verification(root: Path, file: str = MINIMAL) -> dict[str, Any]:
    found: dict[str, Any] = read(root / file)["verification"]
    return found


def state(root: Path) -> dict[str, bytes]:
    return {file: (root / file).read_bytes() for file in (MINIMAL, COMPLETE)}


def compare(root: Path, *entries: dict[str, str]) -> None:
    write(root / COMPARISONS, {"comment": "None.", "comparisons": list(entries)})


def errors(capsys: pytest.CaptureFixture[str]) -> str:
    return capsys.readouterr().err


TRUTH = ("No reference library is compared. The closed weekdays of 2050 are checked against a ground "
         "truth typed by hand.")
UNREACHABLE = "A fetcher reads the authority's own page, and CI cannot reach it."
COMPARED = "The dates are compared with Invented 1.2. That does not say that they agree."


@pytest.mark.parametrize(
    ("status", "compared", "name", "basis", "note"),
    [
        ("ci_unreachable", True, "ci_unreachable", "ci_network", UNREACHABLE),
        ("ci_unreachable", False, "ci_unreachable", "ci_network", UNREACHABLE),
        ("implemented", True, "reference_compared", "divergence_report", COMPARED),
        ("blocked", True, "reference_compared", "divergence_report", COMPARED),
        ("none", True, "reference_compared", "divergence_report", COMPARED),
        ("implemented", False, "source_verified", "fetcher:implemented",
         "A fetcher compares the dates with the authority's own page. No reference library is compared."),
        ("blocked", False, "single_source", "curated", TRUTH),
        ("none", False, "single_source", "curated", TRUTH),
    ],
)
def test_each_row_of_the_table(
    tree: Path, status: str, compared: bool, name: str, basis: str, note: str
) -> None:
    write(tree / MINIMAL, {**read(tree / MINIMAL), "fetcher_status": status})
    compare(tree, *([QUANT] if compared else []))
    assert run(tree, "--date", "2050-03-01", "--all") == 0
    found = verification(tree)
    assert list(found)[:4] == ["class", "basis", "last_checked", "reference_note"]
    assert {key: found[key] for key in FOUR} == {
        "class": name, "basis": basis, "last_checked": "2050-03-01", "reference_note": note}
    assert run(tree, "--check") == 0


def test_every_state_of_a_fetcher_has_a_row() -> None:
    schema = read(ROOT / "schema.json")["definitions"]
    states = schema["calendar"]["properties"]["fetcher_status"]["enum"]
    assert set(CLASSES) == {(state, compared) for state in states for compared in (True, False)}
    fields = schema["verification"]["properties"]
    assert {pair[0] for pair in CLASSES.values()} == set(fields["class"]["enum"])
    assert {pair[1] for pair in CLASSES.values()} == set(fields["basis"]["enum"])


@pytest.mark.parametrize(
    ("field", "value"),
    [("class", "source_verified"), ("basis", "ci_network"), ("reference_note", "All is well.")],
)
def test_a_class_typed_by_hand_exits_1(
    tree: Path, capsys: pytest.CaptureFixture[str], field: str, value: str
) -> None:
    right = state(tree)
    data = read(tree / MINIMAL)
    data["verification"][field] = value
    write(tree / MINIMAL, data)
    typed = state(tree)
    errors(capsys)
    assert run(tree, "--check") == 1
    assert errors(capsys).startswith(f"{MINIMAL}: $.verification.{field}: must be '")
    assert state(tree) == typed, "--check must not write"
    assert run(tree, *DAY) == 0 and state(tree) == right


def test_the_day_alone_is_not_a_difference(tree: Path) -> None:
    data = read(tree / MINIMAL)
    data["verification"]["last_checked"] = "2050-01-01"
    write(tree / MINIMAL, data)
    assert run(tree, "--check") == 0


def test_a_ground_truth_changes_the_note(tree: Path) -> None:
    truth = tree / "tests/ground_truth"
    for years, said in (((2051,), "2050 and 2051"), ((2052,), "2050, 2051 and 2052")):
        for year in years:
            (truth / f"ZZAA_{year}.json").write_text("{}\n", encoding="utf-8")
        assert run(tree, "--check") == 1
        assert run(tree, *DAY) == 0
        assert f"The closed weekdays of {said} are" in verification(tree)["reference_note"]
    for path in truth.iterdir():
        path.unlink()
    assert run(tree, "--check") == 1
    assert run(tree, *DAY) == 0
    assert verification(tree)["reference_note"] == (
        "No reference library is compared, and there is no ground truth typed by hand.")


def test_two_libraries_are_both_named(tree: Path) -> None:
    compare(tree, QUANT, {**QUANT, "library": "Other", "library_version": "3"})
    assert run(tree, *DAY) == 0
    assert "compared with Invented 1.2 and Other 3." in verification(tree)["reference_note"]


def test_one_change_dates_every_file(tree: Path) -> None:
    """Otherwise the files would have two days (D44, K2)."""
    compare(tree, QUANT)
    assert run(tree, "--date", "2050-03-01") == 0
    assert {verification(tree, file)["last_checked"] for file in (MINIMAL, COMPLETE)} == {"2050-03-01"}


def test_a_second_run_writes_nothing(tree: Path, capsys: pytest.CaptureFixture[str]) -> None:
    before = {file: (tree / file).stat().st_mtime_ns for file in (MINIMAL, COMPLETE)}
    capsys.readouterr()
    assert run(tree, "--date", "2050-03-01") == 0
    assert "OK (nothing changed, so nothing was written)" in capsys.readouterr().out
    assert before == {file: (tree / file).stat().st_mtime_ns for file in before}
    assert run(tree, "--date", "2050-03-01", "--all") == 0
    assert verification(tree)["last_checked"] == "2050-03-01"


@pytest.mark.parametrize(
    "arguments", [(), ("--all",), ("--check", *DAY), ("--check", "--all"), ("--date", "2050-2-1")]
)
def test_no_day_no_writing(tree: Path, arguments: tuple[str, ...]) -> None:
    compare(tree, QUANT)
    before = state(tree)
    with pytest.raises(SystemExit) as stopped:
        run(tree, *arguments)
    assert stopped.value.code == 2 and state(tree) == before


def test_the_work_of_a_person_keeps_its_bytes(tree: Path) -> None:
    """coverage and hours, and every other field, for the real calendars."""
    for path in sorted((ROOT / "calendars").glob("*.json")):
        (tree / "calendars" / path.name).write_bytes(path.read_bytes())
    for path in (ROOT / "tests/ground_truth").iterdir():
        (tree / "tests/ground_truth" / path.name).write_bytes(path.read_bytes())
    compare(tree, *read(ROOT / COMPARISONS)["comparisons"])
    before = {path: path.read_text(encoding="utf-8") for path in (tree / "calendars").iterdir()}
    assert run(tree, "--date", "2050-03-01", "--all") == 0
    for path, old in before.items():
        new = path.read_text(encoding="utf-8")
        changed = [a for a, b in zip(old.splitlines(), new.splitlines(), strict=True) if a != b]
        assert [line.split('"')[1] for line in changed] == ["last_checked"], path.name
        assert old.split('\n    "coverage": ')[1] == new.split('\n    "coverage": ')[1]


def test_a_new_calendar_needs_none_of_the_four(tree: Path) -> None:
    data = read(tree / MINIMAL)
    data["verification"] = {key: value for key, value in data["verification"].items()
                            if key not in FOUR}
    write(tree / MINIMAL, data)
    assert run(tree, "--check") == 1
    assert run(tree, *DAY) == 0
    assert list(verification(tree)) == ["class", "basis", "last_checked", "reference_note",
                                        "coverage", "hours"]


def test_a_file_of_another_layout_is_not_rewritten(
    tree: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tree / MINIMAL).write_text(json.dumps(read(tree / MINIMAL)), encoding="utf-8")
    before = state(tree)
    assert run(tree, *DAY, "--all") == 1
    assert f"{MINIMAL}: $: has not the layout" in errors(capsys)
    assert state(tree) == before


def broken_list(text: str) -> Callable[[Path], object]:
    return lambda root: (root / COMPARISONS).write_text(text, encoding="utf-8")


UNUSABLE: dict[str, Callable[[Path], object]] = {
    "no list": lambda root: (root / COMPARISONS).unlink(),
    "a list that is not JSON": broken_list("{"),
    "a list of another shape": broken_list("[]"),
    "a list without a comment": broken_list('{"comparisons": []}'),
    "a comparison without a version": lambda root: compare(
        root, {"calendar_id": "ZZAA", "library": "Invented"}),
    "an empty version": lambda root: compare(root, {**QUANT, "library_version": " "}),
    "no ground truth folder": lambda root: repo_tree.shutil.rmtree(root / "tests/ground_truth"),
    "no calendars": lambda root: repo_tree.shutil.rmtree(root / "calendars"),
    "a calendar that is not JSON": lambda root: (root / MINIMAL).write_text("{", encoding="utf-8"),
    "a calendar of another shape": lambda root: write(root / MINIMAL, []),
    "an unknown fetcher_status": lambda root: write(
        root / MINIMAL, {**read(root / MINIMAL), "fetcher_status": "asleep"}),
}


@pytest.mark.parametrize("break_it", UNUSABLE.values(), ids=UNUSABLE)
def test_an_unusable_input_cannot_run(tree: Path, break_it: Callable[[Path], object]) -> None:
    break_it(tree)
    assert run(tree, "--check") == 2
    assert run(tree, *DAY, "--all") == 2


def test_a_name_that_is_no_calendar_exits_1(tree: Path, capsys: pytest.CaptureFixture[str]) -> None:
    compare(tree, {**QUANT, "calendar_id": "ZZQQ"})
    (tree / "tests/ground_truth/ZZQQ_2050.json").write_text("{}\n", encoding="utf-8")
    (tree / "tests/ground_truth/notes.txt").write_text("\n", encoding="utf-8")
    before = state(tree)
    for arguments in (("--check",), (*DAY, "--all")):
        errors(capsys)
        assert run(tree, *arguments) == 1
        said = errors(capsys)
        assert f"{COMPARISONS}: $.comparisons[0]: ZZQQ is not a calendar" in said
        assert "tests/ground_truth/ZZQQ_2050.json: $: ZZQQ is not a calendar" in said
        assert "tests/ground_truth/notes.txt: $: is not named <calendar_id>_<year>.json" in said
    assert state(tree) == before


def test_a_library_that_is_there_twice_exits_1(tree: Path) -> None:
    compare(tree, QUANT, {**QUANT, "library_version": "1.3"})
    assert run(tree, "--check") == 1


def test_repository_is_derived() -> None:
    assert main(["--check"]) == 0
    compared = read(ROOT / COMPARISONS)["comparisons"]
    assert {entry["calendar_id"] for entry in compared} == {
        path.stem for path in (ROOT / "calendars").glob("*.json")}

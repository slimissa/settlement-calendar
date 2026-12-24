"""tools/build.py: deterministic output, drift detection and exit codes."""

from __future__ import annotations

import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import repo_tree
from build import OUTPUT, assemble, main
from common import Report
from repo_tree import COMPLETE, FIXTURES, MINIMAL, read, write

Edit = Callable[[Any], Any]
ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    return repo_tree.build(tmp_path / "repo")


def run(root: Path, *args: str) -> int:
    return main(["--root", str(root), *args])


def test_build_then_check(tree: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(tree, "--check") == 1
    assert f"{OUTPUT}: $: differs from calendars/" in capsys.readouterr().err
    assert run(tree) == 0
    built = (tree / OUTPUT).read_bytes()
    assert run(tree, "--check") == 0
    assert (tree / OUTPUT).read_bytes() == built, "--check must not write"
    data = json.loads(built)
    assert [c["calendar_id"] for c in data["calendars"]] == ["ZZ-INVENTED-SYSTEM", "ZZAA"]
    without_rules = data["calendars"][1]
    assert without_rules == read(tree / MINIMAL)
    assert data["meta"]["version"] == "0.0.0"
    assert built.endswith(b"}\n") and b"\r" not in built


GENERATED = {
    "closures": ["2050-04-07", "2050-04-14"],
    "early_closes": ["2050-05-09", "2050-06-24"],
}


def test_rules_fill_the_rule_derived_span_only(tree: Path) -> None:
    """complete.json has a published, a rule_derived, a predicted and an unpublished span."""
    assert run(tree) == 0
    built = read(tree / OUTPUT)["calendars"][0]
    typed = read(tree / COMPLETE)
    for field, days in GENERATED.items():
        added = [entry for entry in built[field] if entry not in typed[field]]
        assert [entry["date"] for entry in added] == days
        assert all(entry in built[field] for entry in typed[field])
        assert [e["date"] for e in built[field]] == sorted(e["date"] for e in built[field])
        for entry in added:
            assert entry["evidence"] == "rule_derived" and entry["predicted"] is True
            assert entry["source_url"] == "https://example.org/rules"
    assert {k: v for k, v in built.items() if k not in GENERATED} == {
        k: v for k, v in typed.items() if k not in GENERATED
    }
    early = built["early_closes"][0]
    assert (early["early_close_time"], early["scope"]) == ("13:00", "trading")


def drop(field: str, index: int) -> Edit:
    return lambda d: d[field].pop(index)


def typed_twice(data: Any) -> None:
    data["closures"][3]["date"] = "2050-04-14"


def new_rule(data: Any, kind: str, **fields: Any) -> dict[str, Any]:
    old = next(rule for rule in data["rules"] if rule["rule"] == kind)
    data["rules"].append({**old, "name": "Invented rule", **fields})
    return data["rules"][-1]


def published_early_close(data: Any, **fields: Any) -> None:
    """A rule and a listed early close in the published span, on 2050-02-28."""
    new_rule(data, "last_weekday", month=2, weekday="monday")
    data["early_closes"].insert(0, {**data["early_closes"][0], "date": "2050-02-28",
                                    "early_close_time": "12:00", **fields})


# (what is wrong, change, the lines expected on stderr after the file name)
DISAGREE: list[tuple[str, Edit, list[str]]] = [
    ("a rule's date is not listed", drop("closures", 0),
     ["$.rules[0]: gives 2050-01-11, Invented fixed_date, which closures does not list in a "
      "published span"]),
    ("a listed closure has no rule", drop("rules", 0),
     ["$.closures[0]: 2050-01-11, Invented day A, is a date no rule gives"]),
    ("a listed closure moved", lambda d: d["closures"][0].update(date="2050-01-12"),
     ["$.rules[0]: gives 2050-01-11, Invented fixed_date, which closures does not list in a "
      "published span",
      "$.closures[0]: 2050-01-12, Invented day A, is a date no rule gives"]),
    ("a date is typed in a rule_derived span", typed_twice,
     ["$.closures[3]: 2050-04-14 is typed, but $.rules[3] gives it in a rule_derived span"]),
    ("two rules give one date", lambda d: new_rule(d, "fixed_date", month=4, day=14),
     ["$.rules[7]: gives 2050-04-14, as does $.rules[3]"]),
    ("another early close time", lambda d: published_early_close(d, early_close_time="11:00"),
     ["$.early_closes[0].early_close_time: is 11:00, but $.rules[7] gives 12:00"]),
    ("another scope", lambda d: published_early_close(d, scope="trading"),
     ["$.rules[7]: gives 2050-02-28 settlement, Invented rule, which early_closes does not list "
      "in a published span",
      "$.early_closes[0]: 2050-02-28 trading, Invented half day, is a date no rule gives"]),
]


@pytest.mark.parametrize(("change", "expected"), [d[1:] for d in DISAGREE],
                         ids=[d[0] for d in DISAGREE])
def test_rules_and_dates_that_disagree(
    tree: Path, capsys: pytest.CaptureFixture[str], change: Edit, expected: list[str]
) -> None:
    before = (tree / OUTPUT).read_bytes()
    data = read(tree / COMPLETE)
    change(data)
    write(tree / COMPLETE, data)
    assert run(tree) == 1
    assert capsys.readouterr().err.splitlines() == [f"{COMPLETE}: {line}" for line in expected]
    assert (tree / OUTPUT).read_bytes() == before


AGREE: list[tuple[str, Edit]] = [
    ("a listed early close on its rule", published_early_close),
    ("a doubtful date beside the rules", lambda d: d["closures"][3].update(date="2050-04-20")),
    ("a rule that ended", lambda d: new_rule(d, "fixed_date", day=12, effective_to="2050-01-11")),
    ("a rule in an unpublished span", lambda d: new_rule(d, "fixed_date", month=10)),
    ("no rule at all", lambda d: d["rules"].clear()),
]


@pytest.mark.parametrize("change", [a[1] for a in AGREE], ids=[a[0] for a in AGREE])
def test_rules_and_dates_that_agree(
    tree: Path, capsys: pytest.CaptureFixture[str], change: Edit
) -> None:
    data = read(tree / COMPLETE)
    change(data)
    write(tree / COMPLETE, data)
    assert run(tree) == 0, capsys.readouterr().err


def test_shuffled_entries_give_the_same_dates(tree: Path) -> None:
    run(tree)
    first = read(tree / OUTPUT)["calendars"][0]
    data = read(tree / COMPLETE)
    data["closures"].reverse()
    data["rules"].reverse()
    write(tree / COMPLETE, data)
    assert run(tree) == 0
    second = read(tree / OUTPUT)["calendars"][0]
    for field in GENERATED:
        assert second[field] == first[field]


def test_a_calendar_with_rules_and_no_coverage_cannot_run(tree: Path) -> None:
    for change in (lambda d: d.pop("verification"), lambda d: d["rules"][0].update(day=32)):
        data = read(tree / MINIMAL)
        data["rules"] = read(tree / COMPLETE)["rules"]
        change(data)
        write(tree / MINIMAL, data)
        assert run(tree) == 2
        shutil.copy(FIXTURES / "minimal.json", tree / MINIMAL)


def test_input_order_does_not_change_the_bytes() -> None:
    calendars = [(f"calendars/{i}.json", {"calendar_id": i, "z": 1, "a": 2}) for i in "CADB"]
    report = Report("build")
    first = assemble({"version": "0.0.0"}, calendars, report)
    second = assemble({"version": "0.0.0"}, reversed(calendars), report)
    assert first == second and report.problems == []
    assert [c["calendar_id"] for c in json.loads(first)["calendars"]] == list("ABCD")


def test_folder_order_does_not_change_the_bytes(
    tree: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run(tree)
    first = (tree / OUTPUT).read_bytes()
    listing = Path.glob
    monkeypatch.setattr(Path, "glob", lambda self, p: reversed(sorted(listing(self, p))))
    run(tree)
    assert (tree / OUTPUT).read_bytes() == first


def test_check_writes_nothing_on_drift(tree: Path) -> None:
    before = (tree / OUTPUT).read_bytes()
    assert run(tree, "--check") == 1
    assert (tree / OUTPUT).read_bytes() == before


def test_changed_layout_is_drift(tree: Path) -> None:
    run(tree)
    (tree / OUTPUT).write_bytes((tree / OUTPUT).read_bytes() + b"\n")
    assert run(tree, "--check") == 1


def test_no_calendar(tree: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tree / COMPLETE).unlink()
    (tree / MINIMAL).unlink()
    assert run(tree) == 0
    assert capsys.readouterr().out == "build: OK (0 calendars)\n"
    assert read(tree / OUTPUT)["calendars"] == []


def test_duplicate_or_missing_id_writes_nothing(
    tree: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    before = (tree / OUTPUT).read_bytes()
    write(tree / "calendars/ZZBB.json", read(tree / MINIMAL))
    write(tree / "calendars/ZZCC.json", {})
    assert run(tree) == 1
    assert capsys.readouterr().err.splitlines() == [
        "calendars/ZZBB.json: $.calendar_id: ZZAA is already in calendars/ZZAA.json",
        "calendars/ZZCC.json: $.calendar_id: is missing or not a string",
    ]
    assert (tree / OUTPUT).read_bytes() == before


@pytest.mark.parametrize("name", [OUTPUT, "VERSION", "tools/registry_meta.json"])
def test_missing_file_cannot_run(tree: Path, name: str) -> None:
    run(tree)
    (tree / name).unlink()
    assert run(tree, "--check") == 2


def test_missing_folder_cannot_run(tmp_path: Path) -> None:
    assert run(tmp_path) == 2


def test_bad_json_cannot_run_and_a_float_is_a_problem(tree: Path) -> None:
    (tree / MINIMAL).write_text('{"calendar_id": 1.5}', encoding="utf-8")
    assert run(tree) == 1
    (tree / MINIMAL).write_text("{", encoding="utf-8")
    assert run(tree) == 2


def test_version_belongs_to_the_version_file(tree: Path) -> None:
    write(tree / "tools/registry_meta.json", {"version": "1.0.0"})
    assert run(tree) == 2


def test_repository_is_up_to_date() -> None:
    assert main(["--check"]) == 0

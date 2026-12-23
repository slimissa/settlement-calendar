"""tools/build.py: deterministic output, drift detection and exit codes."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import repo_tree
from build import OUTPUT, assemble, main
from common import Report
from repo_tree import COMPLETE, MINIMAL, read, write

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
    assert data["calendars"][0] == read(tree / COMPLETE)
    assert data["meta"]["version"] == "0.0.0"
    assert built.endswith(b"}\n") and b"\r" not in built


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

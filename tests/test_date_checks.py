"""The checks that depend on the date of today, on each side of their dates."""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import check_expiring_sources
import check_recheck_dates
import check_stale_verifications
import pytest
import repo_tree
from repo_tree import COMPLETE, MINIMAL, read, write

Main = Callable[[list[str]], int]
ALL = [check_recheck_dates.main, check_expiring_sources.main, check_stale_verifications.main]


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    """One calendar, with every recheck_date on 2050-02-01 and one document, to 2050-12-31."""
    root = repo_tree.build(tmp_path / "repo")
    (root / COMPLETE).unlink()
    data = read(root / MINIMAL)
    span(data)["recheck_date"] = "2050-02-01"
    write(root / MINIMAL, data)
    return root


def span(data: Any) -> Any:
    return data["verification"]["coverage"]["sources"][0]


def run(main: Main, root: Path, today: str) -> int:
    return main(["--root", str(root), "--today", today])


@pytest.mark.parametrize(
    ("main", "today", "code", "warns"),
    [
        (check_recheck_dates.main, "2050-01-17", 0, False),
        (check_recheck_dates.main, "2050-01-18", 0, True),
        (check_recheck_dates.main, "2050-01-31", 0, True),
        (check_recheck_dates.main, "2050-02-01", 0, True),
        (check_recheck_dates.main, "2050-02-02", 1, False),
        (check_expiring_sources.main, "2050-10-31", 0, False),
        (check_expiring_sources.main, "2050-11-01", 0, True),
        (check_expiring_sources.main, "2050-12-30", 0, True),
        (check_expiring_sources.main, "2050-12-31", 0, True),
        (check_expiring_sources.main, "2051-01-01", 1, False),
        # Read on 2050-01-02. For this check the document speaks up to 2060.
        (check_stale_verifications.main, "2051-05-05", 0, False),
        (check_stale_verifications.main, "2051-05-06", 0, True),
        (check_stale_verifications.main, "2051-07-05", 0, True),
        (check_stale_verifications.main, "2051-07-06", 1, False),
    ],
)
def test_before_on_and_after_the_day(
    tree: Path, capsys: pytest.CaptureFixture[str], main: Main, today: str, code: int, warns: bool
) -> None:
    if main is check_stale_verifications.main:
        data = read(tree / MINIMAL)
        span(data)["documents"][0]["covers_to"] = "2060-12-31"
        write(tree / MINIMAL, data)
    assert run(main, tree, today) == code
    assert ("warning: " in capsys.readouterr().out) is warns


def test_recheck_dates_are_found_at_any_depth(
    tree: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tree / MINIMAL).unlink()
    repo_tree.shutil.copy(repo_tree.FIXTURES / "complete.json", tree / COMPLETE)
    assert run(check_recheck_dates.main, tree, "2050-02-02") == 1
    err = capsys.readouterr().err.splitlines()
    text = (tree / COMPLETE).read_text(encoding="utf-8")
    assert len(err) == text.count('"recheck_date": "')
    assert (
        f"{COMPLETE}: $.verification.coverage.sources[0].recheck_date: "
        "was 2050-02-01, and today is 2050-02-02"
    ) in err
    assert any(f"{COMPLETE}: $.closures[1].recheck_date: " in line for line in err)


def test_the_latest_document_decides(tree: Path) -> None:
    data = read(tree / MINIMAL)
    older = {**span(data)["documents"][0], "covers_to": "2050-06-30"}
    span(data)["documents"].append(older)
    write(tree / MINIMAL, data)
    assert run(check_expiring_sources.main, tree, "2050-08-01") == 0


def test_a_calendar_without_a_document_fails(
    tree: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = read(tree / MINIMAL)
    span(data).update(documents=[], evidence="unpublished")
    write(tree / MINIMAL, data)
    assert run(check_expiring_sources.main, tree, "2050-01-01") == 1
    assert "cites no document at all" in capsys.readouterr().err


@pytest.mark.parametrize("main", ALL)
def test_unreadable_calendar_cannot_run(tree: Path, main: Main) -> None:
    (tree / MINIMAL).write_text("{", encoding="utf-8")
    assert run(main, tree, "2050-01-01") == 2


@pytest.mark.parametrize("main", ALL)
def test_missing_folder_cannot_run(tmp_path: Path, main: Main) -> None:
    assert run(main, tmp_path, "2050-01-01") == 2


def test_a_value_that_is_not_a_date_cannot_run(tree: Path) -> None:
    data = read(tree / MINIMAL)
    span(data)["recheck_date"] = "soon"
    span(data)["documents"][0]["covers_to"] = "later"
    write(tree / MINIMAL, data)
    for main in ALL:
        assert run(main, tree, "2050-01-01") == 2


def test_wrong_shape_cannot_run(tree: Path) -> None:
    write(tree / MINIMAL, {})
    assert run(check_expiring_sources.main, tree, "2050-01-01") == 2
    assert run(check_stale_verifications.main, tree, "2050-01-01") == 2


@pytest.mark.parametrize("main", ALL)
def test_no_calendar(tree: Path, capsys: pytest.CaptureFixture[str], main: Main) -> None:
    (tree / MINIMAL).unlink()
    assert run(main, tree, "2050-01-01") == 0
    assert re.search(r"OK \(0 (calendars|documents)", capsys.readouterr().out)


@pytest.mark.parametrize("main", ALL)
def test_repository_passes_on_the_day_of_the_session(main: Main) -> None:
    assert main(["--today", "2026-12-23"]) == 0


# --- check_stale_verifications.py -----------------------------------------------------------


def test_a_document_of_the_past_is_not_read_again(tree: Path) -> None:
    """Its covers_to is 2050-12-31, and it was read on 2050-01-02."""
    assert run(check_stale_verifications.main, tree, "2051-12-31") == 0
    data = read(tree / MINIMAL)
    span(data)["documents"][0]["checked_on"] = "2049-06-29"  # 550 days before its last day
    write(tree / MINIMAL, data)
    assert run(check_stale_verifications.main, tree, "2050-12-31") == 1
    assert run(check_stale_verifications.main, tree, "2051-01-01") == 0


def test_a_document_of_several_calendars_is_named_once(
    tree: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = read(tree / MINIMAL)
    document = span(data)["documents"][0]
    document["covers_to"] = "2060-12-31"
    data["verification"]["coverage"]["sources"].append(span(data))  # two spans that cite it
    write(tree / MINIMAL, data)
    write(tree / "calendars/ZZBB.json", {**data, "calendar_id": "ZZBB"})
    later = {**document, "checked_on": "2051-01-01"}  # K7 refuses two days; the older one counts.
    write(tree / "calendars/ZZBC.json", {"calendar_id": "ZZBC", "verification": {
        "coverage": {"sources": [{"documents": [later]}]}}})
    past = {**document, "covers_to": "2050-12-31"}
    write(tree / "calendars/ZZCC.json", {"calendar_id": "ZZCC", "verification": {
        "coverage": {"sources": [{"documents": [past]}]}}})
    assert run(check_stale_verifications.main, tree, "2051-07-06") == 1
    out, err = capsys.readouterr()
    assert err.splitlines() == [
        f"calendars: {document['source_url']}: was last read on 2050-01-02, 550 days ago, for ZZAA, "
        "ZZBB, ZZBC; at most 549 are allowed. See docs/VERIFICATION_CONTRACT.md"]
    assert out == "check_stale_verifications: FAILED (1 problem(s))\n"

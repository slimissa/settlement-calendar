"""The reference checks: each calendar's codes against the vendored code lists."""

from __future__ import annotations

import shutil
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import check_business_centers
import check_country_codes
import check_currency_codes
import check_mic_codes
import pytest
import repo_tree
from repo_tree import COMPLETE, MINIMAL, read, write


@dataclass(frozen=True)
class Check:
    main: Callable[[list[str]], int]
    snapshot: str
    set_code: Callable[[Any, Any], None]
    where: str


def set_mic(calendar: Any, code: Any) -> None:
    calendar["authority"]["mic"] = code


CHECKS = {
    "currency": Check(
        check_currency_codes.main,
        check_currency_codes.SNAPSHOT,
        lambda calendar, code: calendar.update(currencies=[] if code is None else [code]),
        "$.currencies[0]",
    ),
    "country": Check(
        check_country_codes.main,
        check_country_codes.SNAPSHOT,
        lambda calendar, code: calendar.update(country_code=code),
        "$.country_code",
    ),
    "business_center": Check(
        check_business_centers.main,
        check_business_centers.SNAPSHOT,
        lambda calendar, code: calendar.update(fpml_business_center=code),
        "$.fpml_business_center",
    ),
    "mic": Check(check_mic_codes.main, check_mic_codes.SNAPSHOT, set_mic, "$.authority.mic"),
}


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    return repo_tree.build(tmp_path / "repo")


@pytest.fixture(params=CHECKS)
def check(request: pytest.FixtureRequest) -> Check:
    return CHECKS[request.param]


def run(check: Check, root: Path) -> int:
    return check.main(["--root", str(root)])


def test_valid_tree_passes(tree: Path, check: Check) -> None:
    assert run(check, tree) == 0


def test_repository_passes(check: Check) -> None:
    assert check.main([]) == 0


@pytest.mark.parametrize(
    ("name", "code", "message"),
    [
        ("currency", "QCC", "QCC is withdrawn, not active"),
        ("currency", "QZZ", "QZZ is not in tools/iso4217_snapshot.json"),
        ("country", "ZW", "ZW is withdrawn, not officially-assigned"),
        ("country", "ZY", "ZY is not in tools/iso3166_snapshot.json"),
        ("country", "EU", "EU is exceptionally-reserved, not officially-assigned"),
        ("business_center", "ZZCC", "ZZCC is not in tools/fpml/business_center.json"),
        ("mic", "QQCC", "QQCC is EXPIRED, not live"),
        ("mic", "QQZZ", "QQZZ is not in tools/iso10383_snapshot.json"),
    ],
)
def test_bad_code_exits_1(
    tree: Path, capsys: pytest.CaptureFixture[str], name: str, code: str, message: str
) -> None:
    check = CHECKS[name]
    calendar = read(tree / COMPLETE)
    check.set_code(calendar, code)
    write(tree / COMPLETE, calendar)
    assert run(check, tree) == 1
    assert capsys.readouterr().err == f"{COMPLETE}: {check.where}: {message}\n"


@pytest.mark.parametrize(
    ("code", "why"),
    [
        ("XXX", "is active with the classification no_currency, not circulating"),
        ("XTS", "is active with the classification testing, not circulating"),
        ("XAU", "is active with the classification precious_metal, not circulating"),
        ("CHE", "is active with the classification fund, not circulating"),
        ("DEM", "is withdrawn, not active"),
    ],
)
def test_a_code_of_the_real_snapshot_that_no_system_settles(
    tree: Path, capsys: pytest.CaptureFixture[str], code: str, why: str
) -> None:
    """D62. The snapshot is the real one, so each new pin of iso4217 tries these codes again."""
    shutil.copy(repo_tree.ROOT / check_currency_codes.SNAPSHOT, tree / check_currency_codes.SNAPSHOT)
    for name, currency in ((COMPLETE, code), (MINIMAL, "TND")):
        write(tree / name, {**read(tree / name), "currencies": [currency]})
    assert check_currency_codes.main(["--root", str(tree)]) == 1
    assert capsys.readouterr().err == f"{COMPLETE}: $.currencies[0]: {code} {why}\n"


def test_every_currency_of_the_calendars_circulates() -> None:
    entries = read(repo_tree.ROOT / check_currency_codes.SNAPSHOT)["codes"]
    kinds = {entry["code"]: (entry["status"], entry["classification"]) for entry in entries}
    files = (repo_tree.ROOT / "calendars").glob("*.json")
    settled = {code for file in files for code in read(file)["currencies"]}
    assert settled >= {"EUR", "GBP", "JPY", "TND", "USD"}
    assert {kinds[code] for code in settled} == {("active", "circulating")}


def test_one_active_entry_that_circulates_is_enough(tree: Path) -> None:
    snapshot = tree / check_currency_codes.SNAPSHOT
    data = read(snapshot)
    data["codes"].append({"code": "QAA", "status": "withdrawn", "classification": None})
    write(snapshot, data)
    assert check_currency_codes.main(["--root", str(tree)]) == 0


def test_a_currency_snapshot_without_classifications_exits_2(tree: Path) -> None:
    write(tree / check_currency_codes.SNAPSHOT, {"codes": [{"code": "QAA", "status": "active"}]})
    assert check_currency_codes.main(["--root", str(tree)]) == 2


@pytest.mark.parametrize(("name", "code"), [("currency", None), ("country", None), ("mic", None),
                                            ("mic", "QQBB"), ("business_center", None),
                                            ("business_center", "ZZBB")])
def test_null_updated_and_known_codes_are_accepted(tree: Path, name: str, code: str | None) -> None:
    calendar = read(tree / COMPLETE)
    CHECKS[name].set_code(calendar, code)
    write(tree / COMPLETE, calendar)
    assert run(CHECKS[name], tree) == 0


def test_a_code_assigned_again_is_officially_assigned(tree: Path) -> None:
    snapshot = tree / check_country_codes.SNAPSHOT
    data = read(snapshot)
    data["codes"].append({"alpha_2": "ZZ", "status": "withdrawn"})
    write(snapshot, data)
    assert check_country_codes.main(["--root", str(tree)]) == 0


@pytest.mark.parametrize("status", ["officially-assigned", None])
def test_reserved_scope_is_checked_without_any_calendar(
    tree: Path, capsys: pytest.CaptureFixture[str], status: str | None
) -> None:
    (tree / COMPLETE).unlink()
    (tree / MINIMAL).unlink()
    statuses = {"ZZ": "officially-assigned"} | ({"EU": status} if status else {})
    repo_tree.snapshot(tree, "iso3166", "alpha_2", statuses)
    assert check_country_codes.main(["--root", str(tree)]) == 1
    expected = f"EU is {status or 'absent'}, not exceptionally-reserved: ISO 3166 reserves EU"
    assert expected in capsys.readouterr().err


def test_codes_that_adr_0001_gives_to_calendars_are_in_the_scheme() -> None:
    codes = read(repo_tree.ROOT / check_business_centers.SNAPSHOT)["codes"]
    assert {"EUTA", "NYFD", "USGS", "GBLO", "JPTO"} <= set(codes)


@pytest.mark.parametrize("content", [None, "{", "{}", '{"codes": []}'])
def test_unusable_snapshot_exits_2(tree: Path, check: Check, content: str | None) -> None:
    path = tree / check.snapshot
    if content is None:
        path.unlink()
    else:
        path.write_text(content, encoding="utf-8")
    assert run(check, tree) == 2


@pytest.mark.parametrize("name", ["currency", "country", "mic"])
def test_snapshot_entry_without_a_code_exits_2(tree: Path, name: str) -> None:
    write(tree / CHECKS[name].snapshot, {"codes": [{}]})
    assert run(CHECKS[name], tree) == 2


@pytest.mark.parametrize("content", ["{", "[]", "{}"])
def test_unreadable_calendar_exits_2(tree: Path, check: Check, content: str) -> None:
    (tree / MINIMAL).write_text(content, encoding="utf-8")
    assert run(check, tree) == 2


def test_missing_folder_exits_2(tree: Path, check: Check) -> None:
    for name in (COMPLETE, MINIMAL):
        (tree / name).unlink()
    (tree / "calendars").rmdir()
    assert run(check, tree) == 2

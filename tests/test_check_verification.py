"""tools/check_verification.py: a fault for each rule K1 to K8, on a copy of the real data."""

from __future__ import annotations

import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import check_verification
import derive_verification
import pytest
from built_format import BUILT
from check_verification import COMPARISONS, main
from repo_tree import ROOT, read, write

TODAY = "2026-12-26"
Edit = Callable[[Any], object]
Capture = pytest.CaptureFixture[str]


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    for name in ("calendars", "tests/ground_truth"):
        shutil.copytree(ROOT / name, root / name)
    (root / "tools").mkdir()
    for name in (BUILT, COMPARISONS):
        shutil.copy(ROOT / name, root / name)
    return root


def run(root: Path, today: str = TODAY) -> int:
    return main(["--root", str(root), "--today", today])


def edit(root: Path, identity: str, change: Edit) -> None:
    file = root / f"calendars/{identity}.json"
    data = read(file)
    change(data)
    write(file, data)


def edit_built(root: Path, identity: str, change: Edit) -> None:
    data = read(root / BUILT)
    (calendar,) = [c for c in data["calendars"] if c["calendar_id"] == identity]
    change(calendar)
    write(root / BUILT, data)


def spans(data: Any) -> Any:
    return data["verification"]["coverage"]["sources"]


def entry(data: Any, day: str, field: str = "closures") -> Any:
    (found,) = [e for e in data[field] if e["date"] == day]
    return found


def problems(root: Path, capsys: Capture, today: str = TODAY) -> list[str]:
    capsys.readouterr()
    code = run(root, today)
    lines = capsys.readouterr().err.splitlines()
    assert code == (1 if lines else 0)
    return lines


def documents(data: Any, number: int, keep: Callable[[Any], bool]) -> None:
    span = spans(data)[number]
    span["documents"] = [document for document in span["documents"] if keep(document)]


def without(url: str) -> Callable[[Any], bool]:
    return lambda document: url not in document["source_url"]


def remove_everywhere(url: str) -> Edit:
    return lambda c: [documents(c, n, without(url)) for n in range(len(spans(c)))]


COVERAGE = "$.verification.coverage.sources"
FAULTS: dict[str, tuple[str, Edit, list[str]]] = {
    "K1, class": ("EUTA", lambda c: c["verification"].update({"class": "source_verified"}), [
        "calendars/EUTA.json: $.verification.class: K1: is source_verified, and the table of ADR 0008 "
        "says single_source"]),
    "K1, basis": ("EUTA", lambda c: c["verification"].update(basis="ci_network"), [
        "calendars/EUTA.json: $.verification.basis: K1: is ci_network, and the table of ADR 0008 says "
        "curated"]),
    "K1, a fetcher that the class ignores": ("EUTA", lambda c: c.update(fetcher_status="implemented"), [
        "calendars/EUTA.json: $.verification.class: K1: is single_source, and the table of ADR 0008 "
        "says source_verified",
        "calendars/EUTA.json: $.verification.basis: K1: is curated, and the table of ADR 0008 says "
        "fetcher:implemented"]),
    "K2, two days": ("NYFD", lambda c: c["verification"].update(last_checked="2026-12-25"), [
        "calendars: $.verification.last_checked: K2: is not one day: 2026-12-25 in 1 file(s), such as "
        "calendars/NYFD.json; 2026-12-26 in 10 file(s), such as calendars/EUTA.json; run python3 "
        "tools/derive_verification.py --all --date <today>"]),
    "K3, the weekend": ("JPTO", remove_everywhere("outline/holi.htm"), [
        "calendars/JPTO.json: $.weekend[0]: K3: cites https://www.boj.or.jp/en/about/outline/holi.htm, "
        "which no span of the coverage lists"]),
    "K3, the rules": ("US-FEDWIRE-FUNDS", remove_everywhere("chapter-6"), [
        "calendars/US-FEDWIRE-FUNDS.json: $.rules[0]: K3: and 10 more entries cite "
        "https://www.federalreserve.gov/aboutthefed/chapter-6-reporting-requirements.htm, which no "
        "span of the coverage lists"]),
    "K4, a document of another span": (
        "NYFD", lambda c: entry(c, "2025-01-01").update(
            source_url="https://www.federalreserve.gov/aboutthefed/k8.htm",
            source_title="K.8 - Holidays Observed by the Federal Reserve System 2026-2030",
            checked_on="2026-12-23"), [
            "calendars/NYFD.json: $.closures[0]: K4: 2025-01-01 is published and cites "
            "https://www.federalreserve.gov/aboutthefed/k8.htm, which its span, sources[0], does not "
            "list"]),
    "K4, a document that ends before the date": (
        "USGS", lambda c: [d.update(covers_to="2028-12-24") for s in spans(c) for d in s["documents"]
                           if d["source_url"].endswith("/holiday-schedule")], [
            "calendars/USGS.json: $.closures[{last}]: K4: 2028-12-25 is published and cites "
            "https://www.sifma.org/resources/guides-playbooks/holiday-schedule, which speaks only up "
            "to 2028-12-24"]),
    "K5": ("EUTA", lambda c: [documents(c, 1, without("pr001214_4")), spans(c)[1]["documents"][0].update(
        covers_to="2028-12-30")], [
            f"calendars/EUTA.json: {COVERAGE}[1]: K5: is published up to 2028-12-31, and its documents "
            "speak up to 2028-12-30"]),
    "K6, a day too many": ("US-SIFMA-SETTLEMENT", lambda c: spans(c)[1]["unconfirmed"].append(
        "2028-05-29"), [
            f"calendars/US-SIFMA-SETTLEMENT.json: {COVERAGE}[1].unconfirmed: K6: has 2028-05-29, and no "
            "entry of that day is unconfirmed"]),
    "K6, a day too few": ("US-SIFMA-SETTLEMENT", lambda c: spans(c)[1]["unconfirmed"].remove(
        "2026-07-03"), [
            f"calendars/US-SIFMA-SETTLEMENT.json: {COVERAGE}[1].unconfirmed: K6: has not 2026-07-03, "
            "whose entry is unconfirmed"]),
    "K7, two titles": ("GBLO", lambda c: c["weekend"][0].update(source_title="CHAPS page"), [
        "calendars/GBLO.json: $.weekend[0].source_title: K7: is 'CHAPS page' for "
        "https://www.bankofengland.co.uk/payments/chaps, and 'CHAPS' in calendars/GB-CHAPS.json: "
        "$.weekend[0]"]),
    "K7, two days": ("GBLO", lambda c: c["weekend"][0].update(checked_on="2026-12-23"), [
        "calendars/GBLO.json: $.weekend[0].checked_on: K7: is '2026-12-23' for "
        "https://www.bankofengland.co.uk/payments/chaps, and '2026-12-24' in calendars/GB-CHAPS.json: "
        "$.weekend[0]"]),
    "K8, a span": ("EUTA", lambda c: spans(c)[1].update(recheck_date="2028-06-25"), [
        f"calendars/EUTA.json: {COVERAGE}[1].recheck_date: K8: is 2028-06-25, 550 days after its newest "
        "document was read on 2026-12-23; at most 549 are allowed"]),
    "K8, an entry": ("USGS", lambda c: entry(c, "2028-02-21").update(recheck_date="2028-06-25"), [
        "calendars/USGS.json: $.closures[{tentative}].recheck_date: K8: is 2028-06-25, 550 days after "
        "its newest document was read on 2026-12-23; at most 549 are allowed"]),
}


@pytest.mark.parametrize(("identity", "change", "said"), FAULTS.values(), ids=FAULTS)
def test_a_fault_for_each_rule(
    tree: Path, capsys: Capture, identity: str, change: Edit, said: list[str]
) -> None:
    dates = [e["date"] for e in read(ROOT / "calendars/USGS.json")["closures"]]
    places = {"last": dates.index("2028-12-25"), "tentative": dates.index("2028-02-21")}
    edit(tree, identity, change)
    assert problems(tree, capsys) == [
        line.replace("{last}", str(places["last"])).replace("{tentative}", str(places["tentative"]))
        for line in said]


def test_every_rule_has_a_fault() -> None:
    assert {name.split(",")[0] for name in FAULTS} == {f"K{n}" for n in range(1, 9)}


def test_the_last_allowed_day_of_k8(tree: Path, capsys: Capture) -> None:
    edit(tree, "EUTA", lambda c: spans(c)[1].update(recheck_date="2028-06-24"))
    assert problems(tree, capsys) == []


def test_k8_reads_the_hours(tree: Path, capsys: Capture) -> None:
    """There are none before session S6."""
    edit(tree, "EUTA", lambda c: c["verification"]["hours"].append(
        {"checked_on": "2026-12-23", "recheck_date": "2028-06-25"}))
    (line,) = problems(tree, capsys)
    assert "$.verification.hours[0].recheck_date: K8: is 2028-06-25, 550 days" in line


def test_a_day_after_today(tree: Path, capsys: Capture) -> None:
    assert problems(tree, capsys, today="2026-12-25") == [
        "calendars/EUTA.json: $.verification.last_checked: K2: is 2026-12-26, after today, 2026-12-25"]


# --- the built file -------------------------------------------------------------------------


def test_a_fault_that_only_the_built_file_has(tree: Path, capsys: Capture) -> None:
    def another_source(calendar: Any) -> None:
        calendar["sources"]["s00000000"] = {
            "source_title": "Elsewhere", "source_url": "https://example.org/", "checked_on": TODAY}
        entry(calendar, "2050-01-01")["source"] = "s00000000"

    edit_built(tree, "EUTA", another_source)
    (line,) = problems(tree, capsys)
    assert line.startswith(f"{BUILT}: $.calendars[0].closures[")
    assert "K3: cites https://example.org/, which no span" in line


def test_a_fault_of_a_file_is_not_said_twice(tree: Path, capsys: Capture) -> None:
    """The built file has the same fault, once it is built again."""
    change = remove_everywhere("outline/holi.htm")
    edit(tree, "JPTO", change)
    edit_built(tree, "JPTO", change)
    assert len(problems(tree, capsys)) == 1


# --- two tables, so that one mistake is seen --------------------------------------------------


def test_a_mistake_in_the_table_that_writes_is_caught(
    tree: Path, capsys: Capture, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(derive_verification.CLASSES, ("none", False),
                        ("source_verified", "fetcher:implemented"))
    arguments = ["--root", str(tree)]
    assert derive_verification.main([*arguments, "--date", TODAY]) == 0
    assert derive_verification.main([*arguments, "--check"]) == 0, "it approves its own mistake"
    found = problems(tree, capsys)
    assert len(found) == 2 * 11 and all(": K1: " in line for line in found)


def test_a_mistake_in_the_table_that_checks_is_caught(
    tree: Path, capsys: Capture, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(check_verification, "ROWS", check_verification.ROWS[:3] + [
        ({"blocked", "none"}, False, "source_verified", "fetcher:implemented")])
    assert len(problems(tree, capsys)) == 2 * 11


def test_the_two_tables_say_the_same() -> None:
    for (status, compared), pair in derive_verification.CLASSES.items():
        assert check_verification.expected(status, compared) == pair
    text = (ROOT / "tools/check_verification.py").read_text(encoding="utf-8")
    assert "import derive_verification" not in text and "from derive_verification" not in text


def test_a_comparison_changes_the_class(tree: Path, capsys: Capture) -> None:
    write(tree / COMPARISONS, {"comment": "None.", "comparisons": [
        {"calendar_id": "EUTA", "library": "Invented", "library_version": "1"}]})
    assert [": K1: " in line for line in problems(tree, capsys)] == [True, True]
    assert derive_verification.main(["--root", str(tree), "--date", TODAY]) == 0
    assert problems(tree, capsys) == []


# --- what cannot run ------------------------------------------------------------------------

UNUSABLE: dict[str, Callable[[Path], object]] = {
    "no list of comparisons": lambda root: (root / COMPARISONS).unlink(),
    "a list of another shape": lambda root: write(root / COMPARISONS, []),
    "no built file": lambda root: (root / BUILT).unlink(),
    "no calendars": lambda root: shutil.rmtree(root / "calendars"),
    "a calendar that is not JSON": lambda root: (root / "calendars/EUTA.json").write_text("{"),
    "a calendar of another shape": lambda root: edit(root, "EUTA", lambda c: c.pop("closures")),
    "an unknown fetcher_status": lambda root: edit(
        root, "EUTA", lambda c: c.update(fetcher_status="asleep")),
    "a day that is no date": lambda root: edit(
        root, "EUTA", lambda c: spans(c)[1].update(recheck_date="soon")),
}


@pytest.mark.parametrize("break_it", UNUSABLE.values(), ids=UNUSABLE)
def test_an_unusable_input_cannot_run(tree: Path, break_it: Callable[[Path], object]) -> None:
    break_it(tree)
    assert run(tree) == 2


def test_repository_keeps_every_rule() -> None:
    assert main(["--today", TODAY]) == 0

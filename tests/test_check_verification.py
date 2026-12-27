"""tools/check_verification.py: a fault for each rule K1 to K8, on a copy of the real data."""

from __future__ import annotations

import shutil
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import check_verification
import derive_verification
import pytest
from built_format import BUILT
from check_verification import COMPARISONS, main
from repo_tree import ROOT, read, write

# The day of the derivation, from the data. It moves with every new class.
LAST_CHECKED: str = read(ROOT / "calendars/EUTA.json")["verification"]["last_checked"]
TODAY = LAST_CHECKED
DAY_BEFORE = str(date.fromisoformat(TODAY) - timedelta(days=1))
COUNT = len(list((ROOT / "calendars").glob("*.json")))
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
OTHER = "https://example.org/other"
OTHER_SOURCE = {"source_title": "Other", "source_url": OTHER, "checked_on": "2026-12-23"}


def lists_other(data: Any, number: int) -> None:
    """Make one span list the document, so that K3 is satisfied."""
    spans(data)[number]["documents"].append({**OTHER_SOURCE, "covers_to": "2099-12-31"})


FAULTS: dict[str, tuple[str, Edit, list[str]]] = {
    "K1, class": ("EUTA", lambda c: c["verification"].update({"class": "source_verified"}), [
        "calendars/EUTA.json: $.verification.class: K1: is source_verified, and the table of ADR 0008 "
        "says reference_compared"]),
    "K1, basis": ("EUTA", lambda c: c["verification"].update(basis="ci_network"), [
        "calendars/EUTA.json: $.verification.basis: K1: is ci_network, and the table of ADR 0008 says "
        "divergence_report"]),
    "K1, a fetcher that the class ignores": ("EUTA", lambda c: c.update(fetcher_status="ci_unreachable"), [
        "calendars/EUTA.json: $.verification.class: K1: is reference_compared, and the table of ADR "
        "0008 says ci_unreachable",
        "calendars/EUTA.json: $.verification.basis: K1: is divergence_report, and the table of ADR 0008 "
        "says ci_network"]),
    "K2, two days": ("NYFD", lambda c: c["verification"].update(last_checked=DAY_BEFORE), [
        "calendars: $.verification.last_checked: K2: is not one day: "
        f"{DAY_BEFORE} in 1 file(s), such as calendars/NYFD.json; {TODAY} in {COUNT - 1} file(s), such as "
        "calendars/EUTA.json; run python3 "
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


@pytest.mark.parametrize(
    ("identity", "day", "evidence", "elsewhere"),
    [("EUTA", "2026-01-01", "rule_derived", 0), ("EUTA", "2026-01-01", "predicted", 2),
     ("USGS", "2028-02-21", "tentative", 0), ("US-SIFMA-SETTLEMENT", "2026-07-03", "unconfirmed", 0),
     ("EUTA", "2026-01-01", "published", 2)],
)
def test_every_evidence_cites_its_own_span(
    tree: Path, capsys: Capture, identity: str, day: str, evidence: str, elsewhere: int
) -> None:
    """Another span lists the document, so K3 finds nothing (ADR 0009, D54)."""
    def change(calendar: Any) -> None:
        lists_other(calendar, elsewhere)
        entry(calendar, day).update(evidence=evidence, **OTHER_SOURCE)

    edit(tree, identity, change)
    (line,) = problems(tree, capsys)
    assert line.endswith(f"K4: {day} is {evidence} and cites {OTHER}, which its span, sources[1], does "
                         "not list")


@pytest.mark.parametrize("documents", [[], None], ids=["no document", "documents"])
def test_an_unpublished_span_is_looked_at_again(
    tree: Path, capsys: Capture, documents: list[Any] | None
) -> None:
    """549 days after last_checked, and not the day after. The span may have documents or none."""
    first = date.fromisoformat(LAST_CHECKED)

    def unpublished(after: int) -> Edit:
        def change(calendar: Any) -> None:
            span = spans(calendar)[-1]
            span.update(evidence="unpublished", recheck_date=str(first + timedelta(days=after)))
            if documents is not None:
                span["documents"] = documents
            else:
                for document in span["documents"]:
                    document["checked_on"] = LAST_CHECKED
        return change

    edit(tree, "GB-CHAPS", unpublished(549))
    assert not [line for line in problems(tree, capsys) if ": K8: " in line]
    edit(tree, "GB-CHAPS", unpublished(550))
    (line,) = [line for line in problems(tree, capsys) if "last_checked" in line and "K8" in line]
    assert f"550 days after last_checked, {LAST_CHECKED}, and nothing is published" in line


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
    assert problems(tree, capsys, today=DAY_BEFORE) == [
        f"calendars/EUTA.json: $.verification.last_checked: K2: is {TODAY}, after today, {DAY_BEFORE}"]


# --- the built file -------------------------------------------------------------------------


def test_a_fault_that_only_the_built_file_has(tree: Path, capsys: Capture) -> None:
    def another_source(calendar: Any) -> None:
        calendar["sources"]["s00000000"] = {
            "source_title": "Elsewhere", "source_url": "https://example.org/", "checked_on": TODAY}
        entry(calendar, "2050-01-01")["source"] = "s00000000"

    edit_built(tree, "EUTA", another_source)
    third, fourth = problems(tree, capsys)
    assert all(line.startswith(f"{BUILT}: $.calendars[0].closures[") for line in (third, fourth))
    assert "K3: cites https://example.org/, which no span" in third
    assert "K4: 2050-01-01 is rule_derived and cites https://example.org/, which its span" in fourth


@pytest.mark.parametrize(
    ("identity", "day", "evidence"),
    [("EUTA", "2050-01-01", "rule_derived"), ("GBLO", "2050-01-03", "predicted")],
)
def test_a_built_date_cites_its_own_span(
    tree: Path, capsys: Capture, identity: str, day: str, evidence: str
) -> None:
    def change(calendar: Any) -> None:
        calendar["sources"]["s00000000"] = OTHER_SOURCE
        lists_other(calendar, 0)
        found = entry(calendar, day)
        assert found["evidence"] == evidence
        found["source"] = "s00000000"

    edit_built(tree, identity, change)
    (line,) = problems(tree, capsys)
    assert line.startswith(f"{BUILT}: ") and f"K4: {day} is {evidence} and cites {OTHER}, " in line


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
    monkeypatch.setitem(derive_verification.CLASSES, ("none", True),
                        ("source_verified", "fetcher:implemented"))
    arguments = ["--root", str(tree)]
    assert derive_verification.main([*arguments, "--date", TODAY]) == 0
    assert derive_verification.main([*arguments, "--check"]) == 0, "it approves its own mistake"
    found = problems(tree, capsys)
    assert len(found) == 2 * COUNT and all(": K1: " in line for line in found)


def test_a_mistake_in_the_table_that_checks_is_caught(
    tree: Path, capsys: Capture, monkeypatch: pytest.MonkeyPatch
) -> None:
    first, _, *others = check_verification.ROWS
    monkeypatch.setattr(check_verification, "ROWS", [
        first, ({"implemented", "blocked", "none"}, True, "single_source", "curated"), *others])
    assert len(problems(tree, capsys)) == 2 * COUNT


def test_the_two_tables_say_the_same() -> None:
    for (status, compared), pair in derive_verification.CLASSES.items():
        assert check_verification.expected(status, compared) == pair
    text = (ROOT / "tools/check_verification.py").read_text(encoding="utf-8")
    assert "import derive_verification" not in text and "from derive_verification" not in text


def test_a_class_that_claims_a_comparison_nobody_made(tree: Path, capsys: Capture) -> None:
    """Without the comparison of EUTA, reference_compared is false. The other tool then corrects it."""
    data = read(tree / COMPARISONS)
    data["comparisons"] = [c for c in data["comparisons"] if c["calendar_id"] != "EUTA"]
    write(tree / COMPARISONS, data)
    assert problems(tree, capsys) == [
        "calendars/EUTA.json: $.verification.class: K1: is reference_compared, and the table of ADR "
        "0008 says single_source",
        "calendars/EUTA.json: $.verification.basis: K1: is divergence_report, and the table of ADR 0008 "
        "says curated"]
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

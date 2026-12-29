"""The ADR and the semantics document agree with the schema and the vendored codes."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from built_format import read_full
from common import MAX_SOURCE_AGE_DAYS, walk
from derive_verification import CLASSES
from reference import ORDER, member

ROOT = Path(__file__).resolve().parent.parent
ADR = (ROOT / "docs/decisions/0001-registry-charter.md").read_text(encoding="utf-8")
ADR2 = (ROOT / "docs/decisions/0002-schema-corrections-before-release.md").read_text("utf-8")
ADR3 = (ROOT / "docs/decisions/0003-recurrence-and-first-calendars.md").read_text("utf-8")
ADR4 = (ROOT / "docs/decisions/0004-shared-structure.md").read_text("utf-8")
ADR5 = (ROOT / "docs/decisions/0005-city-calendars-and-predictions.md").read_text("utf-8")
ADR6 = (ROOT / "docs/decisions/0006-built-format.md").read_text("utf-8")
ADR7 = (ROOT / "docs/decisions/0007-answers-and-python-wrapper.md").read_text("utf-8")
ADR8 = (ROOT / "docs/decisions/0008-verification-contract.md").read_text("utf-8")
ADR9 = (ROOT / "docs/decisions/0009-tunisia.md").read_text("utf-8")
ADR10 = (ROOT / "docs/decisions/0010-divergence.md").read_text("utf-8")
ADR11 = (ROOT / "docs/decisions/0011-currencies-audit-and-announcements.md").read_text("utf-8")
CONTRACT = (ROOT / "docs/VERIFICATION_CONTRACT.md").read_text(encoding="utf-8")
NOTES = (ROOT / "docs/source-notes.md").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")
RECURRENCE = (ROOT / "docs/recurrence_rules.md").read_text(encoding="utf-8")
SEMANTICS = (ROOT / "docs/query_semantics.md").read_text(encoding="utf-8")
SCHEMA: dict[str, Any] = json.loads((ROOT / "schema.json").read_text(encoding="utf-8"))


def section(text: str, heading: str) -> str:
    return text.split(f"\n{heading}\n")[1].split("\n## ")[0]


def rows(text: str) -> list[list[str]]:
    lines = [line for line in text.splitlines() if line.startswith("| ")]
    return [[cell.strip() for cell in line.strip("|").split(" | ")] for line in lines[2:]]


def test_adr_has_every_decision_and_every_settled_contradiction() -> None:
    assert re.findall(r"^### (D\d+):", ADR, flags=re.MULTILINE) == [f"D{n}" for n in range(1, 11)]
    parts = re.split(r"^### D\d+:", section(ADR, "## Decisions"), flags=re.MULTILINE)[1:]
    assert all("**Why:**" in part for part in parts)
    settled = rows(section(ADR, "## Where the planning documents disagreed"))
    assert [row[0] for row in settled] == [f"C{n}" for n in range(1, 16)]
    assert all(len(row) == 4 and all(row) for row in settled)


def test_adr_evidence_table_matches_the_schema() -> None:
    table = rows(section(ADR, "## `predicted` and `evidence`"))
    assert [row[0].strip("`") for row in table] == SCHEMA["definitions"]["evidence"]["enum"]
    required: dict[str, str] = {}
    for rule in SCHEMA["definitions"]["evidence_rules"]["allOf"]:
        flag = rule["then"].get("properties", {}).get("predicted", {})
        if "const" in flag:
            for value in rule["if"]["properties"]["evidence"]["enum"]:
                required[value] = f"`{json.dumps(flag['const'])}`"
    assert {row[0].strip("`"): row[2] for row in table} == {**required, "unconfirmed": "either"}


def test_adr_shared_names_are_schema_fields() -> None:
    fields = {
        name
        for definition in SCHEMA["definitions"].values()
        for name in definition.get("properties", {})
    }
    named = {
        name
        for row in rows(section(ADR, "## Names shared with exchange-calendar"))
        for name in re.findall(r"`(\w+)`", row[0])
    }
    assert len(named) > 30
    assert named <= fields


def test_adr_fpml_ids_are_in_the_scheme() -> None:
    codes = json.loads((ROOT / "tools/fpml/business_center.json").read_text("utf-8"))["codes"]
    table = [row for row in rows(section(ADR, "## Decisions")) if len(row) == 3]
    assert len(table) == 4
    for identity, center, _ in table:
        assert re.fullmatch(
            SCHEMA["definitions"]["calendar"]["properties"]["calendar_id"]["pattern"],
            identity.strip("`"),
        )
        assert center == "null" or (center == identity and center.strip("`") in codes)


def test_adr_0002_records_its_decisions() -> None:
    assert re.findall(r"^### (D\d+):", ADR2, flags=re.MULTILINE) == ["D11", "D12", "D13", "D14"]
    parts = re.split(r"^### D\d+:", section(ADR2, "## Decisions"), flags=re.MULTILINE)[1:]
    assert all("**Why:**" in part for part in parts)


def test_adr_0003_records_its_decisions() -> None:
    found = re.findall(r"^### (D\d+):", ADR3, flags=re.MULTILINE)
    assert found == [f"D{n}" for n in range(15, 21)]
    parts = re.split(r"^### D\d+:", section(ADR3, "## Decisions"), flags=re.MULTILINE)[1:]
    assert all("**Why:**" in part for part in parts)


def test_adr_0004_records_its_decisions_and_the_manifest() -> None:
    found = re.findall(r"^### (D\d+):", ADR4, flags=re.MULTILINE)
    assert found == ["D21", "D22", "D23", "D24"]
    parts = re.split(r"^### D\d+:", section(ADR4, "## Decisions"), flags=re.MULTILINE)[1:]
    assert all("**Why:**" in part for part in parts)
    keys = json.loads((ROOT / "registry_release.schema.json").read_text("utf-8"))["required"]
    listed = re.search(r"are exactly those of fin-conventions: (.+?)\.\n", parts[0], re.DOTALL)
    assert listed is not None and re.findall(r"`(\w+)`", listed[1]) == keys


def test_adr_0005_records_its_decisions() -> None:
    found = re.findall(r"^### (D\d+):", ADR5, flags=re.MULTILINE)
    assert found == [f"D{n}" for n in range(25, 33)]
    parts = re.split(r"^### D\d+:", section(ADR5, "## Decisions"), flags=re.MULTILINE)[1:]
    assert all("**Why:**" in part for part in parts)


def test_adr_0006_records_its_decisions() -> None:
    found = re.findall(r"^### (D\d+):", ADR6, flags=re.MULTILINE)
    assert found == [f"D{n}" for n in range(33, 38)]
    parts = re.split(r"^### D\d+:", section(ADR6, "## Decisions"), flags=re.MULTILINE)[1:]
    assert all("**Why:**" in part for part in parts)


def test_adr_0007_records_its_decisions() -> None:
    found = re.findall(r"^### (D\d+):", ADR7, flags=re.MULTILINE)
    assert found == [f"D{n}" for n in range(38, 44)]
    parts = re.split(r"^### D\d+:", section(ADR7, "## Decisions"), flags=re.MULTILINE)[1:]
    assert all("**Why:**" in part for part in parts)


def test_adr_0008_records_its_decisions_and_the_table_of_classes() -> None:
    found = re.findall(r"^### (D\d+):", ADR8, flags=re.MULTILINE)
    assert found == [f"D{n}" for n in range(44, 50)]
    parts = re.split(r"^### D\d+:", section(ADR8, "## Decisions"), flags=re.MULTILINE)[1:]
    assert all("**Why:**" in part for part in parts)
    listed = [[cell.strip("`") for cell in row[2:]] for row in rows(parts[0])]
    assert len(listed) == 4 and {tuple(pair) for pair in listed} == set(CLASSES.values())


def test_adr_0009_records_its_decisions() -> None:
    found = re.findall(r"^### (D\d+):", ADR9, flags=re.MULTILINE)
    assert found == [f"D{n}" for n in range(50, 55)]
    parts = re.split(r"^### D\d+:", section(ADR9, "## Decisions"), flags=re.MULTILINE)[1:]
    assert all("**Why:**" in part for part in parts)


def test_adr_0010_records_its_decisions_and_the_verdicts() -> None:
    found = re.findall(r"^### (D\d+):", ADR10, flags=re.MULTILINE)
    assert found == [f"D{n}" for n in range(55, 62)]
    parts = re.split(r"^### D\d+:", section(ADR10, "## Decisions"), flags=re.MULTILINE)[1:]
    assert all("**Why:**" in part for part in parts)
    assert [row[0].strip("`") for row in rows(parts[2])] == [
        "library_error", "convention_difference", "unpublished", "registry_error"]


def test_adr_0011_records_its_decisions() -> None:
    found = re.findall(r"^### (D\d+):", ADR11, flags=re.MULTILINE)
    assert found == [f"D{n}" for n in range(62, 66)]
    parts = re.split(r"^### D\d+:", section(ADR11, "## Decisions"), flags=re.MULTILINE)[1:]
    assert all("**Why:**" in part for part in parts)


def test_the_contract_has_every_class_and_every_check() -> None:
    table = rows(section(CONTRACT, "## The four classes"))
    classes = SCHEMA["definitions"]["verification"]["properties"]["class"]["enum"]
    assert sorted(row[0].strip("`") for row in table) == sorted(classes)
    assert "**`last_checked` is not the day a source was read.**" in CONTRACT.split("\n## ")[0]
    named = [row[0].strip("`").split()[0] for row in rows(section(CONTRACT, "## What is checked"))]
    assert all((ROOT / "tools" / name).is_file() for name in named) and len(named) == 6
    outcomes = rows(section(CONTRACT, "## How to read a source again"))
    assert [row[0] for row in outcomes] == [
        "Nothing changed", "A doubt is settled", "A date moved", "A new year was published"]
    assert f"{MAX_SOURCE_AGE_DAYS} days ago" in CONTRACT and f"than {MAX_SOURCE_AGE_DAYS} days" in ADR8


def test_the_example_of_the_contract_is_true_of_the_real_calendar() -> None:
    of_class, of_evidence = (row[-1] for row in rows(section(CONTRACT, "## Class and evidence")))
    name, said = re.fullmatch(r"`([A-Z-]+)` is `(\w+)`", of_class).groups()
    assert built()[name]["verification"]["class"] == said
    day, name, said = re.fullmatch(r"([\d-]+) in `([A-Z-]+)` is `(\w+)`", of_evidence).groups()
    assert member(built()[name], day)["evidence"] == said


def test_a_change_is_announced_and_nothing_pretends_to_check_it() -> None:
    """D64. The step is in the contract, and the release and the feast point to it."""
    link = "#announce-a-change-before-its-release"
    text = section(CONTRACT, "## Announce a change before its release")
    assert "tools/consumers.json" in text and "**No tool checks this.**" in text
    assert "SIFMA" in text and "Japan" in text and "feast" in text
    assert link in section(CONTRACT, "## How to confirm a feast")
    assert link in section(CONTRACT, "## How to read a source again")
    pattern = (ROOT / "docs/RELEASE_PATTERN.md").read_text("utf-8")
    assert f"VERIFICATION_CONTRACT.md{link}" in pattern.split("\n## The essential eight\n")[0]


def built() -> dict[str, dict[str, Any]]:
    return {calendar["calendar_id"]: calendar for calendar in read_full(ROOT)["calendars"]}


def test_source_notes_use_only_recorded_sources() -> None:
    """Every link is a citation or a note of the data, or a page that ADR 0003 or 0005 cites."""
    cited = {(entry["source_url"], entry["checked_on"])
             for _, entry in walk(built()) if "source_url" in entry}
    links = re.findall(r"\]\((https://[^)]+)\)", NOTES)
    assert len(links) == 37
    noted = " ".join(calendar["note"] for calendar in built().values())
    for link in links:
        assert link in {url for url, _ in cited} or link in ADR3 + ADR5 or link in noted, link
    table = rows(NOTES.split("\n## ")[0])
    assert len(table) == 5
    for _, document, read_on in table:
        assert (re.findall(r"\((https://[^)]+)\)", document)[0], read_on) in cited, document


def test_source_notes_list_the_unconfirmed_days() -> None:
    listed = {row[0] for row in rows(section(
        NOTES, "## Full closes on days when the Reserve Banks are open"))}
    closures = built()["US-SIFMA-SETTLEMENT"]["closures"]
    assert listed == {c["date"] for c in closures if c["evidence"] == "unconfirmed"}


def test_readme_names_every_gate() -> None:
    table = rows(section(README, "## How correctness is checked"))
    named = re.findall(r"`(\w+\.py|pytest)`", " ".join(row[0] for row in table))
    gates = json.loads((ROOT / "tools/sentinel_gates.json").read_text("utf-8"))["gates"]
    tools = [next(part for part in gate["argv"][1:] if part != "-m") for gate in gates]
    assert sorted(named) == sorted(tool.removeprefix("tools/") for tool in tools)


def test_readme_sections_are_in_the_shared_order() -> None:
    headings = re.findall(r"^## (.+)$", README, flags=re.MULTILINE)
    assert headings[:2] == ["What it is", "At a glance"]
    assert headings[-5:] == ["How correctness is checked", "Known limitations",
                             "Releases and roadmap", "Ecosystem", "Licence and notices"]


def test_recurrence_document_has_every_rule_type() -> None:
    table = rows(section(RECURRENCE, "## The seven rule types"))
    kinds = SCHEMA["definitions"]["rule"]["properties"]["rule"]["enum"]
    assert [row[0].strip("`") for row in table] == kinds


def test_adrs_name_every_field_of_a_calendar() -> None:
    """A field added to the schema without a word in an ADR is noticed here."""
    named = set(re.findall(r"[a-z_]+", " ".join(re.findall(r"`([^`]+)`", ADR + ADR2))))
    fields = {
        name
        for key, definition in SCHEMA["definitions"].items()
        if key not in ("meta", "registry")
        for name in definition.get("properties", {})
    }
    assert fields - named == {"lei", "time"}  # plain words that say what they are


def test_adr_0002_names_are_in_the_schema() -> None:
    definitions = SCHEMA["definitions"]
    assert "special_openings" in definitions["calendar"]["required"]
    assert "scope" in definitions["ad_hoc_closure"]["properties"]
    assert definitions["special_opening"]["properties"]["status"]["const"] == "open"
    table = rows(section(ADR2, "## New names"))
    assert {re.findall(r"`(\w+)`", row[0])[0] for row in table} == {
        "scope", "special_openings", "status",
    }


def test_semantics_names_every_cut_off_kind_and_scope() -> None:
    text = section(SEMANTICS, "## `can_settle_at(id, datetime, kind=None)`")
    kinds = SCHEMA["definitions"]["cutoff"]["properties"]["kind"]["enum"]
    for value in [*kinds, *SCHEMA["definitions"]["scope"]["enum"]]:
        assert value in text


def test_every_function_says_when_it_arrives() -> None:
    first = "*In the Python wrapper"
    later = "*Specified here, implemented from S4.*"
    wanted = {"is_business_day": first, "business_days_between": first, "can_settle_at": first,
              "next_business_day": later, "previous_business_day": later,
              "add_business_days": later}
    functions = re.findall(r"^## `((\w+)\(.*\))`$", SEMANTICS, flags=re.MULTILINE)
    assert sorted(name for _, name in functions) == sorted(wanted)
    for heading, name in functions:
        assert section(SEMANTICS, f"## `{heading}`").lstrip().startswith(wanted[name]), name


def test_the_order_of_evidence_is_said_once_and_right() -> None:
    said = section(SEMANTICS, "## How well an answer is known").strip().split("\n\n")[0]
    order = re.findall(r"`(\w+)`", said)[1:]
    assert order == list(ORDER)
    assert sorted(order) == sorted(SCHEMA["definitions"]["evidence"]["enum"])


def test_rules_index_matches_the_release_pattern() -> None:
    pattern = (ROOT / "docs/RELEASE_PATTERN.md").read_text(encoding="utf-8")
    headings = re.findall(r"^### ([EH]\d+[a-d]?)\. (.+)$", pattern, flags=re.MULTILINE)
    index = (ROOT / "docs/rules.md").read_text(encoding="utf-8")
    listed = re.findall(r"^\| \[([EH]\d+[a-d]?)\]\(\S+\) \| (.+) \|$", index, flags=re.MULTILINE)
    assert listed == headings
    assert [rule for rule, _ in listed if rule[-1].isdigit()] == [
        *(f"E{n}" for n in range(1, 9)), *(f"H{n}" for n in range(1, 11)),
    ]

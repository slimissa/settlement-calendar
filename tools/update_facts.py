#!/usr/bin/env python3
"""Write the numbers of this repository: docs/facts.json, and the tables of README.md.

docs/facts.json holds the numbers that the documents may quote. The tables of README.md are
between its two markers, <!-- facts:start --> and <!-- facts:end -->: the facts in short, then one
row per calendar. Nothing between the markers is typed by hand.

The calendars and their entries are counted in the built file, settlement_calendar.json, expanded to
its full form, so that the dates tools/build.py generates are counted too. Run the build first.

There is no test count, because it would change with every commit.

  (no option)  write both
  --check      count again and compare both byte for byte; writes nothing

Exits 1 when a committed file differs from a fresh count, and when a marker of README.md is
missing, doubled or out of order; nothing is written then. Exits 2 when an input cannot be read or
does not follow schema.json.

Usage:
  python3 tools/update_facts.py
  python3 tools/update_facts.py --check
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from built_format import BUILT, FORMAT_VERSION, read_full
from common import (
    CannotRun,
    Report,
    argument_parser,
    current_version,
    generated_block,
    generated_json,
    load_json,
    read_bytes,
    read_text,
    snapshot_codes,
    vendored_metas,
    write_file,
)
from validate import DATED, RULES

OUTPUT = "docs/facts.json"
README = "README.md"
GATES = "tools/sentinel_gates.json"
LISTS = ("weekend", "rules", *DATED, "operating_hours", "cutoffs")


def count_facts(root: Path) -> dict[str, Any]:
    built = read_full(root)
    try:
        calendars = [(calendar["calendar_id"], calendar) for calendar in built["calendars"]]
    except (KeyError, TypeError) as error:
        raise CannotRun(f"{BUILT}: $: does not follow schema.json") from error
    definitions = load_json(root, "schema.json")["definitions"]
    values = definitions["evidence"]["enum"]
    classes = dict.fromkeys(definitions["verification"]["properties"]["class"]["enum"], 0)
    entries = dict.fromkeys(LISTS, 0)
    evidence = dict.fromkeys(values, 0)
    for identity, calendar in calendars:
        try:
            classes[calendar["verification"]["class"]] += 1
            for name in LISTS:
                entries[name] += len(calendar[name])
            for name in DATED:
                for entry in calendar[name]:
                    evidence[entry["evidence"]] += 1
        except (KeyError, TypeError) as error:
            raise CannotRun(f"{BUILT}: {identity}: does not follow schema.json") from error
    return {
        "calendars": len(calendars),
        "entries": entries,
        "evidence": evidence,
        "fpml_codes": len(snapshot_codes(root, "tools/fpml/business_center.json")),
        "registry_snapshots": len(list((root / "tools").glob("*_snapshot.json"))),
        "validation_rules": 1 + len(RULES),  # V1 is checked apart from the others.
        "verification": classes,
    }


def table(headings: list[str], rows: list[list[Any]]) -> str:
    lines = [headings, ["---"] * len(headings), *rows]
    return "".join(f"| {' | '.join(str(cell) for cell in line)} |\n" for line in lines)


def last_listed_day(calendar: dict[str, Any]) -> str:
    """The end of the last published span: after it, the authority's own list says nothing."""
    ends = [span["to"] for span in calendar["verification"]["coverage"]["sources"]
            if span["evidence"] == "published"]
    return max(ends, default="nothing listed")


def readme_tables(root: Path, facts: dict[str, Any]) -> str:
    """The text between the two markers of README.md."""
    try:
        gates = load_json(root, GATES)["gates"]
        schema_version = load_json(root, "tools/registry_meta.json")["schema_version"]
        vendored = sorted(
            f"{meta['source']} {meta['source_version']}" for _, _, meta in vendored_metas(root)
        )
        calendars = [
            [
                f"[`{calendar['calendar_id']}`](calendars/{calendar['calendar_id']}.json)",
                calendar["name"],
                calendar["authority"]["name"],
                *calendar["generation_range"],
                last_listed_day(calendar),
            ]
            for calendar in read_full(root)["calendars"]
        ]
    except (KeyError, TypeError) as error:
        raise CannotRun(f"the tables of {README}: an input has no {error}") from error
    short = table(["Fact", "Value"], [
        ["Newest release", current_version(root)],
        ["Schema version", schema_version],
        ["Format of the built file", FORMAT_VERSION],
        ["Calendars", facts["calendars"]],
        ["Closures", facts["entries"]["closures"]],
        ["[Verification](docs/VERIFICATION_CONTRACT.md)", ", ".join(
            f"`{name}` {count}" for name, count in facts["verification"].items())],
        ["Gates", len(gates)],
        ["Vendored sources", ", ".join(vendored)],
    ])
    headings = ["Calendar", "Name", "Authority", "First day", "Last day",
                "Listed by the authority up to"]
    return f"\n\n{short}\n{table(headings, calendars)}\n"


def main(argv: list[str] | None = None) -> int:
    parser = argument_parser(__doc__)
    parser.add_argument("--check", action="store_true", help="compare, and write nothing")
    args = parser.parse_args(argv)
    root: Path = args.root
    report = Report("update_facts")
    try:
        facts = count_facts(root)
        text = read_text(root, README)
        start, end = generated_block(README, text)
        fresh = {
            OUTPUT: generated_json(facts),
            README: (text[:start] + readme_tables(root, facts) + text[end:]).encode("utf-8"),
        }
        for name, content in fresh.items():
            if not args.check:
                write_file(root / name, content)
            elif read_bytes(root / name, name) != content:
                report.problem(name, "$", "is not current; run python3 tools/update_facts.py")
    except CannotRun as error:
        report.failed(error)
    return report.finish("checked" if args.check else "written")


if __name__ == "__main__":
    raise SystemExit(main())

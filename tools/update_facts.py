#!/usr/bin/env python3
"""Write docs/facts.json: the numbers the documents may quote, counted from the repository.

There is no test count, because it would change with every commit.

  (no option)  write docs/facts.json
  --check      count again and compare byte for byte; writes nothing

Exits 1 when the committed file differs from a fresh count. Exits 2 when an input cannot be read
or does not follow schema.json.

Usage:
  python3 tools/update_facts.py
  python3 tools/update_facts.py --check
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from common import (
    CannotRun,
    Report,
    argument_parser,
    calendar_files,
    generated_json,
    load_json,
    read_bytes,
    snapshot_codes,
    write_file,
)
from validate import DATED, RULES

OUTPUT = "docs/facts.json"
LISTS = ("weekend", "rules", *DATED, "operating_hours", "cutoffs")


def count_facts(root: Path) -> dict[str, Any]:
    calendars = [(file, load_json(root, file)) for file in calendar_files(root)]
    values = load_json(root, "schema.json")["definitions"]["evidence"]["enum"]
    entries = dict.fromkeys(LISTS, 0)
    evidence = dict.fromkeys(values, 0)
    for file, calendar in calendars:
        try:
            for name in LISTS:
                entries[name] += len(calendar[name])
            for name in DATED:
                for entry in calendar[name]:
                    evidence[entry["evidence"]] += 1
        except (KeyError, TypeError) as error:
            raise CannotRun(f"{file}: $: does not follow schema.json") from error
    return {
        "calendars": len(calendars),
        "entries": entries,
        "evidence": evidence,
        "fpml_codes": len(snapshot_codes(root, "tools/fpml/business_center.json")),
        "registry_snapshots": len(list((root / "tools").glob("*_snapshot.json"))),
        "validation_rules": 1 + len(RULES),  # V1 is checked apart from the others.
    }


def main(argv: list[str] | None = None) -> int:
    parser = argument_parser(__doc__)
    parser.add_argument("--check", action="store_true", help="compare, and write nothing")
    args = parser.parse_args(argv)
    report = Report("update_facts")
    try:
        facts = generated_json(count_facts(args.root))
        if not args.check:
            write_file(args.root / OUTPUT, facts)
        elif read_bytes(args.root / OUTPUT, OUTPUT) != facts:
            report.problem(OUTPUT, "$", "is not current; run python3 tools/update_facts.py")
    except CannotRun as error:
        report.failed(error)
    return report.finish("checked" if args.check else "written")


if __name__ == "__main__":
    raise SystemExit(main())

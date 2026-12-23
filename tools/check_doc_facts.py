#!/usr/bin/env python3
"""Compare every number in README.md and CONTRIBUTING.md with docs/facts.json.

A number is one of three things:

  a claim      "12 calendars", "3 registry snapshots", "V1 to V17", "as of v1.2.3", ... It must
               equal the value in docs/facts.json, VERSION or tools/registry_meta.json.
  a name       a date, "ISO 4217", "ADR 0001", "Python 3.12", a list marker, ... It is left alone.
  anything else, which is a problem: nothing would notice when it goes out of date.

Code blocks, inline code and link targets are not read.

Exits 1 when a claim is wrong or a number is not a known claim. Exits 2 when a document or
docs/facts.json cannot be read, and when the documents hold no claim at all.

Usage:
  python3 tools/check_doc_facts.py
"""

from __future__ import annotations

import re
from pathlib import Path

from common import (
    CannotRun,
    Report,
    argument_parser,
    load_json,
    markdown_prose,
    read_text,
)

DOCUMENTS = ("README.md", "CONTRIBUTING.md")
NAMES = re.compile(
    r"^\s*\d+\. "  # the marker of a numbered list
    r"|\d{4}-\d{2}-\d{2}"
    r"|\balpha-2\b"
    r"|\bADR \d{4}\b"
    r"|\bSHA-256\b"
    r"|\bISO (?:\d+-\d+|\d+)"
    r"|\bApache(?: License,? Version)? 2\.0"
    r"|\bPython 3\.\d+"
    r"|\bT\+\d"
)
NUMBER = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)*(?!\w)")


def claims(root: Path) -> list[tuple[re.Pattern[str], str]]:
    """(pattern with one group, the value the group must have)."""
    try:
        facts = load_json(root, "docs/facts.json")
        meta = load_json(root, "tools/registry_meta.json")
        known = {
            r"\bas of v(\d+\.\d+\.\d+)": read_text(root, "VERSION").strip(),
            r"\b[Ss]chema (\d+\.\d+\.\d+)": meta["schema_version"],
            r"\bV1 to V(\d+)": facts["validation_rules"],
            r"(?<![\w.])(\d+) calendars?\b": facts["calendars"],
            r"(?<![\w.])(\d+) FpML business-centre codes\b": facts["fpml_codes"],
            r"(?<![\w.])(\d+) registry snapshots\b": facts["registry_snapshots"],
        }
        for name, count in facts["entries"].items():
            known[rf"(?<![\w.])(\d+) {name.replace('_', ' ')}\b"] = count
    except (KeyError, TypeError, AttributeError) as error:
        raise CannotRun(f"docs/facts.json: $: has not the expected shape ({error})") from error
    return [(re.compile(pattern), str(value)) for pattern, value in known.items()]


def check_document(name: str, text: str, known: list[tuple[re.Pattern[str], str]],
                   report: Report) -> int:
    """Report the wrong and the unknown numbers, and return how many claims were found."""
    found = 0
    prose = re.sub(r"\]\([^)]*\)|https?://\S+", "]", markdown_prose(text))
    for number, line in enumerate(prose.split("\n"), 1):
        for pattern, expected in known:
            for match in pattern.finditer(line):
                found += 1
                if match[1] != expected:
                    report.problem(name, f"line {number}", f"says {match[0]!r}, not {expected}")
            line = pattern.sub(" ", line)
        for match in NUMBER.finditer(NAMES.sub(" ", line)):
            report.problem(name, f"line {number}", f"{match[0]} is not a claim this check knows")
    return found


def main(argv: list[str] | None = None) -> int:
    root = argument_parser(__doc__).parse_args(argv).root
    report = Report("check_doc_facts")
    found = 0
    try:
        known = claims(root)
        for name in DOCUMENTS:
            found += check_document(name, read_text(root, name), known, report)
        if not found:
            report.blocked(f"{' and '.join(DOCUMENTS)}: $: hold no claim to check")
    except CannotRun as error:
        report.failed(error)
    return report.finish(f"{found} claims in {len(DOCUMENTS)} documents")


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Check that every code in a calendar's currencies is money that circulates (ADR 0011, D62).

The iso4217 snapshot must have the code as active, with the classification circulating. A fund, a
metal, a unit of account or a code for tests can be active too, and no payment system settles it.

Exits 1 when a code is unknown, not active, or not circulating. Exits 2 when the snapshot or a
calendar cannot be read.

Usage:
  python3 tools/check_currency_codes.py
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from common import CannotRun, Report, argument_parser, calendar_values, snapshot_codes

SNAPSHOT = "tools/iso4217_snapshot.json"


def currencies(calendar: Any) -> list[tuple[str, Any]]:
    return [(f"$.currencies[{i}]", code) for i, code in enumerate(calendar["currencies"])]


def known_codes(root: Path) -> dict[str, list[tuple[str, str | None]]]:
    """The status and the classification of each code, once for each entry that it has."""
    known: dict[str, list[tuple[str, str | None]]] = {}
    try:
        for entry in snapshot_codes(root, SNAPSHOT):
            known.setdefault(entry["code"], []).append((entry["status"], entry["classification"]))
    except (KeyError, TypeError) as error:
        raise CannotRun(
            f"{SNAPSHOT}: $.codes: an entry has no code, status or classification"
        ) from error
    return known


def refusal(entries: list[tuple[str, str | None]]) -> str | None:
    """Why a code is not money that circulates, or None when it is."""
    active = [classification for status, classification in entries if status == "active"]
    if not active:
        return f"is {', '.join(sorted({status for status, _ in entries}))}, not active"
    if "circulating" not in active:
        named = ", ".join(sorted(str(classification) for classification in active))
        return f"is active with the classification {named}, not circulating"
    return None


def main(argv: list[str] | None = None) -> int:
    root = argument_parser(__doc__).parse_args(argv).root
    report = Report("check_currency_codes")
    count = 0
    try:
        known = known_codes(root)
        for file, where, code in calendar_values(root, currencies, report):
            count += 1
            entries = known.get(code)
            wrong = f"is not in {SNAPSHOT}" if entries is None else refusal(entries)
            if wrong is not None:
                report.problem(file, where, f"{code} {wrong}")
    except CannotRun as error:
        report.failed(error)
    return report.finish(f"{count} codes")


if __name__ == "__main__":
    raise SystemExit(main())

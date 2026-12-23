#!/usr/bin/env python3
"""Check that every code in a calendar's currencies is active in the iso4217 snapshot.

Exits 1 when a code is unknown, withdrawn or not an ISO code. Exits 2 when the snapshot or a
calendar cannot be read.

Usage:
  python3 tools/check_currency_codes.py
"""

from __future__ import annotations

from typing import Any

from common import CannotRun, Report, argument_parser, calendar_values, snapshot_statuses

SNAPSHOT = "tools/iso4217_snapshot.json"


def currencies(calendar: Any) -> list[tuple[str, Any]]:
    return [(f"$.currencies[{i}]", code) for i, code in enumerate(calendar["currencies"])]


def main(argv: list[str] | None = None) -> int:
    root = argument_parser(__doc__).parse_args(argv).root
    report = Report("check_currency_codes")
    count = 0
    try:
        statuses = snapshot_statuses(root, SNAPSHOT, "code")
        for file, where, code in calendar_values(root, currencies, report):
            count += 1
            status = statuses.get(code)
            if status is None:
                report.problem(file, where, f"{code} is not in {SNAPSHOT}")
            elif "active" not in status:
                report.problem(file, where, f"{code} is {', '.join(sorted(status))}, not active")
    except CannotRun as error:
        report.failed(error)
    return report.finish(f"{count} codes")


if __name__ == "__main__":
    raise SystemExit(main())

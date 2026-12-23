#!/usr/bin/env python3
"""Check that every fpml_business_center is in the vendored FpML business-center scheme.

Null is allowed: no FpML code means that calendar.

Exits 1 when a code is not in the scheme. Exits 2 when the snapshot or a calendar cannot be
read.

Usage:
  python3 tools/check_business_centers.py
"""

from __future__ import annotations

from typing import Any

from common import CannotRun, Report, argument_parser, calendar_values, snapshot_codes

SNAPSHOT = "tools/fpml/business_center.json"


def business_center(calendar: Any) -> list[tuple[str, Any]]:
    return [("$.fpml_business_center", calendar["fpml_business_center"])]


def main(argv: list[str] | None = None) -> int:
    root = argument_parser(__doc__).parse_args(argv).root
    report = Report("check_business_centers")
    count = 0
    try:
        codes = snapshot_codes(root, SNAPSHOT)
        for file, where, code in calendar_values(root, business_center, report):
            count += 1
            if code not in codes:
                report.problem(file, where, f"{code} is not in {SNAPSHOT}")
    except CannotRun as error:
        report.failed(error)
    return report.finish(f"{count} codes")


if __name__ == "__main__":
    raise SystemExit(main())

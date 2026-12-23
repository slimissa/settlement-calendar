#!/usr/bin/env python3
"""Check country_code, and the reserved id scopes, against the iso3166 snapshot.

  country_code     null, or officially assigned
  RESERVED_SCOPES  the codes allowed as the scope of a calendar_id although no country has
                   them; each must still have the ISO 3166 status that justifies it. They are
                   never a valid country_code.

Exits 1 when a code has another status or is unknown. Exits 2 when the snapshot or a calendar
cannot be read.

Usage:
  python3 tools/check_country_codes.py
"""

from __future__ import annotations

from typing import Any

from common import CannotRun, Report, argument_parser, calendar_values, snapshot_statuses

SNAPSHOT = "tools/iso3166_snapshot.json"
# Scope: (the status it needs, why it is allowed).
RESERVED_SCOPES = {
    "EU": (
        "exceptionally-reserved",
        "ISO 3166 reserves EU for the European Union, so no country can be given it; "
        "it is the scope of Eurosystem infrastructures (ADR 0001, D3)",
    ),
}


def country(calendar: Any) -> list[tuple[str, Any]]:
    return [("$.country_code", calendar["country_code"])]


def main(argv: list[str] | None = None) -> int:
    root = argument_parser(__doc__).parse_args(argv).root
    report = Report("check_country_codes")
    count = 0
    try:
        statuses = snapshot_statuses(root, SNAPSHOT, "alpha_2")
        for scope, (needed, reason) in RESERVED_SCOPES.items():
            if needed not in statuses.get(scope, set()):
                actual = ", ".join(sorted(statuses.get(scope, {"absent"})))
                report.problem(SNAPSHOT, "$.codes", f"{scope} is {actual}, not {needed}: {reason}")
        for file, where, code in calendar_values(root, country, report):
            count += 1
            status = statuses.get(code)
            if status is None:
                report.problem(file, where, f"{code} is not in {SNAPSHOT}")
            elif "officially-assigned" not in status:
                actual = ", ".join(sorted(status))
                report.problem(file, where, f"{code} is {actual}, not officially-assigned")
    except CannotRun as error:
        report.failed(error)
    return report.finish(f"{count} codes, {len(RESERVED_SCOPES)} reserved scope")


if __name__ == "__main__":
    raise SystemExit(main())

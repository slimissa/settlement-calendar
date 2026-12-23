#!/usr/bin/env python3
"""Fail when the newest source document of a calendar no longer speaks for today.

For each calendar, the check takes the latest covers_to among the documents in
verification.coverage. When that day has passed, no document backs the calendar any more and
the authority's next list must be read. The day itself still passes. A date 60 days away or less
prints a warning and does not change the exit code.

Exits 1 when the latest covers_to has passed, and when a calendar has no document at all. Exits
2 when a calendar cannot be read or does not follow schema.json.

Usage:
  python3 tools/check_expiring_sources.py
  python3 tools/check_expiring_sources.py --today 2027-03-02
"""

from __future__ import annotations

from datetime import date

from common import (
    CannotRun,
    Report,
    calendar_files,
    dated_check_parser,
    days_until,
    load_json,
    parse_date,
)

WARN_DAYS = 60
WHERE = "$.verification.coverage.sources"


def main(argv: list[str] | None = None) -> int:
    args = dated_check_parser(__doc__).parse_args(argv)
    today = args.today or date.today().isoformat()
    report = Report("check_expiring_sources")
    files: list[str] = []
    try:
        files = calendar_files(args.root)
        for file in files:
            try:
                spans = load_json(args.root, file)["verification"]["coverage"]["sources"]
                days = [document["covers_to"] for span in spans for document in span["documents"]]
            except CannotRun as error:
                report.failed(error)
                continue
            except (KeyError, TypeError) as error:
                report.blocked(f"{file}: $: does not follow schema.json ({type(error).__name__})")
                continue
            if any(parse_date(day) is None for day in days):
                report.blocked(f"{file}: {WHERE}: a covers_to is not a YYYY-MM-DD date")
                continue
            if not days:
                report.problem(file, WHERE, "cites no document at all")
                continue
            latest = max(days)
            left = days_until(latest, today)
            if left < 0:
                report.problem(
                    file, WHERE, f"the latest covers_to was {latest}, and today is {today}"
                )
            elif left <= WARN_DAYS:
                print(f"warning: {file}: {WHERE}: the latest covers_to is {latest}, "
                      f"in {left} day(s)")
    except CannotRun as error:
        report.failed(error)
    return report.finish(f"{len(files)} calendars on {today}")


if __name__ == "__main__":
    raise SystemExit(main())

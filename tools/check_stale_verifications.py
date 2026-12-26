#!/usr/bin/env python3
"""Fail when a source has not been read again for about 18 months (ADR 0008, D47).

For each document in the coverage of a calendar, the check compares checked_on with today. More than
549 days is too long. The last 60 days of that time print a warning and do not change the exit code.
A document whose covers_to has passed is history, and is skipped. Each document is named once, with
the calendars it still speaks for.

docs/VERIFICATION_CONTRACT.md says how to read a source again.

Exits 1 when a document is too old. Exits 2 when a calendar cannot be read or does not follow
schema.json.

Usage:
  python3 tools/check_stale_verifications.py
  python3 tools/check_stale_verifications.py --today 2028-07-02
"""

from __future__ import annotations

from datetime import date

from common import (
    MAX_SOURCE_AGE_DAYS,
    CannotRun,
    Report,
    calendar_files,
    dated_check_parser,
    days_until,
    load_json,
)

WARN_DAYS = 60


def main(argv: list[str] | None = None) -> int:
    args = dated_check_parser(__doc__).parse_args(argv)
    today = args.today or date.today().isoformat()
    report = Report("check_stale_verifications")
    read_on: dict[str, str] = {}  # by URL; the older day if there were two (K7 forbids it)
    citing: dict[str, list[str]] = {}
    ages: dict[str, int] = {}
    try:
        for file in calendar_files(args.root):
            try:
                calendar = load_json(args.root, file)
                for span in calendar["verification"]["coverage"]["sources"]:
                    for document in span["documents"]:
                        url, day = document["source_url"], document["checked_on"]
                        if days_until(document["covers_to"], today) < 0:
                            continue
                        read_on[url] = min(day, read_on.get(url, day))
                        ages[url] = days_until(today, read_on[url])
                        names = citing.setdefault(url, [])
                        if calendar["calendar_id"] not in names:
                            names.append(calendar["calendar_id"])
            except CannotRun as error:
                report.failed(error)
            except (KeyError, TypeError, ValueError) as error:
                report.blocked(f"{file}: $: does not follow schema.json ({type(error).__name__})")
        for url, age in sorted(ages.items(), key=lambda pair: (-pair[1], pair[0])):
            left = MAX_SOURCE_AGE_DAYS - age
            what = f"was last read on {read_on[url]}, {age} days ago, for {', '.join(citing[url])}"
            if left < 0:
                report.problem("calendars", url, f"{what}; at most {MAX_SOURCE_AGE_DAYS} are allowed. "
                               "See docs/VERIFICATION_CONTRACT.md")
            elif left <= WARN_DAYS:
                print(f"warning: calendars: {url}: {what}; read it again in {left} day(s) or less")
    except CannotRun as error:
        report.failed(error)
    return report.finish(f"{len(ages)} documents on {today}")


if __name__ == "__main__":
    raise SystemExit(main())

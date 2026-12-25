#!/usr/bin/env python3
"""Fail when a recheck_date in calendars/ has passed.

A recheck_date says by which day a doubtful value must be looked at again. Without this check
the day would pass in silence, and the doubt would stay in the registry as if it were settled.
Every recheck_date in the files of calendars/ is read, at any depth. The built file is not read,
because a date that tools/build.py adds has no recheck_date, or that of its span. The day itself
still passes. A date 14 days away or less prints a warning and does not change the exit code.

Exits 1 when a recheck_date has passed. Exits 2 when a calendar cannot be read, or holds a
recheck_date that is neither a date nor null.

Usage:
  python3 tools/check_recheck_dates.py
  python3 tools/check_recheck_dates.py --today 2027-03-02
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
    walk,
)

WARN_DAYS = 14


def main(argv: list[str] | None = None) -> int:
    args = dated_check_parser(__doc__).parse_args(argv)
    today = args.today or date.today().isoformat()
    report = Report("check_recheck_dates")
    files: list[str] = []
    count = 0
    try:
        files = calendar_files(args.root)
        for file in files:
            try:
                calendar = load_json(args.root, file)
            except CannotRun as error:
                report.failed(error)
                continue
            for path, node in walk(calendar):
                day, where = node.get("recheck_date"), f"{path}.recheck_date"
                if day is None:
                    continue
                if parse_date(day) is None:
                    report.blocked(f"{file}: {where}: {day!r} is not a YYYY-MM-DD date")
                    continue
                count += 1
                left = days_until(day, today)
                if left < 0:
                    report.problem(file, where, f"was {day}, and today is {today}")
                elif left <= WARN_DAYS:
                    print(f"warning: {file}: {where}: is {day}, in {left} day(s)")
    except CannotRun as error:
        report.failed(error)
    return report.finish(f"{len(files)} calendars, {count} recheck dates on {today}")


if __name__ == "__main__":
    raise SystemExit(main())

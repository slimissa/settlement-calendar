#!/usr/bin/env python3
"""Check that every authority.mic is a live MIC in the iso10383 snapshot.

ACTIVE and UPDATED are both live: ISO 10383 marks a MIC UPDATED when its record changed since
the last publication. EXPIRED is refused. A null MIC is allowed.

Exits 1 when a MIC is unknown or not live. Exits 2 when the snapshot or a calendar cannot be
read.

Usage:
  python3 tools/check_mic_codes.py
"""

from __future__ import annotations

from typing import Any

from common import CannotRun, Report, argument_parser, calendar_values, snapshot_statuses

SNAPSHOT = "tools/iso10383_snapshot.json"
LIVE = {"ACTIVE", "UPDATED"}


def mic(calendar: Any) -> list[tuple[str, Any]]:
    return [("$.authority.mic", calendar["authority"]["mic"])]


def main(argv: list[str] | None = None) -> int:
    root = argument_parser(__doc__).parse_args(argv).root
    report = Report("check_mic_codes")
    count = 0
    try:
        statuses = snapshot_statuses(root, SNAPSHOT, "mic")
        for file, where, code in calendar_values(root, mic, report):
            count += 1
            status = statuses.get(code)
            if status is None:
                report.problem(file, where, f"{code} is not in {SNAPSHOT}")
            elif not status & LIVE:
                report.problem(file, where, f"{code} is {', '.join(sorted(status))}, not live")
    except CannotRun as error:
        report.failed(error)
    return report.finish(f"{count} codes")


if __name__ == "__main__":
    raise SystemExit(main())

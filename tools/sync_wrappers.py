#!/usr/bin/env python3
"""Copy the data and the terms of this registry into the folder of each wrapper.

A wrapper carries its own copy of settlement_calendar.json, so that a program needs no network and
no path (ADR 0007, D40). It takes its version from its copy of VERSION. The copies are the same
bytes as the originals; COPIES lists them.

  (no option)  write every copy
  --check      compare every copy with its original; writes nothing

Exits 1 when a copy is missing or differs. Exits 2 when an original cannot be read.

Usage:
  python3 tools/sync_wrappers.py
  python3 tools/sync_wrappers.py --check
"""

from __future__ import annotations

from common import CannotRun, Report, argument_parser, read_bytes, write_file

PYTHON = "wrappers/python"
# (original, copy)
COPIES = (
    ("settlement_calendar.json", f"{PYTHON}/settlement_calendar/data/settlement_calendar.json"),
    ("VERSION", f"{PYTHON}/settlement_calendar/data/VERSION"),
    ("LICENSE", f"{PYTHON}/LICENSE"),
    ("NOTICE", f"{PYTHON}/NOTICE"),
)


def main(argv: list[str] | None = None) -> int:
    parser = argument_parser(__doc__)
    parser.add_argument("--check", action="store_true", help="compare, and write nothing")
    args = parser.parse_args(argv)
    report = Report("sync_wrappers")
    for original, copy in COPIES:
        try:
            content = read_bytes(args.root / original, original)
            if not args.check:
                write_file(args.root / copy, content)
            elif not (args.root / copy).is_file():
                report.problem(copy, "$", "is missing; run python3 tools/sync_wrappers.py")
            elif read_bytes(args.root / copy, copy) != content:
                report.problem(copy, "$", f"differs from {original}; run python3 tools/sync_wrappers.py")
        except CannotRun as error:
            report.failed(error)
    return report.finish(f"{len(COPIES)} copies")


if __name__ == "__main__":
    raise SystemExit(main())

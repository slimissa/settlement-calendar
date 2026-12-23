#!/usr/bin/env python3
"""Build settlement_calendar.json from the files in calendars/.

The built file holds "meta" (tools/registry_meta.json, with version read from VERSION) and
"calendars", sorted by calendar_id. The build reads no clock, so the same input always gives
the same bytes.

  (no option)  write settlement_calendar.json
  --check      rebuild in memory and compare byte for byte; writes nothing

Exits 1 when the committed file differs from the rebuilt one, when a calendar has no
calendar_id, or when an id appears twice. Exits 2 when a file is missing or is not JSON.
tools/validate.py checks everything else.

Usage:
  python3 tools/build.py
  python3 tools/build.py --check
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any

from common import (
    CannotRun,
    Report,
    argument_parser,
    calendar_files,
    generated_json,
    load_json,
    read_bytes,
    write_file,
)

OUTPUT = "settlement_calendar.json"
META = "tools/registry_meta.json"


def read_meta(root: Path) -> dict[str, Any]:
    meta = load_json(root, META)
    if not isinstance(meta, dict):
        raise CannotRun(f"{META}: $: is not an object")
    if "version" in meta:
        raise CannotRun(f"{META}: $.version: must not be here, because VERSION holds it")
    version = read_bytes(root / "VERSION", "VERSION").decode("utf-8", "replace").strip()
    return {**meta, "version": version}


def assemble(
    meta: dict[str, Any], calendars: Iterable[tuple[str, Any]], report: Report
) -> bytes:
    """The built file, from (file name, content) pairs in any order."""
    by_id: dict[str, tuple[str, Any]] = {}
    for file, calendar in sorted(calendars, key=lambda pair: pair[0]):
        identity = calendar.get("calendar_id") if isinstance(calendar, dict) else None
        if not isinstance(identity, str):
            report.problem(file, "$.calendar_id", "is missing or not a string")
        elif identity in by_id:
            report.problem(file, "$.calendar_id", f"{identity} is already in {by_id[identity][0]}")
        else:
            by_id[identity] = (file, calendar)
    return generated_json(
        {"meta": meta, "calendars": [by_id[identity][1] for identity in sorted(by_id)]}
    )


def main(argv: list[str] | None = None) -> int:
    parser = argument_parser(__doc__)
    parser.add_argument("--check", action="store_true", help="compare, and write nothing")
    args = parser.parse_args(argv)
    root: Path = args.root

    report = Report("build")
    calendars: list[tuple[str, Any]] = []
    try:
        for file in calendar_files(root):
            try:
                calendars.append((file, load_json(root, file)))
            except CannotRun as error:
                report.failed(error)
        built = assemble(read_meta(root), calendars, report)
        if not report.problems and not report.blockers:
            if not args.check:
                write_file(root / OUTPUT, built)
            elif read_bytes(root / OUTPUT, OUTPUT) != built:
                report.problem(OUTPUT, "$", "differs from calendars/; run python3 tools/build.py")
    except CannotRun as error:
        report.failed(error)
    return report.finish(f"{len(calendars)} calendars")


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Check the version headings of CHANGELOG.md.

Every "## " heading is "## [X.Y.Z] - YYYY-MM-DD", or "## [X.Y.Z] - unreleased" for the first one
only. Versions go down from top to bottom, with none twice, and dates never go up.

Exits 1 when a heading breaks a rule. Exits 2 when the file cannot be read or has no version
heading.

Usage:
  python3 tools/check_changelog_order.py
"""

from __future__ import annotations

from common import (
    CHANGELOG,
    UNRELEASED,
    CannotRun,
    Report,
    argument_parser,
    changelog_sections,
    parse_date,
)


def main(argv: list[str] | None = None) -> int:
    root = argument_parser(__doc__).parse_args(argv).root
    report = Report("check_changelog_order")
    count = 0
    try:
        sections = changelog_sections(root)
        count = len(sections)
        for index, section in enumerate(sections):
            where = f"line {section.line}"
            if section.state == UNRELEASED:
                if index:
                    report.problem(CHANGELOG, where, "only the first version may be unreleased")
            elif parse_date(section.state) is None:
                report.problem(CHANGELOG, where, f"{section.state} is not a YYYY-MM-DD date")
        for newer, older in zip(sections, sections[1:], strict=False):
            where = f"line {older.line}"
            if older.key >= newer.key:
                report.problem(
                    CHANGELOG, where, f"{older.version} is not lower than {newer.version} above it"
                )
            elif parse_date(newer.state) and parse_date(older.state) and older.state > newer.state:
                report.problem(
                    CHANGELOG, where, f"{older.state} is later than {newer.state} above it"
                )
    except CannotRun as error:
        report.failed(error)
    return report.finish(f"{count} versions")


if __name__ == "__main__":
    raise SystemExit(main())

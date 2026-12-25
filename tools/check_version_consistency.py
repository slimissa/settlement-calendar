#!/usr/bin/env python3
"""Check that every place that carries the version of this registry agrees with VERSION.

  settlement_calendar.json   meta.version
  registry_release.json      version, tag, and released (the changelog date of the version)
  README.md                  the newest release, in the table that tools/update_facts.py writes
  CHANGELOG.md               the first section after Unreleased is the version in VERSION

VERSION is 0.0.0 until the first release. The changelog then has the Unreleased section only.

Exits 1 when a place disagrees. Exits 2 when a file cannot be read.

Usage:
  python3 tools/check_version_consistency.py
"""

from __future__ import annotations

import re
from pathlib import Path

from common import (
    CHANGELOG,
    NOTHING_RELEASED,
    CannotRun,
    Report,
    argument_parser,
    changelog_sections,
    current_version,
    generated_block,
    load_json,
    read_text,
)

def check_changelog(root: Path, version: str, report: Report) -> str | None:
    """Return the date of the version, or None while nothing is released."""
    _, sections = changelog_sections(root)
    if version == NOTHING_RELEASED:
        if sections:
            report.problem(
                CHANGELOG, f"line {sections[0].line}",
                f"{sections[0].version} is released, but VERSION is {version}",
            )
        return None
    if not sections or sections[0].version != version:
        report.problem(CHANGELOG, "$", f"its newest version is not {version}")
        return None
    return sections[0].state


def main(argv: list[str] | None = None) -> int:
    root = argument_parser(__doc__).parse_args(argv).root
    report = Report("check_version_consistency")
    version = ""
    try:
        version = current_version(root)
        released = check_changelog(root, version, report)
        try:
            built = load_json(root, "settlement_calendar.json")["meta"]["version"]
            release = load_json(root, "registry_release.json")
            places = [
                ("settlement_calendar.json", "$.meta.version", built, version),
                ("registry_release.json", "$.version", release["version"], version),
                ("registry_release.json", "$.tag", release["tag"], f"v{version}"),
                ("registry_release.json", "$.released", release["released"], released),
            ]
        except (KeyError, TypeError) as error:
            raise CannotRun(f"a generated file has no {error}") from error
        text = read_text(root, "README.md")
        start, end = generated_block("README.md", text)
        row = re.search(r"^\| Newest release \| (\S+) \|$", text[start:end], flags=re.MULTILINE)
        places.append(("README.md", "Newest release", row[1] if row else None, version))
        for file, where, value, expected in places:
            if value != expected:
                report.problem(file, where, f"is {value}, not {expected}")
    except CannotRun as error:
        report.failed(error)
    return report.finish(f"v{version}")


if __name__ == "__main__":
    raise SystemExit(main())

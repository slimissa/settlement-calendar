#!/usr/bin/env python3
"""Check that every place that carries the version of this registry agrees with VERSION.

  settlement_calendar.json   meta.version
  registry_release.json      version, tag, and released (the changelog date of the version)
  README.md                  every "as of vX.Y.Z", with at least one
  CHANGELOG.md               the first section is the version in VERSION with its date, or the
                             next version, marked unreleased, above it

VERSION is 0.0.0 until the first release. The changelog then starts with the next version, and
has no section for 0.0.0.

Exits 1 when a place disagrees. Exits 2 when a file cannot be read.

Usage:
  python3 tools/check_version_consistency.py
"""

from __future__ import annotations

import re
from pathlib import Path

from common import (
    CHANGELOG,
    UNRELEASED,
    CannotRun,
    Report,
    argument_parser,
    changelog_sections,
    load_json,
    read_text,
)

NOTHING_RELEASED = "0.0.0"


def check_changelog(root: Path, version: str, report: Report) -> str | None:
    """Return the date of the version, or None while nothing is released."""
    sections = changelog_sections(root)
    if sections[0].state == UNRELEASED:
        if sections[0].key <= tuple(int(part) for part in version.split(".")):
            report.problem(
                CHANGELOG, f"line {sections[0].line}",
                f"{sections[0].version} is unreleased, but VERSION is already {version}",
            )
            return None
        sections = sections[1:]
    if version == NOTHING_RELEASED:
        if sections:
            report.problem(
                CHANGELOG, f"line {sections[0].line}",
                f"{sections[0].version} is released, but VERSION is {version}",
            )
        return None
    if not sections or sections[0].version != version:
        report.problem(CHANGELOG, "$", f"its newest released version is not {version}")
        return None
    return sections[0].state


def main(argv: list[str] | None = None) -> int:
    root = argument_parser(__doc__).parse_args(argv).root
    report = Report("check_version_consistency")
    version = ""
    try:
        version = read_text(root, "VERSION").strip()
        if not re.fullmatch(r"\d+\.\d+\.\d+", version):
            raise CannotRun(f"VERSION: $: {version!r} is not X.Y.Z")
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
        quoted = re.findall(r"\bas of v(\d+\.\d+\.\d+)", read_text(root, "README.md"))
        if not quoted:
            report.problem("README.md", "$", "does not say 'as of vX.Y.Z'")
        places += [("README.md", "as of", value, version) for value in quoted]
        for file, where, value, expected in places:
            if value != expected:
                report.problem(file, where, f"is {value}, not {expected}")
    except CannotRun as error:
        report.failed(error)
    return report.finish(f"v{version}")


if __name__ == "__main__":
    raise SystemExit(main())

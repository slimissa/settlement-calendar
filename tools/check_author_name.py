#!/usr/bin/env python3
"""Check that the public documents use one author name (control directive DIR-004).

The registry's author is named as in the README. An older name must not come back. It is looked
for in capitals, as a word of its own, in every file git tracks and every new file it does not
ignore. The word is built from two parts here, so that this file does not find itself.

ALLOWED lists the files that must keep the old name, such as a vendored file, each with a reason.
An entry that no longer matches anything is a problem, so that the list cannot grow stale.

Exits 1 when a file holds the old name or an ALLOWED entry matches nothing. Exits 2 when git
cannot list the files, or when there is no file to read.

Usage:
  python3 tools/check_author_name.py
"""

from __future__ import annotations

import re

from common import CannotRun, Report, argument_parser, read_bytes, repository_files

OLD_NAME = "LA" + "SS"
PATTERN = re.compile(rb"(?<![A-Za-z0-9_])" + OLD_NAME.encode() + rb"(?![A-Za-z0-9_])")
ALLOWED: tuple[tuple[str, str], ...] = ()  # (file, reason)


def main(argv: list[str] | None = None) -> int:
    root = argument_parser(__doc__).parse_args(argv).root
    report = Report("check_author_name")
    files: list[str] = []
    unused = {file for file, _ in ALLOWED}
    try:
        files = repository_files(root)
        if not files:
            raise CannotRun(f"{root.name}: $: has no file to read")
        for name in files:
            for number, line in enumerate(read_bytes(root / name, name).split(b"\n"), 1):
                if PATTERN.search(line) is None:
                    continue
                if name in (file for file, _ in ALLOWED):
                    unused.discard(name)
                else:
                    report.problem(name, f"line {number}", "holds the author's old name")
        for name in sorted(unused):
            report.problem(name, "$", "is in ALLOWED, but does not hold the old name")
    except CannotRun as error:
        report.failed(error)
    return report.finish(f"{len(files)} files")


if __name__ == "__main__":
    raise SystemExit(main())

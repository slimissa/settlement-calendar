#!/usr/bin/env python3
"""Check that every rule cited in the documents and scripts exists.

docs/rules.md is the index of this repository's rules, E1 to E8 and H1 to H10. A bare id, or one
with this repository's prefix (sc/), must have a row there. A rule of another repository is cited
with that repository's prefix, and only the shape of the id is checked, because this tool never
reads another repository.

Read: every text file under docs/ and scripts/, and CONTRIBUTING.md.

Exits 1 when a citation does not resolve, a prefix is unknown, or docs/rules.md has a row twice.
Exits 2 when docs/rules.md cannot be read or has no row.

Usage:
  python3 tools/check_rules_refs.py
"""

from __future__ import annotations

import re

from common import CannotRun, Report, argument_parser, read_text, repository_files

INDEX = "docs/rules.md"
OWN = "sc"
OTHERS = {"3166", "4217", "10383", "ec", "fc"}
RULE = r"[EH]\d+[a-d]?"
ROW = re.compile(rf"^\| \[?({RULE})\]?[ (]", re.MULTILINE)
CITATION = re.compile(rf"(?:\b([A-Za-z0-9]+)/)?(?<![\w-])({RULE})\b")


def main(argv: list[str] | None = None) -> int:
    root = argument_parser(__doc__).parse_args(argv).root
    report = Report("check_rules_refs")
    count = 0
    try:
        ids = ROW.findall(read_text(root, INDEX))
        if not ids:
            raise CannotRun(f"{INDEX}: $: has no rule in its table")
        for rule in sorted({rule for rule in ids if ids.count(rule) > 1}):
            report.problem(INDEX, "$", f"{rule} has more than one row")
        for name in repository_files(root):
            if not name.startswith(("docs/", "scripts/")) and name != "CONTRIBUTING.md":
                continue
            if name.endswith(".json") or name == INDEX:
                continue
            for number, line in enumerate(read_text(root, name).split("\n"), 1):
                for match in CITATION.finditer(line):
                    count += 1
                    prefix, rule = match[1], match[2]
                    if prefix in (None, OWN):
                        if rule not in ids:
                            report.problem(name, f"line {number}", f"{match[0]} is not in {INDEX}")
                    elif prefix not in OTHERS:
                        report.problem(name, f"line {number}", f"{match[0]}: unknown repository")
    except CannotRun as error:
        report.failed(error)
    return report.finish(f"{count} citations")


if __name__ == "__main__":
    raise SystemExit(main())

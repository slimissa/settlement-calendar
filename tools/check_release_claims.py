#!/usr/bin/env python3
"""Check that the repository holds what the changelog says one version delivers.

tools/release_claims.json maps a version to its claims. A claim is one of:

  {"file": "a"}                    the file exists
  {"file": "a", "contains": "x"}   the file exists and contains the text
  {"file": "a", "absent": "x"}     the file exists and does not contain the text

Without an argument, the check reads the claims of the first version in CHANGELOG.md.
scripts/release.sh names the version. Claims describe a tree at its release, so the claims of
older versions are kept and not checked.

Exits 1 when a claim is false or malformed, and when the version has no claim. Exits 2 when a
file it needs cannot be read.

Usage:
  python3 tools/check_release_claims.py
  python3 tools/check_release_claims.py 0.1.0
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from common import (
    CannotRun,
    Report,
    argument_parser,
    changelog_sections,
    load_json,
    read_text,
)

CLAIMS = "tools/release_claims.json"
SHAPES = ({"file"}, {"file", "contains"}, {"file", "absent"})


def problem_with(root: Path, claim: Any) -> str | None:
    if not isinstance(claim, dict) or set(claim) not in SHAPES:
        return "is not {file}, {file, contains} or {file, absent}"
    if not all(isinstance(value, str) and value for value in claim.values()):
        return "holds a value that is not a non-empty string"
    if not (root / claim["file"]).is_file():
        return f"{claim['file']} does not exist"
    if "contains" in claim and claim["contains"] not in read_text(root, claim["file"]):
        return f"{claim['file']} does not contain {claim['contains']!r}"
    if "absent" in claim and claim["absent"] in read_text(root, claim["file"]):
        return f"{claim['file']} contains {claim['absent']!r}"
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argument_parser(__doc__)
    parser.add_argument("version", nargs="?", help="the version to check (default: the newest)")
    args = parser.parse_args(argv)
    report = Report("check_release_claims")
    version = args.version
    claims: Any = []
    try:
        if version is None:
            version = changelog_sections(args.root)[0].version
        manifest = load_json(args.root, CLAIMS)
        if not isinstance(manifest, dict):
            raise CannotRun(f"{CLAIMS}: $: is not an object")
        claims = manifest.get(version)
        if not isinstance(claims, list) or not claims:
            report.problem(CLAIMS, f"$['{version}']", "holds no claim")
            claims = []
        for index, claim in enumerate(claims):
            problem = problem_with(args.root, claim)
            if problem is not None:
                report.problem(CLAIMS, f"$['{version}'][{index}]", problem)
    except CannotRun as error:
        report.failed(error)
    return report.finish(f"{len(claims)} claims for {version}")


if __name__ == "__main__":
    raise SystemExit(main())

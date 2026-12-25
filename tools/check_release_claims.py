#!/usr/bin/env python3
"""Check that the repository holds what the changelog says one version delivers.

tools/release_claims.json maps a version to its claims. A claim is one of:

  {"file": "a"}                    the file exists
  {"file": "a", "contains": "x"}   the file exists and contains the text
  {"file": "a", "absent": "x"}     the file exists and does not contain the text

Without an argument, the check follows D23 (ADR 0004):

  a version above VERSION      pending: its claims are compared with the files on every run,
                               because a claim is true of the tree it is committed with (H6c)
  the version in VERSION       compared with the files while "## [Unreleased]" is empty, that is,
                               while the tree still is the release; after that a change may rightly
                               break them, so only their form is checked
  an older version             kept, and not checked

With an argument, the claims of that version are compared with the files. scripts/release.sh uses
it for the version it releases.

Exits 1 when a claim is false or malformed, when a key is not X.Y.Z, and when the version asked
for or the one in VERSION has no claim. Exits 2 when a file it needs cannot be read.

Usage:
  python3 tools/check_release_claims.py
  python3 tools/check_release_claims.py 0.1.0
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from common import (
    NOTHING_RELEASED,
    CannotRun,
    Report,
    Version,
    argument_parser,
    changelog_sections,
    current_version,
    load_json,
    parse_version,
    read_text,
)

CLAIMS = "tools/release_claims.json"
SHAPES = ({"file"}, {"file", "contains"}, {"file", "absent"})


def malformed(claim: Any) -> str | None:
    if not isinstance(claim, dict) or set(claim) not in SHAPES:
        return "is not {file}, {file, contains} or {file, absent}"
    if not all(isinstance(value, str) and value for value in claim.values()):
        return "holds a value that is not a non-empty string"
    return None


def false_claim(root: Path, claim: dict[str, str]) -> str | None:
    if not (root / claim["file"]).is_file():
        return f"{claim['file']} does not exist"
    if "contains" in claim and claim["contains"] not in read_text(root, claim["file"]):
        return f"{claim['file']} does not contain {claim['contains']!r}"
    if "absent" in claim and claim["absent"] in read_text(root, claim["file"]):
        return f"{claim['file']} contains {claim['absent']!r}"
    return None


def check_version(root: Path, manifest: dict[str, Any], version: str, compare: bool,
                  report: Report) -> str:
    """Check the claims of one version, and say in words what was done."""
    claims = manifest.get(version)
    if not isinstance(claims, list) or not claims:
        report.problem(CLAIMS, f"$['{version}']", "holds no claim")
        claims = []
    for index, claim in enumerate(claims):
        problem = malformed(claim)
        if problem is None and compare:
            problem = false_claim(root, claim)
        if problem is not None:
            report.problem(CLAIMS, f"$['{version}'][{index}]", problem)
    how = "compared with the files" if compare else "checked for form only"
    return f"{version}: {len(claims)} claims {how}"


def plan(root: Path, manifest: dict[str, Any], report: Report) -> list[tuple[str, bool]]:
    """(version, whether its claims are compared with the files), newest first."""
    current = current_version(root)
    pending: list[Version] = []
    for text in manifest:
        version = parse_version(text)
        if version is None:
            report.problem(CLAIMS, "$", f"the key {text!r} is not X.Y.Z")
        elif version > (parse_version(current) or ()):
            pending.append(version)
    found = [(".".join(map(str, version)), True) for version in sorted(pending, reverse=True)]
    if current != NOTHING_RELEASED:
        unreleased, _ = changelog_sections(root)
        found.append((current, not unreleased.has_text))
    if not found:
        report.problem(CLAIMS, "$", "holds no claim for a version above VERSION")
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argument_parser(__doc__)
    parser.add_argument("version", nargs="?", help="compare the claims of this version")
    args = parser.parse_args(argv)
    report = Report("check_release_claims")
    done: list[str] = []
    try:
        manifest = load_json(args.root, CLAIMS)
        if not isinstance(manifest, dict):
            raise CannotRun(f"{CLAIMS}: $: is not an object")
        versions = [(args.version, True)] if args.version else plan(args.root, manifest, report)
        done = [check_version(args.root, manifest, *entry, report) for entry in versions]
    except CannotRun as error:
        report.failed(error)
    return report.finish("; ".join(done))


if __name__ == "__main__":
    raise SystemExit(main())

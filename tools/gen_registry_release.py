#!/usr/bin/env python3
"""Write registry_release.json: what one release of this registry holds.

This is item CC-1 of qlf-sentinel's client contract, and the only list of checksums (ADR 0002,
D13). It names every shipped file with its size and SHA-256, the counts of docs/facts.json, and
every vendored file with its version and review date.

commit and tag_object are always null: the file is inside the release commit, so it cannot hold
that commit's hash. docs/v<version>-verification.md records both. released is the date in the
changelog heading of the version in VERSION, or null when there is none.

  (no option)  write registry_release.json
  --check      build it again and compare byte for byte; writes nothing

Exits 1 when the committed file differs, when it breaks registry_release.schema.json, and when a
vendored file is not the one its .meta.json describes. Exits 2 when an input cannot be read.

Usage:
  python3 tools/gen_registry_release.py
  python3 tools/gen_registry_release.py --check
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import jsonschema
from common import (
    UNRELEASED,
    CannotRun,
    Report,
    argument_parser,
    changelog_sections,
    generated_json,
    load_json,
    read_bytes,
    read_text,
    sha256,
    vendored_metas,
    write_file,
)

OUTPUT = "registry_release.json"
SCHEMA = "registry_release.schema.json"
REGISTRY = "settlement-calendar"
# Layer 1 is the source of truth and its schema. Exports and wrapper copies will be 2 and 3.
FILES = {"schema.json": 1, "settlement_calendar.json": 1}


def shipped_file(root: Path, path: str, layer: int) -> dict[str, Any]:
    content = read_bytes(root / path, path)
    return {"path": path, "layer": layer, "bytes": len(content), "sha256": sha256(content)}


def release_date(root: Path, version: str) -> str | None:
    for section in changelog_sections(root):
        if section.version == version and section.state != UNRELEASED:
            return section.state
    return None


def vendor(root: Path, file: str, meta_file: str, meta: dict[str, Any],
           report: Report) -> dict[str, Any]:
    digest = sha256(read_bytes(root / file, file))
    if meta.get("snapshot_sha256") != digest:
        report.problem(file, "$", f"has SHA-256 {digest}, which is not the one in {meta_file}")
    return {
        "name": meta.get("source"),
        "source_version": meta.get("source_version"),
        "vendored_at": meta.get("vendored_at"),
        "review_by": meta.get("review_by"),
        "file": file,
        "sha256": digest,
    }


def build_release(root: Path, report: Report) -> dict[str, Any]:
    version = read_text(root, "VERSION").strip()
    schema_version = load_json(root, "tools/registry_meta.json").get("schema_version")
    return {
        "registry": REGISTRY,
        "version": version,
        "schema_version": schema_version,
        "tag": f"v{version}",
        "released": release_date(root, version),
        "commit": None,
        "tag_object": None,
        "distribution": "source-only",
        "files": [shipped_file(root, path, layer) for path, layer in sorted(FILES.items())],
        "counts": load_json(root, "docs/facts.json"),
        "vendors": [vendor(root, *entry, report) for entry in vendored_metas(root)],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argument_parser(__doc__)
    parser.add_argument("--check", action="store_true", help="compare, and write nothing")
    args = parser.parse_args(argv)
    root: Path = args.root
    report = Report("gen_registry_release")
    release: dict[str, Any] = {}
    try:
        release = build_release(root, report)
        validator = jsonschema.Draft7Validator(
            load_json(root, SCHEMA), format_checker=jsonschema.Draft7Validator.FORMAT_CHECKER
        )
        for error in validator.iter_errors(release):
            report.problem(OUTPUT, error.json_path, error.message)
        content = generated_json(release)
        if args.check:
            if read_bytes(root / OUTPUT, OUTPUT) != content:
                report.problem(
                    OUTPUT, "$", "is not current; run python3 tools/gen_registry_release.py"
                )
        elif not report.problems:
            write_file(root / OUTPUT, content)
    except CannotRun as error:
        report.failed(error)
    return report.finish(f"v{release.get('version')}")


if __name__ == "__main__":
    raise SystemExit(main())

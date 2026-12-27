#!/usr/bin/env python3
"""Write and check registry_release.json: what one release of this registry holds.

This is item CC-1 of qlf-sentinel's client contract, and the only list of checksums (ADR 0002,
D13). It names every file a user relies on with its size and SHA-256, the counts of
docs/facts.json, and every vendored file with its version and review date. The format is shared
with fin-conventions (ADR 0004, D21).

The manifest describes a release, so only scripts/release.sh writes it (D22). Between two releases
the committed file is the one of the newest release, and the working tree has moved on: --check
then fails, and does not belong in `make gate`.

  (no option)         write registry_release.json from the working tree
  --check             build it again from the working tree and compare byte for byte
  --check-tag vX.Y.Z  read the manifest, its schema and every file it lists from that tag, never
                      from the working tree, and compare their sizes and hashes
  --check-newest-tag  the same for the highest vX.Y.Z tag; passes when there is no release yet

Exits 1 when something differs, when the manifest breaks its schema, when the version in VERSION
has no date in CHANGELOG.md, and when a vendored file is not the one its .meta.json describes.
Exits 2 when an input or the tag cannot be read, and when --check-newest-tag runs in a shallow
clone, where a release could be missed.

Usage:
  python3 tools/gen_registry_release.py --check-tag v1.2.3
  python3 tools/gen_registry_release.py --check-newest-tag
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import jsonschema
from common import (
    CHANGELOG,
    CannotRun,
    Report,
    argument_parser,
    changelog_sections,
    generated_json,
    load_json,
    parse_json,
    parse_version,
    read_bytes,
    read_text,
    release_versions,
    run_git,
    sha256,
    vendored_metas,
    write_file,
)

OUTPUT = "registry_release.json"
SCHEMA = "registry_release.schema.json"
REGISTRY = "settlement-calendar"
# What a user relies on. Layer 1 is the source of truth and its schema; exports and wrapper copies
# will be 2 and 3. The other files explain the data or its terms, and have no layer.
FILES = {
    "schema.json": 1,
    "schema/built.schema.json": 1,
    "settlement_calendar.json": 1,
    SCHEMA: None,
    "docs/DIVERGENCE.md": None,
    "docs/VERIFICATION_CONTRACT.md": None,
    "docs/built_format.md": None,
    "docs/query_semantics.md": None,
    "docs/source-notes.md": None,
    "LICENSE": None,
    "NOTICE": None,
    "VERSION": None,
    # What a wrapper is made of. Its copies of the files above are not listed again.
    **{f"wrappers/python/{name}": None for name in (
        "README.md",
        "pyproject.toml",
        "settlement_calendar/__init__.py",
        "settlement_calendar/_answers.py",
        "settlement_calendar/_errors.py",
        "settlement_calendar/_registry.py",
        "settlement_calendar/py.typed",
    )},
    # The questions and answers that every wrapper shares, and that other registries test against.
    **{f"tests/fixtures/queries/{name}.json": None for name in ("cases", "registry", "steps")},
}


def shipped_file(root: Path, path: str, layer: int | None) -> dict[str, Any]:
    content = read_bytes(root / path, path)
    entry = {"path": path, "bytes": len(content), "sha256": sha256(content)}
    return entry if layer is None else {**entry, "layer": layer}


def release_date(root: Path, version: str) -> str | None:
    _, sections = changelog_sections(root)
    for section in sections:
        if section.version == version:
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


def schema_problems(where: str, release: Any, schema: Any, report: Report) -> None:
    try:
        jsonschema.Draft7Validator.check_schema(schema)
    except jsonschema.SchemaError as error:
        raise CannotRun(f"{SCHEMA}: $: is not a usable schema") from error
    validator = jsonschema.Draft7Validator(
        schema, format_checker=jsonschema.Draft7Validator.FORMAT_CHECKER
    )
    for error in validator.iter_errors(release):
        report.problem(where, error.json_path, error.message)


def build_release(root: Path, report: Report) -> dict[str, Any]:
    """The manifest of the working tree."""
    version = read_text(root, "VERSION").strip()
    released = release_date(root, version)
    if released is None:
        report.problem(CHANGELOG, "$", f"has no dated section for {version}, the one in VERSION")
    release = {
        "registry": REGISTRY,
        "version": version,
        "schema_version": load_json(root, "tools/registry_meta.json").get("schema_version"),
        "released": released,
        "tag": f"v{version}",
        "files": [shipped_file(root, path, layer) for path, layer in sorted(FILES.items())],
        "counts": load_json(root, "docs/facts.json"),
        "vendors": [vendor(root, *entry, report) for entry in vendored_metas(root)],
    }
    if released is not None:
        schema_problems(OUTPUT, release, load_json(root, SCHEMA), report)
    return release


def check_tag(root: Path, tag: str, report: Report) -> str:
    """Check a release from its tag alone, by the schema that the tag holds."""
    commit = f"refs/tags/{tag}"
    listing = run_git(["ls-tree", "-r", "-z", "--name-only", commit], root)
    present = set(listing.decode("utf-8").split("\0")[:-1])

    def read(name: str) -> bytes:
        return run_git(["show", f"{commit}:{name}"], root)

    before = len(report.problems)
    for name in (OUTPUT, SCHEMA):
        if name not in present:
            report.problem(tag, name, "is not in the release")
    if len(report.problems) > before:
        return tag
    release = parse_json(read(OUTPUT), OUTPUT)
    schema_problems(f"{tag}: {OUTPUT}", release, parse_json(read(SCHEMA), SCHEMA), report)
    if len(report.problems) > before:
        return tag
    if (f"v{release['version']}", release["tag"]) != (tag, tag):
        report.problem(
            tag, OUTPUT, f"describes version {release['version']} and tag {release['tag']}"
        )
    for entry in release["files"]:
        name = entry["path"]
        if name not in present:
            report.problem(tag, name, "is listed but not in the release")
            continue
        content = read(name)
        if len(content) != entry["bytes"]:
            report.problem(tag, name, f"has {len(content)} bytes, not {entry['bytes']}")
        if sha256(content) != entry["sha256"]:
            report.problem(tag, name, f"has SHA-256 {sha256(content)}, not {entry['sha256']}")
    return f"{tag}, {len(release['files'])} files read from the tag"


def newest_tag(root: Path) -> str | None:
    """The highest version, which is not always the tag made last."""
    if run_git(["rev-parse", "--is-shallow-repository"], root).strip() != b"false":
        raise CannotRun("git: $: this clone is shallow, so a release tag could be missing")
    names = run_git(["tag", "--list"], root).decode("utf-8", "replace").splitlines()
    versions = release_versions(names)
    return "v" + ".".join(str(part) for part in max(versions)) if versions else None


def tag_argument(text: str) -> str:
    if not text.startswith("v") or parse_version(text[1:]) is None:
        raise argparse.ArgumentTypeError(f"{text!r} is not a tag such as v1.2.3")
    return text


def run(args: argparse.Namespace, report: Report) -> str:
    """Do what the arguments ask, and return the text of the summary line."""
    root: Path = args.root
    if args.check_tag or args.check_newest_tag:
        tag = args.check_tag or newest_tag(root)
        if tag is None:
            return "no vX.Y.Z tag exists, so there is no release to check"
        return check_tag(root, tag, report)
    release = build_release(root, report)
    content = generated_json(release)
    if args.check:
        if read_bytes(root / OUTPUT, OUTPUT) != content:
            report.problem(
                OUTPUT, "$", "is not the manifest of this tree; only scripts/release.sh writes it"
            )
    elif not report.problems:
        write_file(root / OUTPUT, content)
    return f"v{release['version']}, {len(release['files'])} files"


def main(argv: list[str] | None = None) -> int:
    parser = argument_parser(__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="compare it with the working tree")
    mode.add_argument("--check-tag", type=tag_argument, metavar="vX.Y.Z", help="check one release")
    mode.add_argument("--check-newest-tag", action="store_true", help="check the newest release")
    args = parser.parse_args(argv)
    report = Report("gen_registry_release")
    done = ""
    try:
        done = run(args, report)
    except CannotRun as error:
        report.failed(error)
    return report.finish(done)


if __name__ == "__main__":
    raise SystemExit(main())

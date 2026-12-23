#!/usr/bin/env python3
"""Vendor the FpML code lists that calendars refer to.

Each entry of UNIVERSES below gives two files in tools/fpml/: <name>.json with the codes, and
<name>.meta.json with their provenance. Only codes and provenance are kept, never the FpML
files or their descriptions. This tool reads local files and never uses the network.

  --write --schemes-zip <path> --date YYYY-MM-DD
           verify the archive and its member against the pinned hashes, read the member in
           memory, and write the files
  --check  works without the archive: the files are exactly those declared, each code list has
           the expected number of sorted, unique codes, and each meta file is exactly what
           --write gives for that code list

Exits 1 on a wrong hash, a wrong count, a scheme with another identity, and a missing,
undeclared or changed file. Exits 2 when the archive, a member or a JSON file cannot be read.

Usage:
  python3 tools/vendor_fpml.py --check
  python3 tools/vendor_fpml.py --write --schemes-zip codelist.zip --date 2026-12-23
"""

from __future__ import annotations

import io
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from common import (
    CannotRun,
    Report,
    argument_parser,
    date_argument,
    generated_json,
    parse_date,
    parse_json,
    read_bytes,
    sha256,
    write_file,
)

DIRECTORY = "tools/fpml"
REVIEW_BY = "2027-03-01"
REFRESH_CADENCE = "quarterly"


class ExtractionProblem(Exception):
    """The file was read, but does not hold what the table below says it holds."""


@dataclass(frozen=True)
class Source:
    """One member of one archive."""

    archive_sha256: str
    member: str
    member_sha256: str
    version: str
    version_label: str
    publication_date: str
    url: str


@dataclass(frozen=True)
class Universe:
    """One code list: a coding scheme, named by its canonical URI."""

    name: str
    source: Source
    canonical_uri: str
    count: int

    @property
    def file(self) -> str:
        return f"{DIRECTORY}/{self.name}.json"

    @property
    def meta(self) -> str:
        return f"{DIRECTORY}/{self.name}.meta.json"


UNIVERSES = (
    Universe(
        "business_center",
        Source(
            archive_sha256="deed896957431b6b6bcb43877a395c5ebac70eb37791cb59b56c8072c3a5488b",
            member="codelist/business-center-9-4.xml",
            member_sha256="43289dbefcbb6725b4eef035be8c07710195ef0179d7c47c5cd3182bbadfd97e",
            version="9.4.0",
            version_label="9-4",
            publication_date="2025-04-25",
            url="https://www.fpml.org/spec/coding-scheme/codelist.zip",
        ),
        "http://www.fpml.org/coding-scheme/business-center",
        212,
    ),
)


def parse_xml(content: bytes, name: str) -> ET.Element:
    try:
        return ET.fromstring(content)
    except ET.ParseError as error:
        raise CannotRun(f"{name}: $: not well-formed XML ({error})") from error


def scheme_codes(root: ET.Element, universe: Universe) -> list[str]:
    """The codes of a genericode scheme, after checking the scheme's identity."""
    publication = "{http://www.fpml.org/coding-scheme/documentation}publicationDate"
    for label, path, expected in (
        ("canonical URI", "Identification/CanonicalUri", universe.canonical_uri),
        ("version", "Identification/Version", universe.source.version_label),
        (
            "publication date",
            f"Annotation/Description/{publication}",
            universe.source.publication_date,
        ),
    ):
        actual = (root.findtext(path) or "").strip()
        if actual != expected:
            raise ExtractionProblem(f"the scheme's {label} is {actual!r}, not {expected!r}")
    columns = [column.get("Id") for column in root.findall("ColumnSet/Column")]
    if columns[:1] != ["Code"]:
        raise ExtractionProblem("the first column is not Code")
    return [
        (row.findtext("Value/SimpleValue") or "").strip()
        for row in root.findall("SimpleCodeList/Row")
    ]


def list_problems(codes: Any, universe: Universe) -> list[str]:
    """What is wrong with a code list, whether just extracted or committed."""
    if not isinstance(codes, list) or not all(isinstance(c, str) and c.strip() for c in codes):
        return ["is not a list of non-empty strings"]
    problems = []
    if len(codes) != universe.count:
        problems.append(f"has {len(codes)} codes, not {universe.count}")
    if len(set(codes)) != len(codes):
        problems.append("holds a code twice")
    if codes != sorted(codes):
        problems.append("is not sorted")
    return problems


def meta_file(universe: Universe, snapshot: bytes, vendored_at: str) -> bytes:
    source = universe.source
    meta = {
        "source": "FpML",
        "source_version": source.version,
        "source_version_label": source.version_label,
        "canonical_uri": universe.canonical_uri,
        "publication_date": source.publication_date,
        "source_url": source.url,
        "source_file": source.member,
        "source_sha256": source.member_sha256,
        "archive_sha256": source.archive_sha256,
        "snapshot_sha256": sha256(snapshot),
        "licence": "FpML Public License 3.0",
        "licensor": "International Swaps and Derivatives Association, Inc.",
        "vendored_at": vendored_at,
        "review_by": REVIEW_BY,
        "refresh_cadence": REFRESH_CADENCE,
    }
    return generated_json({"meta": meta})


def read_member(path: Path, source: Source, report: Report) -> bytes | None:
    """The verified member, or None after reporting a wrong hash. Nothing is extracted to disk."""
    archive = read_bytes(path, path.name)
    if sha256(archive) != source.archive_sha256:
        report.problem(
            path.name, "$", f"SHA-256 is {sha256(archive)}, not {source.archive_sha256}"
        )
        return None
    try:
        with zipfile.ZipFile(io.BytesIO(archive)) as opened:
            member = opened.read(source.member)
    except (zipfile.BadZipFile, KeyError, RuntimeError, NotImplementedError) as error:
        raise CannotRun(f"{path.name}: {source.member}: cannot read the member ({error})") from error
    if sha256(member) != source.member_sha256:
        report.problem(
            path.name, source.member, f"SHA-256 is {sha256(member)}, not {source.member_sha256}"
        )
        return None
    return member


def write(args: Any, universes: tuple[Universe, ...], report: Report) -> None:
    """Extract everything first, and write only when nothing is wrong."""
    files: dict[str, bytes] = {}
    for universe in universes:
        source = universe.source
        member = read_member(args.schemes_zip, source, report)
        if member is None:
            continue
        try:
            codes = sorted(scheme_codes(parse_xml(member, source.member), universe))
        except ExtractionProblem as error:
            report.problem(source.member, universe.canonical_uri, str(error))
            continue
        for problem in list_problems(codes, universe):
            report.problem(source.member, universe.canonical_uri, problem)
        snapshot = generated_json({"codes": codes})
        files[universe.file] = snapshot
        files[universe.meta] = meta_file(universe, snapshot, args.date)
    if not report.problems:
        for name, content in files.items():
            write_file(args.root / name, content)


def check(root: Path, universes: tuple[Universe, ...], report: Report) -> None:
    declared = {name for universe in universes for name in (universe.file, universe.meta)}
    directory = root / DIRECTORY
    present = {p.relative_to(root).as_posix() for p in directory.rglob("*") if not p.is_dir()}
    for name in sorted(declared - present):
        report.problem(name, "$", "is missing")
    for name in sorted(present - declared):
        report.problem(name, "$", "is not declared in tools/vendor_fpml.py")
    for universe in universes:
        if not {universe.file, universe.meta} <= present:
            continue
        try:
            snapshot = read_bytes(root / universe.file, universe.file)
            meta_bytes = read_bytes(root / universe.meta, universe.meta)
            data = parse_json(snapshot, universe.file)
            document = parse_json(meta_bytes, universe.meta)
        except CannotRun as error:
            report.failed(error)
            continue
        codes = data.get("codes") if isinstance(data, dict) else None
        problems = list_problems(codes, universe)
        for problem in problems:
            report.problem(universe.file, "$.codes", problem)
        if not problems and snapshot != generated_json({"codes": codes}):
            report.problem(universe.file, "$", "is not in the generated layout")
        meta = document.get("meta") if isinstance(document, dict) else None
        meta = meta if isinstance(meta, dict) else {}
        if meta.get("snapshot_sha256") != sha256(snapshot):
            report.problem(
                universe.meta, "$.meta.snapshot_sha256", f"does not match {universe.file}"
            )
        elif parse_date(meta.get("vendored_at")) is None:
            report.problem(universe.meta, "$.meta.vendored_at", "is missing or not a date")
        elif meta_bytes != meta_file(universe, snapshot, meta["vendored_at"]):
            report.problem(universe.meta, "$", "differs from the table in tools/vendor_fpml.py")


def main(argv: list[str] | None = None, universes: tuple[Universe, ...] = UNIVERSES) -> int:
    parser = argument_parser(__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="read the archive and write")
    mode.add_argument("--check", action="store_true", help="check offline, and write nothing")
    parser.add_argument("--schemes-zip", type=Path, help="the FpML coding-schemes archive")
    parser.add_argument("--date", type=date_argument, help="vendored_at, required with --write")
    args = parser.parse_args(argv)
    inputs = (args.schemes_zip, args.date)
    if args.write and None in inputs:
        parser.error("--write requires --schemes-zip and --date")
    if args.check and inputs != (None, None):
        parser.error("--check takes no archive and no date")

    report = Report("vendor_fpml")
    try:
        if args.write:
            write(args, universes, report)
        else:
            check(args.root, universes, report)
    except CannotRun as error:
        report.failed(error)
    total = sum(universe.count for universe in universes)
    done = "wrote" if args.write else "checked"
    return report.finish(f"{done} {len(universes)} code list, {total} codes")


if __name__ == "__main__":
    raise SystemExit(main())

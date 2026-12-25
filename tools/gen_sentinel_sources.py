#!/usr/bin/env python3
"""Write tools/sentinel_sources.json: every address this registry is built from.

This is item CC-4 of qlf-sentinel's client contract. The file has one entry per distinct URL in
the vendored .meta.json files, in the citations of calendars/ and in the sources of the withdrawn
predictions:

  id       a stable name: the vendored source, or "authority-" and a short hash of the URL
  url      the address
  kind     registry (a sibling registry), coding_scheme (FpML), contract (a schema this
           registry must satisfy) or authority (a document a calendar or an exception cites)
  used_by  the files that cite it

The files of calendars/ are read, not the built file: a date that tools/build.py generates
has the citation of its rule or of a document of its span, which is already there.

  (no option)  write tools/sentinel_sources.json
  --check      build it again and compare byte for byte; writes nothing

Exits 1 when the committed file differs. Exits 2 when an input cannot be read.

Usage:
  python3 tools/gen_sentinel_sources.py
  python3 tools/gen_sentinel_sources.py --check
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from common import (
    CannotRun,
    Report,
    argument_parser,
    calendar_files,
    generated_json,
    load_json,
    read_bytes,
    sha256,
    vendored_metas,
    walk,
    write_file,
)
from predict import EXCEPTIONS

OUTPUT = "tools/sentinel_sources.json"


def vendored_kind(file: str) -> str:
    if file.startswith("tools/fpml/"):
        return "coding_scheme"
    return "contract" if file.endswith(".schema.json") else "registry"


def build_sources(root: Path) -> list[dict[str, Any]]:
    sources: dict[str, dict[str, Any]] = {}

    def add(url: Any, identity: str, kind: str, file: str) -> None:
        if not isinstance(url, str):
            raise CannotRun(f"{file}: $: a source_url is not a string")
        entry = sources.setdefault(url, {"id": identity, "url": url, "kind": kind, "used_by": []})
        if file not in entry["used_by"]:
            entry["used_by"].append(file)

    for file, meta_file, meta in vendored_metas(root):
        if not isinstance(meta.get("source"), str):
            raise CannotRun(f"{meta_file}: $.meta.source: is not a string")
        add(meta.get("source_url"), meta["source"].lower(), vendored_kind(file), file)
    for file in [*calendar_files(root), EXCEPTIONS]:
        for _, node in walk(load_json(root, file)):
            if "source_url" in node:
                url = node["source_url"]
                add(url, f"authority-{sha256(str(url).encode())[:12]}", "authority", file)
    result = sorted(sources.values(), key=lambda entry: entry["id"])
    if len({entry["id"] for entry in result}) != len(result):
        raise CannotRun(f"{OUTPUT}: $: two addresses would share one id")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argument_parser(__doc__)
    parser.add_argument("--check", action="store_true", help="compare, and write nothing")
    args = parser.parse_args(argv)
    report = Report("gen_sentinel_sources")
    count = 0
    try:
        sources = build_sources(args.root)
        count = len(sources)
        content = generated_json({"sources": sources})
        if not args.check:
            write_file(args.root / OUTPUT, content)
        elif read_bytes(args.root / OUTPUT, OUTPUT) != content:
            report.problem(OUTPUT, "$", "is not current; run python3 tools/gen_sentinel_sources.py")
    except CannotRun as error:
        report.failed(error)
    return report.finish(f"{count} sources")


if __name__ == "__main__":
    raise SystemExit(main())

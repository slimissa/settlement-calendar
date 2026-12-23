#!/usr/bin/env python3
"""Check that every relative link in the Markdown files points at something.

The target must be a file or a folder of this repository. When the link has a #fragment and the
target is Markdown, the fragment must be the anchor GitHub gives to one of its headings. Links
to other sites are not fetched. Code blocks and inline code are not read.

Exits 1 when a link is broken. Exits 2 when git cannot list the files, or when there is no
Markdown file.

Usage:
  python3 tools/check_doc_links.py
"""

from __future__ import annotations

import re
from pathlib import Path

from common import (
    CannotRun,
    Report,
    argument_parser,
    markdown_prose,
    read_text,
    repository_files,
)

LINK = re.compile(r"\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)|^\[[^\]]+\]:\s*(\S+)")
EXTERNAL = re.compile(r"[a-zA-Z][a-zA-Z0-9+.-]*:")
HEADING = re.compile(r"^#{1,6}\s+(.*?)\s*#*$")


def slug(heading: str) -> str:
    """GitHub's anchor: lower case, only letters, digits, hyphens and spaces, then hyphens."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading).replace("`", "")
    return re.sub(r"[^\w\- ]", "", text.strip().lower()).replace(" ", "-")


def anchors(text: str) -> set[str]:
    """The anchors of a document. A repeated heading gets -1, -2 and so on."""
    seen: dict[str, int] = {}
    found = set()
    plain = markdown_prose(text).split("\n")
    for original, prose in zip(text.split("\n"), plain, strict=True):
        if not HEADING.match(prose):
            continue
        heading = HEADING.match(original)
        assert heading is not None
        base = slug(heading[1])
        count = seen.get(base, 0)
        seen[base] = count + 1
        found.add(base if count == 0 else f"{base}-{count}")
    return found


def check_link(root: Path, name: str, target: str) -> str | None:
    """What is wrong with one relative link, or None."""
    path, _, fragment = target.partition("#")
    resolved = (root / name).parent.joinpath(path).resolve() if path else (root / name).resolve()
    if not resolved.is_relative_to(root.resolve()):
        return f"{target} leaves the repository"
    if not resolved.exists():
        return f"{target} does not exist"
    if fragment and resolved.suffix == ".md":
        file = resolved.relative_to(root.resolve()).as_posix()
        if fragment not in anchors(read_text(root, file)):
            return f"{file} has no heading for #{fragment}"
    return None


def main(argv: list[str] | None = None) -> int:
    root = argument_parser(__doc__).parse_args(argv).root
    report = Report("check_doc_links")
    files = links = 0
    try:
        for name in repository_files(root):
            if not name.endswith(".md"):
                continue
            files += 1
            for number, line in enumerate(markdown_prose(read_text(root, name)).split("\n"), 1):
                for match in LINK.finditer(line):
                    target = match[1] or match[2]
                    if EXTERNAL.match(target):
                        continue
                    links += 1
                    problem = check_link(root, name, target)
                    if problem is not None:
                        report.problem(name, f"line {number}", problem)
        if not files:
            report.blocked("$: there is no Markdown file to read")
    except CannotRun as error:
        report.failed(error)
    return report.finish(f"{links} links in {files} files")


if __name__ == "__main__":
    raise SystemExit(main())

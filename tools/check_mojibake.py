#!/usr/bin/env python3
"""Find text that was read in the wrong encoding and saved again, and unclosed code blocks.

Six byte patterns are looked for in every text file of the repository. Each is what remains when
UTF-8 is read as Latin-1 or Windows-1252 and written back as UTF-8, plus the replacement
character that a decoder writes when it gives up. The patterns are written as escapes here, so
that this file does not find itself. In Markdown, the number of code fences must also be even.

Exits 1 when a file holds a pattern, is not UTF-8, or leaves a code block open. Exits 2 when git
cannot list the files, or when there is no text file to read.

Usage:
  python3 tools/check_mojibake.py
"""

from __future__ import annotations

import re

from common import CannotRun, Report, argument_parser, read_bytes, repository_files

SUFFIXES = (".cfg", ".csv", ".go", ".ini", ".js", ".json", ".md", ".py", ".rs", ".sh", ".sql",
            ".toml", ".tsv", ".txt", ".xml", ".yaml", ".yml")
NAMES = ("LICENSE", "Makefile", "NOTICE", "VERSION")
PATTERN = re.compile(
    rb"\xe2\x80\x9a"  # from a currency symbol, through Windows-1252
    rb"|\xc3\xa2\xc2\x88"  # from a mathematical operator, through Latin-1
    rb"|\xc3\xa2\xc2\x80"  # from a dash, a quotation mark or an ellipsis, through Latin-1
    rb"|\xc3\xa2\xe2\x82\xac"  # the same, through Windows-1252
    rb"|\xc3[\x82-\x89]\xc2[\x80-\xbf]"  # from an accented letter
    rb"|\xef\xbf\xbd"  # the replacement character
)


def main(argv: list[str] | None = None) -> int:
    root = argument_parser(__doc__).parse_args(argv).root
    report = Report("check_mojibake")
    count = 0
    try:
        for name in repository_files(root):
            if not name.endswith(SUFFIXES) and name not in NAMES:
                continue
            count += 1
            content = read_bytes(root / name, name)
            for match in PATTERN.finditer(content):
                line = content.count(b"\n", 0, match.start()) + 1
                report.problem(name, f"line {line}", f"holds the bytes {match[0].hex(' ')}")
            try:
                text = content.decode("utf-8")
            except UnicodeDecodeError as error:
                report.problem(name, f"byte {error.start}", "is not UTF-8")
                continue
            if name.endswith(".md"):
                fences = sum(line.lstrip().startswith("```") for line in text.split("\n"))
                if fences % 2:
                    report.problem(name, "$", f"has {fences} code fences: one is never closed")
        if not count:
            report.blocked("$: there is no text file to read")
    except CannotRun as error:
        report.failed(error)
    return report.finish(f"{count} files")


if __name__ == "__main__":
    raise SystemExit(main())

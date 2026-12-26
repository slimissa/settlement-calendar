"""Shared helpers for the tools in this directory: strict JSON, safe writes, exit codes.

This is a library, not a check, so it has no command line.

Exit codes used by every tool:
  0  the check passed
  1  the check ran and found a problem
  2  the check could not run (missing file, bad JSON, no network, bad arguments)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, NoReturn

# How long a document may go without being read again (ADR 0008, D46 and D47): about 18 months.
MAX_SOURCE_AGE_DAYS = 549

PASSED = 0
PROBLEM = 1
CANNOT_RUN = 2

Version = tuple[int, int, int]

DEFAULT_ROOT = Path(__file__).resolve().parent.parent


class CannotRun(Exception):
    """The check could not run. Reported with exit code 2."""


class NetworkFailure(CannotRun):
    """The network failed in a way that may pass: a timeout, a lost connection, HTTP 429 or 5xx."""


class ForbiddenValue(CannotRun):
    """The file is JSON, but holds something this registry forbids. Reported with exit code 1."""


class Report:
    """Collects every problem, so that a tool prints all of them and not only the first."""

    def __init__(self, tool: str) -> None:
        self.tool = tool
        self.problems: list[str] = []
        self.blockers: list[str] = []

    def problem(self, file: str, where: str, what: str) -> None:
        self.problems.append(f"{file}: {where}: {what}")

    def blocked(self, message: str) -> None:
        self.blockers.append(message)

    def failed(self, error: CannotRun) -> None:
        """Record an exception under the exit code it stands for."""
        if isinstance(error, ForbiddenValue):
            self.problems.append(str(error))
        else:
            self.blockers.append(str(error))

    def finish(self, passed: str) -> int:
        """Print the failures and one summary line, and return the exit code."""
        for line in [*self.problems, *self.blockers]:
            print(line, file=sys.stderr)
        if self.blockers:
            print(
                f"{self.tool}: CANNOT RUN ({len(self.blockers)} blocker(s), "
                f"{len(self.problems)} problem(s))"
            )
            return CANNOT_RUN
        if self.problems:
            print(f"{self.tool}: FAILED ({len(self.problems)} problem(s))")
            return PROBLEM
        print(f"{self.tool}: OK ({passed})")
        return PASSED


def read_bytes(path: Path, name: str) -> bytes:
    try:
        return path.read_bytes()
    except OSError as error:
        raise CannotRun(f"{name}: $: cannot read the file ({error.strerror})") from error


def parse_json(raw: bytes, name: str) -> Any:
    """Parse JSON, refusing floats, NaN, Infinity and duplicate keys."""

    def refuse_number(literal: str) -> NoReturn:
        raise ForbiddenValue(f"{name}: $: the number {literal} is not an integer")

    def refuse_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ForbiddenValue(f"{name}: $: the key {key!r} appears twice in one object")
            result[key] = value
        return result

    try:
        return json.loads(
            raw.decode("utf-8"),
            parse_float=refuse_number,
            parse_constant=refuse_number,
            object_pairs_hook=refuse_duplicates,
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise CannotRun(f"{name}: $: not valid JSON ({error})") from error


def load_json(root: Path, name: str) -> Any:
    """Read a JSON file named relative to the root."""
    return parse_json(read_bytes(root / name, name), name)


def generated_json(data: Any) -> bytes:
    """The one layout every generated file uses."""
    text = json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    return text.encode("utf-8")


def authored_json(data: Any) -> bytes:
    """The one layout of the files in calendars/: the keys stay in the order they were written."""
    return (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def write_file(path: Path, content: bytes) -> None:
    """Replace a file in one step, so that a failure never leaves half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    try:
        temporary.write_bytes(content)
        os.replace(temporary, path)
    except OSError as error:
        temporary.unlink(missing_ok=True)
        raise CannotRun(f"{path.name}: $: cannot write the file ({error.strerror})") from error


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def parse_date(text: Any) -> date | None:
    """A date written exactly YYYY-MM-DD, or None."""
    if not isinstance(text, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def date_argument(text: str) -> str:
    """argparse type for a YYYY-MM-DD date. A bad date exits 2, like any bad argument."""
    if parse_date(text) is None:
        raise argparse.ArgumentTypeError(f"{text!r} is not a YYYY-MM-DD date")
    return text


def argument_parser(doc: str | None) -> argparse.ArgumentParser:
    """A parser that shows the module docstring and accepts --root."""
    parser = argparse.ArgumentParser(
        description=doc, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--root", type=Path, default=DEFAULT_ROOT, help="repository root (default: this one)"
    )
    return parser


def calendar_files(root: Path) -> list[str]:
    """The files in calendars/, in name order. An empty folder is fine; a missing one is not."""
    directory = root / "calendars"
    if not directory.is_dir():
        raise CannotRun("calendars: $: the folder is missing")
    return sorted(f"calendars/{path.name}" for path in directory.glob("*.json"))


def calendar_values(
    root: Path, get: Callable[[Any], list[tuple[str, Any]]], report: Report
) -> Iterator[tuple[str, str, Any]]:
    """(file, json path, value) for the values one check reads from every calendar.

    get returns the (json path, value) pairs of one calendar. Null values are left out.
    """
    for file in calendar_files(root):
        try:
            found = get(load_json(root, file))
        except CannotRun as error:
            report.failed(error)
            continue
        except (KeyError, TypeError, AttributeError) as error:
            report.blocked(f"{file}: $: does not follow schema.json ({type(error).__name__})")
            continue
        for where, value in found:
            if value is not None:
                yield file, where, value


def snapshot_codes(root: Path, name: str) -> list[Any]:
    """The code list of one vendored file. An empty list would check nothing, so it cannot run."""
    data = load_json(root, name)
    codes = data.get("codes") if isinstance(data, dict) else None
    if not isinstance(codes, list) or not codes:
        raise CannotRun(f"{name}: $.codes: is not a list with entries")
    return codes


def snapshot_statuses(root: Path, name: str, key: str) -> dict[str, set[str]]:
    """Every status of each code: a code that was assigned again has more than one."""
    statuses: dict[str, set[str]] = {}
    try:
        for entry in snapshot_codes(root, name):
            statuses.setdefault(entry[key], set()).add(entry["status"])
    except (KeyError, TypeError) as error:
        raise CannotRun(f"{name}: $.codes: an entry has no {key} or status") from error
    return statuses


def walk(node: Any, path: str = "$") -> Iterator[tuple[str, dict[str, Any]]]:
    """(json path, object) for every object in a document, at any depth."""
    if isinstance(node, dict):
        yield path, node
        for key, child in node.items():
            yield from walk(child, f"{path}.{key}")
    elif isinstance(node, list):
        for index, child in enumerate(node):
            yield from walk(child, f"{path}[{index}]")


def dated_check_parser(doc: str | None) -> argparse.ArgumentParser:
    """argument_parser with --today, for the checks that compare with the current date."""
    parser = argument_parser(doc)
    parser.add_argument(
        "--today", type=date_argument, default=None, help="check as of this date (default: today)"
    )
    return parser


def days_until(day: str, today: str) -> int:
    return (date.fromisoformat(day) - date.fromisoformat(today)).days


def read_text(root: Path, name: str) -> str:
    try:
        return read_bytes(root / name, name).decode("utf-8")
    except UnicodeDecodeError as error:
        raise CannotRun(f"{name}: $: is not UTF-8") from error


def repository_files(root: Path) -> list[str]:
    """Every file git tracks, and every new file it does not ignore, in name order."""
    command = ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    try:
        done = subprocess.run(command, cwd=root, capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError) as error:
        raise CannotRun(f"{root.name}: $: git cannot list the files ({error})") from error
    names = sorted({name for name in done.stdout.decode("utf-8").split("\0") if name})
    return [name for name in names if (root / name).is_file()]


WAITS = (2, 5)  # seconds before the second and the third try (ADR 0006, D37)


def try_again[T](
    action: Callable[[], T], wait: Callable[[float], object] = time.sleep
) -> T:
    """The result of action. A NetworkFailure is tried again, and printed; the last one is raised."""
    for number, seconds in enumerate(WAITS, start=1):
        try:
            return action()
        except NetworkFailure as error:
            print(f"try {number} of {len(WAITS) + 1} failed: {error}; again in {seconds}s", flush=True)
            wait(seconds)
    return action()


# What git prints when the network failed in a way that may pass.
PASSING_FAILURE = re.compile(
    r"returned error: (?:429|5\d\d)\b|Could not resolve host|Failed to connect|Couldn't connect"
    r"|timed out|Connection (?:reset|refused)|Empty reply from server|early EOF|hung up unexpectedly"
)


def run_git(arguments: list[str], root: Path) -> bytes:
    """The output of one git command. A failure of git is CannotRun, or its kind NetworkFailure."""
    command = ["git", *arguments]
    shown = " ".join(command)
    # A private or missing remote must fail, not wait for a password. LC_ALL=C keeps the messages
    # of git in English, whatever the language of the machine.
    environment = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C"}
    try:
        done = subprocess.run(
            command, cwd=root, env=environment, capture_output=True, check=True, timeout=60
        )
    except subprocess.CalledProcessError as error:
        message = error.stderr.decode("utf-8", "replace").strip()
        reason = message.splitlines()[0] if message else f"exit code {error.returncode}"
        kind = NetworkFailure if PASSING_FAILURE.search(message) else CannotRun
        raise kind(f"{shown}: $: {reason}") from error
    except subprocess.TimeoutExpired as error:
        raise NetworkFailure(f"{shown}: $: {error}") from error
    except OSError as error:
        raise CannotRun(f"{shown}: $: {error}") from error
    return done.stdout


def parse_version(text: str) -> Version | None:
    """X.Y.Z as numbers, or None. A leading zero is not allowed, as in SemVer."""
    match = re.fullmatch(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)", text)
    return None if match is None else (int(match[1]), int(match[2]), int(match[3]))


def release_versions(tags: Iterable[str]) -> set[Version]:
    """The versions of the vX.Y.Z tags. Other tags, such as wrappers/go/v1.0.0, do not count."""
    parsed = (parse_version(tag[1:]) for tag in tags if tag.startswith("v"))
    return {version for version in parsed if version is not None}


CHANGELOG = "CHANGELOG.md"
UNRELEASED = "Unreleased"
NOTHING_RELEASED = "0.0.0"


def current_version(root: Path) -> str:
    """The version in VERSION: the newest release, or 0.0.0 before the first one."""
    version = read_text(root, "VERSION").strip()
    if parse_version(version) is None:
        raise CannotRun(f"VERSION: $: {version!r} is not X.Y.Z")
    return version


@dataclass(frozen=True)
class Section:
    """One section of the changelog. state is the release date, or empty for Unreleased."""

    line: int
    version: str
    state: str
    body: str

    @property
    def key(self) -> tuple[int, ...]:
        return tuple(int(part) for part in self.version.split("."))

    @property
    def has_text(self) -> bool:
        """Whether it says something. Headings alone say nothing."""
        lines = self.body.split("\n")
        return any(line.strip() and not re.match(r"#+( |$)", line) for line in lines)


def changelog_sections(root: Path) -> tuple[Section, list[Section]]:
    """The "## [Unreleased]" section, and the "## [X.Y.Z] - <date>" sections, top first.

    "## [Unreleased]" must be there exactly once, before every version, even when it is empty.
    A heading of another shape is refused.
    """
    lines = read_text(root, CHANGELOG).split("\n")
    starts = [index for index, line in enumerate(lines) if line.startswith("## ")]
    if not starts:
        raise CannotRun(f"{CHANGELOG}: $: has no '## ' heading")
    waiting, released = [], []
    for start, end in zip(starts, [*starts[1:], len(lines)], strict=True):
        body = "\n".join(lines[start + 1 : end]).strip("\n")
        if lines[start] == f"## [{UNRELEASED}]":
            waiting.append(Section(start + 1, UNRELEASED, "", body))
            continue
        match = re.fullmatch(r"## \[(\d+\.\d+\.\d+)\] - (\S+)", lines[start])
        if match is None:
            raise ForbiddenValue(
                f"{CHANGELOG}: line {start + 1}: is not '## [{UNRELEASED}]' or "
                "'## [X.Y.Z] - YYYY-MM-DD'"
            )
        released.append(Section(start + 1, match[1], match[2], body))
    if len(waiting) != 1:
        raise ForbiddenValue(
            f"{CHANGELOG}: $: has {len(waiting)} '## [{UNRELEASED}]' headings, not one"
        )
    if released and released[0].line < waiting[0].line:
        raise ForbiddenValue(
            f"{CHANGELOG}: line {waiting[0].line}: '## [{UNRELEASED}]' is not the first section"
        )
    return waiting[0], released


BLOCK_START = "<!-- facts:start -->"
BLOCK_END = "<!-- facts:end -->"


def generated_block(name: str, text: str) -> tuple[int, int]:
    """Where the text between the two markers of a document starts and ends.

    Each marker must be there exactly once, on a line of its own, and in this order.
    """
    lines = text.split("\n")
    for marker in (BLOCK_START, BLOCK_END):
        if lines.count(marker) != 1 or text.count(marker) != 1:
            raise ForbiddenValue(f"{name}: $: needs the line {marker} exactly once")
    start, end = text.index(BLOCK_START) + len(BLOCK_START), text.index(BLOCK_END)
    if end < start:
        raise ForbiddenValue(f"{name}: $: has {BLOCK_END} before {BLOCK_START}")
    return start, end


def markdown_prose(text: str) -> str:
    """The text with code blocks and inline code blanked out, on the same lines."""
    out, fenced = [], False
    for line in text.split("\n"):
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
            out.append("")
        elif fenced:
            out.append("")
        else:
            out.append(re.sub(r"`[^`]*`", lambda code: " " * len(code[0]), line))
    return "\n".join(out)


def vendored_metas(root: Path) -> list[tuple[str, str, dict[str, Any]]]:
    """(vendored file, meta file, meta object) for every *.meta.json under tools/."""
    found = []
    for path in sorted((root / "tools").rglob("*.meta.json")):
        name = path.relative_to(root).as_posix()
        data = load_json(root, name)
        meta = data.get("meta") if isinstance(data, dict) else None
        if not isinstance(meta, dict):
            raise CannotRun(f"{name}: $.meta: is not an object")
        found.append((name.removesuffix(".meta.json") + ".json", name, meta))
    if not found:
        raise CannotRun("tools: $: no *.meta.json file found")
    return found

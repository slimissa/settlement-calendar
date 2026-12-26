#!/usr/bin/env python3
"""Derive what every calendar says about its own verification (ADR 0008, D44).

Four fields of "verification" are written here and never typed: class, basis, last_checked and
reference_note. coverage and hours are the work of a person, and this tool never changes them.

The class follows from two inputs, by the first row that fits:

  fetcher_status     compared with a reference   class               basis
  ci_unreachable     yes or no                   ci_unreachable      ci_network
  any other          yes                         reference_compared  divergence_report
  implemented        no                          source_verified     fetcher:implemented
  blocked or none    no                          single_source       curated

fetcher_status is in the calendar. tools/reference_comparisons.json lists the comparisons. The note
of a single_source calendar names the years that have a ground truth typed by hand, from the file
names in tests/ground_truth/.

last_checked is the day the classes were derived, one day for all files. It is not the day a source
was read: checked_on says that. There is no clock here, so --date gives the day.

  --date YYYY-MM-DD  write every file if a class, a basis or a note changed, and none otherwise
  --all              with --date: write every file, even if nothing changed
  --check            compare everything but the day; writes nothing

Exits 1 when a file would change, when a comparison or a ground truth names no calendar, and when a
file to write has not the layout of the others. Exits 2 when an input is missing or has another
shape, and when neither --date nor --check is given.

Usage:
  python3 tools/derive_verification.py --date 2026-12-26
  python3 tools/derive_verification.py --check
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from common import (
    CannotRun,
    Report,
    argument_parser,
    authored_json,
    calendar_files,
    date_argument,
    load_json,
    parse_json,
    read_bytes,
    write_file,
)

COMPARISONS = "tools/reference_comparisons.json"
FIELDS = ("calendar_id", "library", "library_version")
GROUND_TRUTH = "tests/ground_truth"

# (fetcher_status, compared): (class, basis). tools/check_verification.py has a table of its own.
CLASSES = {
    ("ci_unreachable", True): ("ci_unreachable", "ci_network"),
    ("ci_unreachable", False): ("ci_unreachable", "ci_network"),
    ("implemented", True): ("reference_compared", "divergence_report"),
    ("blocked", True): ("reference_compared", "divergence_report"),
    ("none", True): ("reference_compared", "divergence_report"),
    ("implemented", False): ("source_verified", "fetcher:implemented"),
    ("blocked", False): ("single_source", "curated"),
    ("none", False): ("single_source", "curated"),
}


def read_comparisons(root: Path, report: Report, known: set[str]) -> dict[str, list[str]]:
    """The libraries, with their versions, that each calendar is compared with."""
    data = load_json(root, COMPARISONS)
    if not isinstance(data, dict) or set(data) != {"comment", "comparisons"} \
            or not isinstance(data["comparisons"], list):
        raise CannotRun(f'{COMPARISONS}: $: is not {{"comment": "...", "comparisons": [...]}}')
    found: dict[str, list[str]] = {}
    for index, entry in enumerate(data["comparisons"]):
        where = f"$.comparisons[{index}]"
        if not isinstance(entry, dict) or set(entry) != set(FIELDS) \
                or not all(isinstance(value, str) and value.strip() for value in entry.values()):
            raise CannotRun(
                f"{COMPARISONS}: {where}: needs text in {', '.join(FIELDS)}, and nothing else"
            )
        library = f"{entry['library']} {entry['library_version']}"
        libraries = found.setdefault(entry["calendar_id"], [])
        if entry["calendar_id"] not in known:
            report.problem(COMPARISONS, where, f"{entry['calendar_id']} is not a calendar")
        elif entry["library"] in [other.rpartition(" ")[0] for other in libraries]:
            report.problem(COMPARISONS, where, f"{entry['library']} is there twice for this calendar")
        libraries.append(library)
    return found


def read_ground_truth(root: Path, report: Report, known: set[str]) -> dict[str, list[str]]:
    """The years of each calendar that have a ground truth, from the names of the files."""
    folder = root / GROUND_TRUTH
    if not folder.is_dir():
        raise CannotRun(f"{GROUND_TRUTH}: $: the folder is missing")
    years: dict[str, list[str]] = {}
    for path in sorted(folder.iterdir()):
        name = f"{GROUND_TRUTH}/{path.name}"
        match = re.fullmatch(r"(.+)_(\d{4})\.json", path.name)
        if match is None:
            report.problem(name, "$", "is not named <calendar_id>_<year>.json")
        elif match[1] not in known:
            report.problem(name, "$", f"{match[1]} is not a calendar")
        else:
            years.setdefault(match[1], []).append(match[2])
    return years


def listed(words: list[str]) -> str:
    """One, two and three."""
    return " and ".join(part for part in (", ".join(words[:-1]), words[-1]) if part)


def note_of(name: str, libraries: list[str], years: list[str]) -> str:
    if name == "ci_unreachable":
        return "A fetcher reads the authority's own page, and CI cannot reach it."
    if name == "reference_compared":
        return f"The dates are compared with {listed(libraries)}. That does not say that they agree."
    if name == "source_verified":
        return ("A fetcher compares the dates with the authority's own page. No reference library is "
                "compared.")
    if not years:
        return "No reference library is compared, and there is no ground truth typed by hand."
    return ("No reference library is compared. The closed weekdays of "
            f"{listed(years)} are checked against a ground truth typed by hand.")


def derive(calendar: dict[str, Any], libraries: list[str], years: list[str]) -> dict[str, str]:
    """class, basis and reference_note of one calendar."""
    name, basis = CLASSES[calendar["fetcher_status"], bool(libraries)]
    return {"class": name, "basis": basis, "reference_note": note_of(name, libraries, years)}


def rewritten(calendar: dict[str, Any], derived: dict[str, str], day: str) -> dict[str, Any]:
    four = {
        "class": derived["class"],
        "basis": derived["basis"],
        "last_checked": day,
        "reference_note": derived["reference_note"],
    }
    kept = {key: value for key, value in calendar["verification"].items() if key not in four}
    return {**calendar, "verification": {**four, **kept}}


def main(argv: list[str] | None = None) -> int:
    parser = argument_parser(__doc__)
    parser.add_argument("--date", type=date_argument, help="the day of the derivation; writes")
    parser.add_argument("--all", action="store_true", help="write even if nothing changed")
    parser.add_argument("--check", action="store_true", help="compare, and write nothing")
    args = parser.parse_args(argv)
    if (args.date is None) != args.check or (args.all and args.check):
        parser.error("give --check, or --date with or without --all")
    root: Path = args.root
    report = Report("derive_verification")
    done = "checked"
    try:
        files = {file: read_bytes(root / file, file) for file in calendar_files(root)}
        calendars, derived, stale = {}, {}, []
        for file, raw in files.items():
            calendar = parse_json(raw, file)
            if not isinstance(calendar, dict) or not isinstance(calendar.get("calendar_id"), str) \
                    or not isinstance(calendar.get("verification"), dict) \
                    or (calendar.get("fetcher_status"), False) not in CLASSES:
                raise CannotRun(f"{file}: $: does not follow schema.json")
            calendars[file] = calendar
        known = {calendar["calendar_id"] for calendar in calendars.values()}
        libraries = read_comparisons(root, report, known)
        years = read_ground_truth(root, report, known)
        for file, calendar in calendars.items():
            identity = calendar["calendar_id"]
            derived[file] = derive(calendar, libraries.get(identity, []), years.get(identity, []))
            for field, value in derived[file].items():
                if calendar["verification"].get(field) != value:
                    stale.append((file, f"$.verification.{field}", value))
        if args.check:
            for file, where, value in stale:
                report.problem(file, where, f"must be {value!r}; run python3 "
                                            "tools/derive_verification.py --date <today>")
        elif stale or args.all:
            for file, raw in files.items():
                if authored_json(calendars[file]) != raw:
                    report.problem(file, "$", "has not the layout of the other files, so writing it "
                                              "would change more than four fields")
            if not report.problems:
                for file, calendar in calendars.items():
                    write_file(root / file, authored_json(rewritten(calendar, derived[file], args.date)))
                done = f"{len(files)} files written"
        else:
            done = "nothing changed, so nothing was written"
    except CannotRun as error:
        report.failed(error)
    return report.finish(done)


if __name__ == "__main__":
    raise SystemExit(main())

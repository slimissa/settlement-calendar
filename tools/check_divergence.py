#!/usr/bin/env python3
"""Check that the comparison with reference libraries is still true, without a library (ADR 0010, D58).

`make divergence` compares, and writes docs/divergence.json. This check needs the standard library
only. It fails when

  - a disagreement has no verdict in docs/divergence_triage.json, or two, or a verdict covers a day
    that is no disagreement
  - a verdict does not meet its condition (D57)
      library_error          one of its sources is not a page of the library
      convention_difference  two_things names two things, and the reason has both words
      unpublished            what the registry says of the day is doubtful
      registry_error         never on file: correct the date in the same commit
  - what was compared is no longer what the registry says: the closed weekdays by their SHA-256, the
    range, the number of weekdays, or the evidence of a disagreement
  - a version is not the one of constraints-divergence.txt, or a reference not the one of
    tools/divergence_references.json
  - a calendar has neither a comparison nor a reason
  - docs/DIVERGENCE.md or tools/reference_comparisons.json is not what the result gives

Exits 1 then. Exits 2 when a file is missing or has another shape.

Usage:
  python3 tools/check_divergence.py
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from built_format import BUILT, read_full
from common import CannotRun, Report, argument_parser, load_json, read_bytes
from divergence import (
    DOUBTFUL,
    LIBRARIES,
    PINS,
    REFERENCES,
    RESULT,
    TRIAGE,
    disagreements,
    label,
    our_days,
    outputs,
    pins,
    read_references,
    read_triage,
    summary,
    verdicts_for,
    without_disagreement,
)

Json = dict[str, Any]
AGAIN = "run make divergence"
SAID = {
    "range": "the range is",
    "weekdays": "the number of weekdays is",
    "closed_weekdays": "the number of closed weekdays is",
    "closed_weekdays_sha256": "the SHA-256 of the closed weekdays is",
}


def check_versions(root: Path, result: Json, report: Report) -> None:
    pinned = pins(root)
    for library in LIBRARIES:
        version = result["libraries"].get(library)
        if version != pinned[library.lower()]:
            report.problem(RESULT, f"$.libraries.{library}", f"is {version}, and {PINS} pins "
                           f"{pinned[library.lower()]}; {AGAIN}")


def check_compared(calendars: dict[str, Json], references: Json, result: Json,
                   report: Report) -> None:
    """Every calendar was compared, or says why not, and still is what was compared."""
    for file, there in ((REFERENCES, references["calendars"]), (RESULT, result["calendars"])):
        for identity in sorted(set(there) - set(calendars)):
            report.problem(file, f"$.calendars.{identity}", "is not a calendar")
    for identity, calendar in calendars.items():
        where = f"$.calendars.{identity}"
        if identity not in references["calendars"]:
            report.problem(REFERENCES, "$.calendars", f"has no {identity}, so it has neither a "
                           "comparison nor a reason")
            continue
        found = result["calendars"].get(identity)
        if found is None:
            report.problem(RESULT, "$.calendars", f"has no {identity}; {AGAIN}")
            continue
        for field, value in summary(calendar).items():
            if found[field] != value:
                report.problem(RESULT, f"{where}.{field}", f"{SAID[field]} no longer the one that was "
                               f"compared; {AGAIN}")
        for library, reference in references["calendars"][identity].items():
            wanted = None if "none" in reference else label(library, reference)
            compared = found["references"].get(library, {"reference": None})["reference"]
            if compared != wanted:
                report.problem(RESULT, f"{where}.references.{library}", f"is {compared}, and "
                               f"{REFERENCES} says {wanted}; {AGAIN}")
        said = {day.date: day.evidence for day in our_days(calendar)}
        for library, comparison in found["references"].items():
            for item in comparison["disagreements"]:
                if said.get(item["date"], item["evidence"]) != item["evidence"]:
                    report.problem(RESULT, f"{where}.references.{library}", f"{item['date']} is "
                                   f"{said[item['date']]} now, and was {item['evidence']} when it was "
                                   f"compared; {AGAIN}")


def is_page_of(library: Json, url: str) -> bool:
    address = url.lower().removeprefix("https://").removeprefix("www.")
    return any(address.startswith(page.lower()) for page in library["addresses"])


def broken_condition(entry: Json, references: Json, evidence: dict[str, str]) -> str | None:
    """What is wrong with one verdict, by the table of D57."""
    verdict = entry["verdict"]
    if not entry["sources"]:
        return "has no source"
    if (verdict == "convention_difference") != ("two_things" in entry):
        return "two_things belongs to a convention_difference, and to nothing else"
    if verdict == "library_error":
        libraries = [references["libraries"].get(name, {"addresses": []})
                     for name in entry["libraries"]]
        if all(any(is_page_of(library, source["source_url"]) for library in libraries)
               for source in entry["sources"]):
            return "is a library_error, and its only source is the library"
    elif verdict == "convention_difference":
        things = {thing.lower() for thing in entry["two_things"]}
        if len(things) != 2 or len(entry["two_things"]) != 2:
            return "is a convention_difference, and two_things has not two different things"
        missing = sorted(thing for thing in things if thing not in entry["reason"].lower())
        if missing:
            return f"is a convention_difference, and its reason does not name {' or '.join(missing)}"
    elif verdict == "unpublished":
        for day in entry["dates"]:
            if evidence.get(day) not in DOUBTFUL:
                return f"is unpublished, and the registry says {evidence.get(day)} of {day}"
    elif verdict == "registry_error":
        return "is a registry_error, which is never on file: correct the date"
    else:
        return f"{verdict} is not a verdict"
    return None


def check_verdicts(calendars: dict[str, Json], references: Json, result: Json, triage: list[Json],
                   report: Report) -> None:
    for identity, library, item in disagreements(result):
        count = len(verdicts_for(triage, identity, library, item["date"]))
        if count != 1:
            report.problem(TRIAGE, "$.verdicts", f"has {count or 'no'} verdict{'s' * (count > 1)} on "
                           f"{identity}, {library}, {item['date']}")
    for index, identity, library, day in without_disagreement(result, triage):
        report.problem(TRIAGE, f"$.verdicts[{index}]", f"covers {identity}, {library}, {day}, which is "
                       "no disagreement")
    for index, entry in enumerate(triage):
        calendar = calendars.get(entry["calendar_id"])
        evidence = {day.date: day.evidence for day in our_days(calendar)} if calendar else {}
        wrong = broken_condition(entry, references, evidence)
        if wrong is not None:
            report.problem(TRIAGE, f"$.verdicts[{index}]", wrong)


def main(argv: list[str] | None = None) -> int:
    root: Path = argument_parser(__doc__).parse_args(argv).root
    report = Report("check_divergence")
    calendars: dict[str, Json] = {}
    count = 0
    try:
        references, triage = read_references(root), read_triage(root)
        result = load_json(root, RESULT)
        calendars = {calendar["calendar_id"]: calendar for calendar in read_full(root)["calendars"]}
        check_versions(root, result, report)
        check_compared(calendars, references, result, report)
        check_verdicts(calendars, references, result, triage, report)
        count = len(list(disagreements(result)))
        for name, content in outputs(result, references, triage).items():
            if read_bytes(root / name, name) != content:
                report.problem(name, "$", f"is not what {RESULT} gives; {AGAIN}")
    except CannotRun as error:
        report.failed(error)
    except (KeyError, TypeError, ValueError, AttributeError, StopIteration, IndexError) as error:
        report.blocked(f"{RESULT} or {BUILT}: $: has another shape ({error!r}); {AGAIN}")
    return report.finish(f"{len(calendars)} calendars, {count} disagreements with a verdict")


if __name__ == "__main__":
    raise SystemExit(main())

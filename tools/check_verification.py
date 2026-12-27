#!/usr/bin/env python3
"""Check what every calendar says about its own verification (ADR 0008, D46).

  K1  class and basis are those of the table below. The table is not imported from
      tools/derive_verification.py, so one mistake cannot write a class and then approve it
  K2  last_checked is one day for all files, and is not after today
  K3  a document that a dated entry, a rule or the weekend cites is among the documents of the coverage
  K4  a dated entry cites a document of its own span, whatever its evidence (ADR 0009, D54). For a
      published entry, the covers_to of that document is not before the entry
  K5  a published span does not end after the latest covers_to of its documents
  K6  the dates in a span's unconfirmed are exactly those of its unconfirmed entries
  K7  one URL has one title and one checked_on in the whole registry
  K8  a recheck_date is at most 549 days after the checked_on of the newest document behind it:
      those of its span, and the one that the entry cites. For an unpublished span it is at most
      549 days after last_checked, because such a span has no document (ADR 0009, D54)

The rules run on the files of calendars/. K3 to K8 run again on the full form of the built file,
because the build adds dates, and what they find there is reported when it is new. A document is
known by its URL.

Exits 1 when a rule is broken. Exits 2 when an input is missing or does not follow its schema.

Usage:
  python3 tools/check_verification.py
  python3 tools/check_verification.py --today 2027-03-02
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any, NamedTuple

from built_format import BUILT, read_full
from common import (
    MAX_SOURCE_AGE_DAYS,
    CannotRun,
    Report,
    calendar_files,
    dated_check_parser,
    days_until,
    load_json,
    walk,
)
from validate import DATED

COMPARISONS = "tools/reference_comparisons.json"
Json = dict[str, Any]

# The first row that fits decides. None stands for both.
#   states of the fetcher            compared  class                 basis
ROWS: list[tuple[set[str], bool | None, str, str]] = [
    ({"ci_unreachable"}, None, "ci_unreachable", "ci_network"),
    ({"implemented", "blocked", "none"}, True, "reference_compared", "divergence_report"),
    ({"implemented"}, False, "source_verified", "fetcher:implemented"),
    ({"blocked", "none"}, False, "single_source", "curated"),
]


class Broken(NamedTuple):
    rule: str
    key: str  # the same for the same fault in a file and in the built file
    where: str
    what: str


def expected(status: str, compared: bool) -> tuple[str, str]:
    for states, needed, name, basis in ROWS:
        if status in states and needed in (None, compared):
            return name, basis
    raise KeyError(status)


def compared_calendars(root: Path) -> set[str]:
    data = load_json(root, COMPARISONS)
    try:
        return {entry["calendar_id"] for entry in data["comparisons"]}
    except (KeyError, TypeError) as error:
        raise CannotRun(f"{COMPARISONS}: $: has not the shape of ADR 0008, D45") from error


def spans_of(calendar: Json) -> list[Json]:
    spans: list[Json] = calendar["verification"]["coverage"]["sources"]
    return spans


def dated_entries(calendar: Json, span: Json) -> Iterator[tuple[str, Json]]:
    """(json path, entry) for the dated entries inside one span."""
    for field in DATED:
        for index, entry in enumerate(calendar[field]):
            if span["from"] <= entry["date"] <= span["to"]:
                yield f"$.{field}[{index}]", entry


def k3_every_citation_is_covered(calendar: Json) -> Iterator[Broken]:
    covered = {document["source_url"] for span in spans_of(calendar) for document in span["documents"]}
    citing: dict[str, list[str]] = {}
    for field in ("weekend", "rules", *DATED):
        for index, entry in enumerate(calendar[field]):
            if entry["source_url"] not in covered:
                citing.setdefault(entry["source_url"], []).append(f"$.{field}[{index}]")
    for url, places in citing.items():
        cites = f"and {len(places) - 1} more entries cite" if len(places) > 1 else "cites"
        yield Broken("K3", url, places[0], f"{cites} {url}, which no span of the coverage lists")


def k4_entries_cite_their_own_span(calendar: Json) -> Iterator[Broken]:
    for number, span in enumerate(spans_of(calendar)):
        last = {document["source_url"]: document["covers_to"] for document in span["documents"]}
        for where, entry in dated_entries(calendar, span):
            url, day = entry["source_url"], entry["date"]
            if url not in last:
                yield Broken("K4", f"{day} {url}", where, f"{day} is {entry['evidence']} and cites "
                             f"{url}, which its span, sources[{number}], does not list")
            elif entry["evidence"] == "published" and last[url] < day:
                yield Broken("K4", f"{day} {url}", where, f"{day} is published and cites {url}, which "
                             f"speaks only up to {last[url]}")


def k5_published_spans_end_with_their_documents(calendar: Json) -> Iterator[Broken]:
    for number, span in enumerate(spans_of(calendar)):
        latest = max((document["covers_to"] for document in span["documents"]), default="")
        if span["evidence"] == "published" and latest < span["to"]:
            yield Broken("K5", span["from"], f"$.verification.coverage.sources[{number}]",
                         f"is published up to {span['to']}, and its documents speak up to {latest}")


def k6_unconfirmed_is_exact(calendar: Json) -> Iterator[Broken]:
    for number, span in enumerate(spans_of(calendar)):
        said = set(span["unconfirmed"])
        found = {entry["date"] for _, entry in dated_entries(calendar, span)
                 if entry["evidence"] == "unconfirmed"}
        where = f"$.verification.coverage.sources[{number}].unconfirmed"
        for day in sorted(said - found):
            yield Broken("K6", day, where, f"has {day}, and no entry of that day is unconfirmed")
        for day in sorted(found - said):
            yield Broken("K6", day, where, f"has not {day}, whose entry is unconfirmed")


def k8_no_doubt_is_parked(calendar: Json) -> Iterator[Broken]:
    def late(where: str, day: str | None, read_on: list[str]) -> Iterator[Broken]:
        if day is None or not read_on:
            return
        after = days_until(day, max(read_on))
        if after > MAX_SOURCE_AGE_DAYS:
            yield Broken("K8", where.split("[")[0] + day, where,
                         f"is {day}, {after} days after its newest document was read on "
                         f"{max(read_on)}; at most {MAX_SOURCE_AGE_DAYS} are allowed")

    for number, span in enumerate(spans_of(calendar)):
        read_on = [document["checked_on"] for document in span["documents"]]
        where = f"$.verification.coverage.sources[{number}].recheck_date"
        yield from late(where, span["recheck_date"], read_on)
        if span["evidence"] == "unpublished" and span["recheck_date"] is not None:
            derived = calendar["verification"]["last_checked"]
            after = days_until(span["recheck_date"], derived)
            if after > MAX_SOURCE_AGE_DAYS:
                yield Broken("K8", where + span["recheck_date"], where,
                             f"is {span['recheck_date']}, {after} days after last_checked, {derived}, "
                             f"and nothing is published; at most {MAX_SOURCE_AGE_DAYS} are allowed")
        for place, entry in dated_entries(calendar, span):
            if entry.get("recheck_date") != span["recheck_date"]:
                yield from late(f"{place}.recheck_date", entry.get("recheck_date"),
                                [*read_on, entry["checked_on"]])
    for number, value in enumerate(calendar["verification"]["hours"]):
        yield from late(f"$.verification.hours[{number}].recheck_date", value.get("recheck_date"),
                        [value["checked_on"]])


CALENDAR_RULES = (
    k3_every_citation_is_covered,
    k4_entries_cite_their_own_span,
    k5_published_spans_end_with_their_documents,
    k6_unconfirmed_is_exact,
    k8_no_doubt_is_parked,
)


def check_calendars(calendars: list[tuple[str, str, Json]], today: str, compared: set[str],
                    report: Report) -> None:
    """K1 to K8 on (file, prefix of the json path, calendar). The built file comes last."""
    seen: set[tuple[str, str, str]] = set()
    readings: dict[str, dict[str, tuple[str, str]]] = {"source_title": {}, "checked_on": {}}
    days: dict[str, list[str]] = {}
    for file, at, calendar in calendars:
        identity = calendar["calendar_id"]
        found: list[Broken] = []
        if file != BUILT:
            said = calendar["verification"]
            days.setdefault(said["last_checked"], []).append(file)
            name, basis = expected(calendar["fetcher_status"], identity in compared)
            for field, value in (("class", name), ("basis", basis)):
                if said[field] != value:
                    found.append(Broken("K1", field, f"$.verification.{field}",
                                        f"is {said[field]}, and the table of ADR 0008 says {value}"))
        for rule in CALENDAR_RULES:
            found += rule(calendar)
        for path, node in walk(calendar):
            for field, first in readings.items():
                if "source_url" not in node:
                    continue
                url, value = node["source_url"], node[field]
                other, elsewhere = first.setdefault(url, (value, f"{file}: {path}"))
                if value != other:
                    found.append(Broken("K7", f"{url} {value}", f"{path}.{field}",
                                        f"is {value!r} for {url}, and {other!r} in {elsewhere}"))
        for broken in found:
            if (identity, broken.rule, broken.key) not in seen:
                seen.add((identity, broken.rule, broken.key))
                report.problem(file, broken.where.replace("$", at, 1), f"{broken.rule}: {broken.what}")
    if len(days) > 1:
        told = "; ".join(f"{day} in {len(files)} file(s), such as {files[0]}"
                         for day, files in sorted(days.items()))
        report.problem("calendars", "$.verification.last_checked", f"K2: is not one day: {told}; run "
                       "python3 tools/derive_verification.py --all --date <today>")
    for day, files in sorted(days.items()):
        if day > today:
            report.problem(files[0], "$.verification.last_checked",
                           f"K2: is {day}, after today, {today}")


def main(argv: list[str] | None = None) -> int:
    args = dated_check_parser(__doc__).parse_args(argv)
    today = args.today or date.today().isoformat()
    report = Report("check_verification")
    files: list[str] = []
    try:
        files = calendar_files(args.root)
        compared = compared_calendars(args.root)
        calendars = [(file, "$", load_json(args.root, file)) for file in files]
        calendars += [(BUILT, f"$.calendars[{index}]", calendar)
                      for index, calendar in enumerate(read_full(args.root)["calendars"])]
        check_calendars(calendars, today, compared, report)
    except CannotRun as error:
        report.failed(error)
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        report.blocked(f"calendars: $: a calendar does not follow schema.json ({error!r})")
    return report.finish(f"{len(files)} calendars, 8 rules")


if __name__ == "__main__":
    raise SystemExit(main())

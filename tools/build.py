#!/usr/bin/env python3
"""Build settlement_calendar.json from the files in calendars/.

The built file holds "meta" (tools/registry_meta.json, with version read from VERSION) and
"calendars", sorted by calendar_id. The build reads no clock, so the same input always gives
the same bytes.

The last step writes each citation and each reason once per calendar (tools/built_format.py, ADR
0006). The build expands the result again and compares it with the full form, so nothing is lost.

A file in calendars/ holds the rules, and the dates read in the authority's documents. The build
applies the rules span by span (ADR 0003, D15), by the evidence of each span in
verification.coverage:

  rule_derived           each date a rule gives becomes an entry, with evidence rule_derived,
                         predicted true and the citation of the rule
  published              the rules check the authority's list: every date a rule gives must be
                         listed, and every listed closure must be a date a rule gives
  predicted              tools/predict.py gives the dates, if it has a predictor for the calendar
                         (ADR 0005, D27). They are never typed. Without a predictor, nothing is
                         generated. tools/prediction_exceptions.json withdraws the dates that an
                         authority moved, and each exception must match a predicted date (D32)
  unpublished            nothing is generated and nothing is checked

A rule with status closed is compared with closures, and one with status early_close with
early_closes: date, scope and time. A list that no rule of the calendar produces is not checked.
ad_hoc_closures and special_openings never are, because no rule produces them.

  (no option)  write settlement_calendar.json
  --check      rebuild in memory and compare byte for byte; writes nothing

Exits 1 when the committed file differs from the rebuilt one, when a calendar has no
calendar_id, when an id appears twice, when the rules or the predictions of a calendar and its
dates disagree, when an exception matches no predicted date, and when a calendar is larger than
the limit in tools/built_format.py (D36). Exits 2 when a file is missing or is not JSON, when a
calendar cannot be read as schema.json says, or when tools/prediction_exceptions.json has
another shape. tools/validate.py checks everything else, in calendars/ and in the built file.

Usage:
  python3 tools/build.py
  python3 tools/build.py --check
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from pathlib import Path
from typing import Any

from built_format import BUILT as OUTPUT
from built_format import MAX_CALENDAR_BYTES, compact, size
from built_format import expand as full_form
from common import (
    CannotRun,
    Report,
    argument_parser,
    calendar_files,
    generated_json,
    load_json,
    read_bytes,
    write_file,
)
from predict import EXCEPTIONS, PREDICTORS, Withdrawals, predicted_closures, read_withdrawals
from recurrence import rule_dates

META = "tools/registry_meta.json"
LIST_OF = {"closed": "closures", "early_close": "early_closes"}  # by the status of a rule
Key = tuple[str, ...]


def read_meta(root: Path) -> dict[str, Any]:
    meta = load_json(root, META)
    if not isinstance(meta, dict):
        raise CannotRun(f"{META}: $: is not an object")
    if "version" in meta:
        raise CannotRun(f"{META}: $.version: must not be here, because VERSION holds it")
    version = read_bytes(root / "VERSION", "VERSION").decode("utf-8", "replace").strip()
    return {**meta, "version": version}


def entry_key(entry: dict[str, Any]) -> Key:
    """What two entries of one list may not share: the date, and the scope if there is one."""
    return (entry["date"], entry["scope"]) if "scope" in entry else (entry["date"],)


def generated_entry(rule: dict[str, Any], day: date) -> dict[str, Any]:
    copied = ("name", "status", "early_close_time", "scope", "source_title", "source_url",
              "checked_on")
    return {
        "date": day.isoformat(),
        "predicted": True,
        "evidence": "rule_derived",
        **{field: rule[field] for field in copied if field in rule},
    }


def add_predictions(file: str, calendar: dict[str, Any], span: dict[str, Any],
                    built: dict[str, Any], report: Report, withdrawals: Withdrawals) -> None:
    """Add the predicted closures of one span. A predicted date that is typed is reported."""
    identity = calendar["calendar_id"]
    predicted = withdrawals.keep(identity, predicted_closures(identity, span))
    days = {entry["date"] for entry in predicted}
    for index, entry in enumerate(calendar["closures"]):
        if span["from"] <= entry["date"] <= span["to"] and (
            entry["date"] in days or entry["evidence"] == "predicted"
        ):
            report.problem(
                file, f"$.closures[{index}]",
                f"{entry['date']} is typed, but tools/predict.py gives the dates of a predicted span",
            )
    built["closures"].extend(predicted)


def expand(file: str, calendar: dict[str, Any], report: Report,
           withdrawals: Withdrawals) -> dict[str, Any]:
    """The calendar with the dates its rules and its predictor give. Reports each disagreement."""
    rules = calendar.get("rules") or []
    has_predictor = calendar.get("calendar_id") in PREDICTORS
    if not rules and not has_predictor:
        return calendar
    built = {**calendar, **{field: list(calendar[field]) for field in LIST_OF.values()}}
    ruled = {LIST_OF[rule["status"]] for rule in rules}
    for span in calendar["verification"]["coverage"]["sources"]:
        if span["evidence"] == "predicted" and has_predictor:
            add_predictions(file, calendar, span, built, report, withdrawals)
        if span["evidence"] not in ("published", "rule_derived"):
            continue
        first, last = date.fromisoformat(span["from"]), date.fromisoformat(span["to"])
        given: dict[tuple[str, Key], tuple[int, dict[str, Any]]] = {}
        for index, rule in enumerate(rules):
            field = LIST_OF[rule["status"]]
            for day in rule_dates(rule, first, last):
                entry = generated_entry(rule, day)
                other = given.setdefault((field, entry_key(entry)), (index, entry))[0]
                if other != index:
                    report.problem(
                        file, f"$.rules[{index}]", f"gives {day}, as does $.rules[{other}]"
                    )
        typed = {
            (field, entry_key(entry)): (f"$.{field}[{index}]", entry)
            for field in sorted(ruled)
            for index, entry in enumerate(calendar[field])
            if span["from"] <= entry["date"] <= span["to"]
        }
        if span["evidence"] == "rule_derived":
            for key in sorted(given.keys() & typed.keys()):
                report.problem(
                    file, typed[key][0],
                    f"{key[1][0]} is typed, but $.rules[{given[key][0]}] gives it in a "
                    "rule_derived span",
                )
            for (field, _), (_, entry) in given.items():
                built[field].append(entry)
            continue
        for key in sorted(given.keys() - typed.keys()):
            index, entry = given[key]
            report.problem(
                file, f"$.rules[{index}]",
                f"gives {' '.join(key[1])}, {entry['name']}, which {key[0]} does not list in a "
                "published span",
            )
        for key in sorted(typed.keys() - given.keys()):
            where, entry = typed[key]
            report.problem(
                file, where, f"{' '.join(key[1])}, {entry['name']}, is a date no rule gives"
            )
        for key in sorted(given.keys() & typed.keys()):
            index, entry = given[key]
            where, listed = typed[key]
            if entry.get("early_close_time") != listed.get("early_close_time"):
                report.problem(
                    file, f"{where}.early_close_time",
                    f"is {listed.get('early_close_time')}, but $.rules[{index}] gives "
                    f"{entry.get('early_close_time')}",
                )
    for field in ruled | ({"closures"} if has_predictor else set()):
        built[field].sort(key=entry_key)
    return built


def assemble(
    meta: dict[str, Any], calendars: Iterable[tuple[str, Any]], report: Report
) -> dict[str, Any]:
    """The full form of the registry, from (file name, content) pairs in any order."""
    by_id: dict[str, tuple[str, Any]] = {}
    for file, calendar in sorted(calendars, key=lambda pair: pair[0]):
        identity = calendar.get("calendar_id") if isinstance(calendar, dict) else None
        if not isinstance(identity, str):
            report.problem(file, "$.calendar_id", "is missing or not a string")
        elif identity in by_id:
            report.problem(file, "$.calendar_id", f"{identity} is already in {by_id[identity][0]}")
        else:
            by_id[identity] = (file, calendar)
    return {"meta": meta, "calendars": [by_id[identity][1] for identity in sorted(by_id)]}


def built_file(full: dict[str, Any], report: Report) -> bytes:
    """The bytes of settlement_calendar.json. Reports a loss, and a calendar over the limit."""
    built = compact(full)
    for index, calendar in enumerate(built["calendars"]):
        if size(calendar) > MAX_CALENDAR_BYTES:
            report.problem(
                OUTPUT, f"$.calendars[{index}]",
                f"{calendar['calendar_id']} has {size(calendar)} bytes, more than the limit of "
                f"{MAX_CALENDAR_BYTES} (ADR 0006, D36)",
            )
    if full_form(built) != full:
        report.problem(OUTPUT, "$", "does not expand to the full form (ADR 0006, D35)")
    return generated_json(built)


def main(argv: list[str] | None = None) -> int:
    parser = argument_parser(__doc__)
    parser.add_argument("--check", action="store_true", help="compare, and write nothing")
    args = parser.parse_args(argv)
    root: Path = args.root

    report = Report("build")
    calendars: list[tuple[str, Any]] = []
    try:
        withdrawals = read_withdrawals(root)
        for file in calendar_files(root):
            try:
                calendar = load_json(root, file)
                if isinstance(calendar, dict):
                    calendar = expand(file, calendar, report, withdrawals)
                calendars.append((file, calendar))
            except CannotRun as error:
                report.failed(error)
            except (KeyError, TypeError, ValueError, AttributeError) as error:
                report.blocked(f"{file}: $: does not follow schema.json ({error!r})")
        if not report.blockers:
            for index, identity, day in withdrawals.unused():
                report.problem(
                    EXCEPTIONS, f"$.exceptions[{index}]",
                    f"{identity} {day} matches no predicted date; remove it, or correct it",
                )
        full = assemble(read_meta(root), calendars, report)
        built = b"" if report.problems or report.blockers else built_file(full, report)
        if not report.problems and not report.blockers:
            if not args.check:
                write_file(root / OUTPUT, built)
            elif read_bytes(root / OUTPUT, OUTPUT) != built:
                report.problem(OUTPUT, "$", "differs from calendars/; run python3 tools/build.py")
    except CannotRun as error:
        report.failed(error)
    return report.finish(f"{len(calendars)} calendars")


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Validate calendars/*.json and settlement_calendar.json: the schema, then rules V1 to V17.

  V1   the file name is <calendar_id>.json, and no id appears twice
  V2   weekend and operating_hours are strictly increasing by effective_from, and so are
       cutoffs within one kind and day_type
  V3   the first weekend entry starts no later than generation_range[0]
  V4   generation_range[0] is not after generation_range[1]
  V5   every date in the dated lists (closures, ad_hoc_closures, special_openings and
       early_closes) is inside generation_range
  V6   closures and special_openings are strictly increasing by date; ad_hoc_closures and
       early_closes by date and then scope, where an entry with no scope comes first
  V7   a fully closed date (in closures, or closed in ad_hoc_closures) is in no other entry
  V8   coverage.from and coverage.to equal generation_range, and the spans tile it with no gap
       and no overlap
  V9   a span's unconfirmed and contradicted_by dates are inside the span
  V10  one source_url has one covers_to value within a calendar
  V11  a rule's effective_to is not before its effective_from
  V12  timezone is a known IANA time zone
  V13  calendar_id, fpml_business_center and country_code agree (ADR 0001, D3), and the id of a
       benchmark_publication calendar has three parts or more (ADR 0005, D30)
  V14  an id that starts with INTL-CLS is INTL-CLS-<CCY>, and currencies is [<CCY>]
  V15  an ad hoc early_close has not the date and scope of an entry in early_closes
  V16  operating_hours close after they open, once the day offsets are applied
  V17  a special_openings date is a weekend day under the weekend entry in force that day

The built file is checked against schema/built.schema.json, and then its two tables: every key that an
entry names is in its table, every row is used, and every key is the one of its content (ADR 0006,
D35). It is then expanded.

Both the files in calendars/ and the expanded calendars are checked against schema.json and rules V2
to V17, because the build adds the dates that the rules give. V1 checks the file names, and that no
id appears twice in either place.

A closure on a weekend day is allowed, because authorities list such dates. No text may end
with a line feed, which Python's "$" would let through the schema's patterns.

Exits 1 when a rule is broken, after printing every problem. Exits 2 when a file is missing or
is not JSON, or when the system has no time zone data. The V rules run on the calendars that
satisfy the schema.

Usage:
  python3 tools/validate.py
"""

from __future__ import annotations

import re
import zoneinfo
from collections.abc import Callable, Iterator
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import jsonschema
from built_format import BUILT as OUTPUT
from built_format import expand, table_problems
from common import CannotRun, Report, argument_parser, calendar_files, load_json

Problem = Callable[[str, str], None]
DATED = ("closures", "ad_hoc_closures", "special_openings", "early_closes")
CURRENCY_AREA_SCOPES = ("EU", "INTL")
BUILT_SCHEMA = "schema/built.schema.json"


def load_schema(root: Path, name: str, *entries: str) -> dict[str, Any]:
    """A schema that has these definitions."""
    schema = load_json(root, name)
    try:
        jsonschema.Draft7Validator.check_schema(schema)
        for entry in entries:
            schema["definitions"][entry]
    except (jsonschema.SchemaError, KeyError, TypeError) as error:
        raise CannotRun(f"{name}: $: is not a usable schema ({type(error).__name__})") from error
    return schema


def texts(node: Any, path: str = "$") -> Iterator[tuple[str, str]]:
    if isinstance(node, str):
        yield path, node
    elif isinstance(node, dict):
        for key, child in node.items():
            yield from texts(child, f"{path}.{key}")
    elif isinstance(node, list):
        for index, child in enumerate(node):
            yield from texts(child, f"{path}[{index}]")


def entry_point(schema: dict[str, Any], entry: str) -> dict[str, Any]:
    """The schema of one definition, so that each error names the exact field."""
    return {
        "$schema": schema["$schema"],
        "$ref": f"#/definitions/{entry}",
        "definitions": schema["definitions"],
    }


def check_schema(schema: dict[str, Any], file: str, data: Any, report: Report) -> bool:
    validator = jsonschema.Draft7Validator(
        schema,
        format_checker=jsonschema.Draft7Validator.FORMAT_CHECKER,
    )
    found = [(error.json_path, error.message) for error in validator.iter_errors(data)]
    found += [(path, "ends with a line feed") for path, text in texts(data) if text.endswith("\n")]
    for path, message in sorted(found):
        report.problem(file, path, message)
    return not found


def increasing(entries: list[tuple[str, tuple[str, ...]]], problem: Problem) -> None:
    """entries holds (json path, key) pairs. Dates are YYYY-MM-DD, so text order is date order."""
    for (_, previous), (where, current) in zip(entries, entries[1:], strict=False):
        if current <= previous:
            problem(where, f"{' '.join(current)} is not after {' '.join(previous)}")


def v1_file_name(calendar: dict[str, Any], file: str, problem: Problem) -> None:
    expected = f"calendars/{calendar['calendar_id']}.json"
    if file != expected:
        problem("$.calendar_id", f"needs the file name {expected}")


def v2_dated_lists(calendar: dict[str, Any], problem: Problem) -> None:
    for field in ("weekend", "operating_hours"):
        increasing(
            [
                (f"$.{field}[{index}].effective_from", (entry["effective_from"],))
                for index, entry in enumerate(calendar[field])
            ],
            problem,
        )
    groups: dict[tuple[str, str], list[tuple[str, tuple[str, ...]]]] = {}
    for index, entry in enumerate(calendar["cutoffs"]):
        groups.setdefault((entry["kind"], entry["day_type"]), []).append(
            (f"$.cutoffs[{index}].effective_from", (entry["effective_from"],))
        )
    for group in groups.values():
        increasing(group, problem)


def v3_first_weekend(calendar: dict[str, Any], problem: Problem) -> None:
    first, start = calendar["weekend"][0]["effective_from"], calendar["generation_range"][0]
    if first > start:
        problem("$.weekend[0].effective_from", f"{first} is after the range starts, {start}")


def v4_range_order(calendar: dict[str, Any], problem: Problem) -> None:
    start, end = calendar["generation_range"]
    if start > end:
        problem("$.generation_range", f"{start} is after {end}")


def v5_dates_in_range(calendar: dict[str, Any], problem: Problem) -> None:
    start, end = calendar["generation_range"]
    for field in DATED:
        for index, entry in enumerate(calendar[field]):
            if not start <= entry["date"] <= end:
                problem(f"$.{field}[{index}].date", f"{entry['date']} is outside {start}..{end}")


def v6_date_order(calendar: dict[str, Any], problem: Problem) -> None:
    for field in DATED:
        scoped = field in ("ad_hoc_closures", "early_closes")
        increasing(
            [
                (
                    f"$.{field}[{index}]",
                    (entry["date"], entry["scope"]) if scoped and "scope" in entry
                    else (entry["date"],),
                )
                for index, entry in enumerate(calendar[field])
            ],
            problem,
        )


def v7_closed_dates_stand_alone(calendar: dict[str, Any], problem: Problem) -> None:
    closed: dict[str, str] = {entry["date"]: "closures" for entry in calendar["closures"]}
    for entry in calendar["ad_hoc_closures"]:
        if entry["status"] == "closed":
            closed.setdefault(entry["date"], "ad_hoc_closures")
    for field in DATED[1:]:
        for index, entry in enumerate(calendar[field]):
            where = closed.get(entry["date"])
            if where is None or (where == field and entry["status"] == "closed"):
                continue  # Not a closed date, or the entry that closes it.
            problem(f"$.{field}[{index}].date", f"{entry['date']} is fully closed in {where}")


def v8_coverage_tiles_range(calendar: dict[str, Any], problem: Problem) -> None:
    start, end = calendar["generation_range"]
    coverage = calendar["verification"]["coverage"]
    at = "$.verification.coverage"
    for key, expected in (("from", start), ("to", end)):
        if coverage[key] != expected:
            problem(f"{at}.{key}", f"{coverage[key]} is not {expected}, as in generation_range")
    if start > end:
        return  # V4 reports it, and there is nothing to tile.
    day = timedelta(days=1)
    first, last = date.fromisoformat(start), date.fromisoformat(end)
    covered: date | None = None  # last day covered so far
    for index, span in enumerate(coverage["sources"]):
        where = f"{at}.sources[{index}]"
        begin, stop = date.fromisoformat(span["from"]), date.fromisoformat(span["to"])
        if begin > stop:
            problem(where, f"{begin} is after {stop}")
            continue
        if begin < first or stop > last:
            problem(where, f"{begin}..{stop} goes outside {start}..{end}")
        if covered is None:
            if begin > first:
                problem(where, f"leaves a gap from {start} to {begin - day}")
        elif begin <= covered:
            problem(where, f"{begin} overlaps the spans before it, which end on {covered}")
        elif (begin - covered).days > 1:
            problem(where, f"leaves a gap from {covered + day} to {begin - day}")
        covered = stop if covered is None else max(covered, stop)
    if covered is None:
        problem(f"{at}.sources", f"leaves a gap from {start} to {end}")
    elif covered < last:
        problem(f"{at}.sources", f"leaves a gap from {covered + day} to {end}")


def v9_doubts_in_span(calendar: dict[str, Any], problem: Problem) -> None:
    for index, span in enumerate(calendar["verification"]["coverage"]["sources"]):
        for field in ("unconfirmed", "contradicted_by"):
            for position, day in enumerate(span[field]):
                if not span["from"] <= day <= span["to"]:
                    problem(
                        f"$.verification.coverage.sources[{index}].{field}[{position}]",
                        f"{day} is outside {span['from']}..{span['to']}",
                    )


def v10_one_covers_to(calendar: dict[str, Any], problem: Problem) -> None:
    seen: dict[str, str] = {}
    for index, span in enumerate(calendar["verification"]["coverage"]["sources"]):
        for position, document in enumerate(span["documents"]):
            url, covers_to = document["source_url"], document["covers_to"]
            if seen.setdefault(url, covers_to) != covers_to:
                problem(
                    f"$.verification.coverage.sources[{index}].documents[{position}].covers_to",
                    f"is {covers_to}, but {url} already has {seen[url]}",
                )


def v11_rule_period(calendar: dict[str, Any], problem: Problem) -> None:
    for index, rule in enumerate(calendar["rules"]):
        start, end = rule["effective_from"], rule["effective_to"]
        if end is not None and end < start:
            problem(f"$.rules[{index}].effective_to", f"{end} is before {start}")


def v12_time_zone(calendar: dict[str, Any], problem: Problem) -> None:
    zones = zoneinfo.available_timezones()
    if not zones:
        raise CannotRun("timezone: $: this system has no IANA time zone data")
    if calendar["timezone"] not in zones:
        problem("$.timezone", f"{calendar['timezone']} is not an IANA time zone")


def v13_identity(calendar: dict[str, Any], problem: Problem) -> None:
    identity = calendar["calendar_id"]
    center, country = calendar["fpml_business_center"], calendar["country_code"]
    scope, dash, _ = identity.partition("-")
    benchmark = calendar["kind"] == "benchmark_publication"
    if benchmark and identity.count("-") < 2:
        problem("$.calendar_id", f"{identity} is not <scope>-<ADMINISTRATOR>-<BENCHMARK>")
    if not dash:
        if benchmark:
            if center is not None:
                problem("$.fpml_business_center", f"is {center}, but a benchmark needs null")
        elif center != identity:
            problem("$.fpml_business_center", f"is {center}, but the id {identity} is an FpML code")
        return
    if center is not None:
        problem("$.fpml_business_center", f"is {center}, but a scoped id needs null")
    if scope in CURRENCY_AREA_SCOPES:
        if country is not None:
            problem("$.country_code", f"is {country}, but the scope {scope} needs null")
    elif country != scope:
        problem("$.country_code", f"is {country}, but the id's scope is {scope}")


def v14_cls(calendar: dict[str, Any], problem: Problem) -> None:
    identity = calendar["calendar_id"]
    if not identity.startswith("INTL-CLS"):
        return
    match = re.fullmatch(r"INTL-CLS-([A-Z]{3})", identity)
    if match is None:
        problem("$.calendar_id", f"{identity} is not INTL-CLS-<CCY>")
    elif calendar["currencies"] != [match[1]]:
        problem("$.currencies", f"is {calendar['currencies']}, but the id needs ['{match[1]}']")


def v15_one_early_close(calendar: dict[str, Any], problem: Problem) -> None:
    planned = {(entry["date"], entry["scope"]) for entry in calendar["early_closes"]}
    for index, entry in enumerate(calendar["ad_hoc_closures"]):
        if entry["status"] == "early_close" and (entry["date"], entry["scope"]) in planned:
            problem(
                f"$.ad_hoc_closures[{index}]",
                f"{entry['date']} already has a {entry['scope']} early close in early_closes",
            )


def minutes(time: str, day_offset: int) -> int:
    """Minutes from the start of the business day's own calendar day."""
    return day_offset * 24 * 60 + int(time[:2]) * 60 + int(time[3:])


def v16_hours_have_a_length(calendar: dict[str, Any], problem: Problem) -> None:
    for index, entry in enumerate(calendar["operating_hours"]):
        opens = minutes(entry["open"], entry["open_day_offset"])
        closes = minutes(entry["close"], entry["close_day_offset"])
        if closes <= opens:
            problem(
                f"$.operating_hours[{index}].close",
                f"{entry['close']} (day {entry['close_day_offset']:+d}) is not after "
                f"{entry['open']} (day {entry['open_day_offset']:+d})",
            )


def v17_openings_on_weekend_days(calendar: dict[str, Any], problem: Problem) -> None:
    for index, entry in enumerate(calendar["special_openings"]):
        in_force = [w for w in calendar["weekend"] if w["effective_from"] <= entry["date"]]
        if not in_force:
            continue  # No weekend is recorded that early: V3 or V5 reports it.
        weekend = max(in_force, key=lambda w: w["effective_from"])
        if date.fromisoformat(entry["date"]).weekday() not in weekend["weekend_days"]:
            problem(
                f"$.special_openings[{index}].date",
                f"{entry['date']} is not a weekend day, under the weekend in force from "
                f"{weekend['effective_from']}",
            )


RULES = (
    v2_dated_lists,
    v3_first_weekend,
    v4_range_order,
    v5_dates_in_range,
    v6_date_order,
    v7_closed_dates_stand_alone,
    v8_coverage_tiles_range,
    v9_doubts_in_span,
    v10_one_covers_to,
    v11_rule_period,
    v12_time_zone,
    v13_identity,
    v14_cls,
    v15_one_early_close,
    v16_hours_have_a_length,
    v17_openings_on_weekend_days,
)


def check_rules(calendar: dict[str, Any], tagged: Callable[[str], Problem]) -> None:
    """V2 to V17 on one calendar. tagged gives the reporter for one rule's name."""
    for rule in RULES:
        rule(calendar, tagged(rule.__name__.split("_")[0].upper()))


def check_unique(entries: list[tuple[str, str, str]], report: Report) -> None:
    """V1, second half. entries holds (file, json path, calendar_id)."""
    first: dict[str, str] = {}
    for file, where, identity in entries:
        if identity in first:
            report.problem(file, where, f"V1: {identity} is already in {first[identity]}")
        else:
            first[identity] = file


def main(argv: list[str] | None = None) -> int:
    args = argument_parser(__doc__).parse_args(argv)
    root: Path = args.root
    report = Report("validate")
    identities: list[tuple[str, str, str]] = []
    count = 0
    try:
        schema = load_schema(root, "schema.json", "calendar", "registry")
        built_schema = load_schema(root, BUILT_SCHEMA, "calendar")
        calendar_schema = entry_point(schema, "calendar")
        for file in calendar_files(root):
            count += 1
            try:
                calendar = load_json(root, file)
                if not check_schema(calendar_schema, file, calendar, report):
                    continue
                identities.append((file, "$.calendar_id", calendar["calendar_id"]))

                def tagged(tag: str, file: str = file) -> Problem:
                    return lambda where, what: report.problem(file, where, f"{tag}: {what}")

                v1_file_name(calendar, file, tagged("V1"))
                check_rules(calendar, tagged)
            except CannotRun as error:
                report.failed(error)
        check_unique(identities, report)

        compacted = load_json(root, OUTPUT)
        usable = check_schema(built_schema, OUTPUT, compacted, report)
        if usable:
            for where, what in table_problems(compacted):
                report.problem(OUTPUT, where, f"{what} (ADR 0006, D35)")
                usable = False
        built = expand(compacted) if usable else None
        if built and check_schema(entry_point(schema, "registry"), OUTPUT, built, report):
            check_unique(
                [
                    (OUTPUT, f"$.calendars[{index}].calendar_id", calendar["calendar_id"])
                    for index, calendar in enumerate(built["calendars"])
                ],
                report,
            )
            for index, calendar in enumerate(built["calendars"]):

                def built_tagged(tag: str, at: str = f"$.calendars[{index}]") -> Problem:
                    return lambda where, what: report.problem(
                        OUTPUT, at + where.removeprefix("$"), f"{tag}: {what}"
                    )

                check_rules(calendar, built_tagged)
    except CannotRun as error:
        report.failed(error)
    return report.finish(f"{count} calendars")


if __name__ == "__main__":
    raise SystemExit(main())

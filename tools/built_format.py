"""The format of settlement_calendar.json, version 2.0.0 (ADR 0006).

A library. The full form is the one that definitions/registry of schema.json describes: every
entry has its own citation and, when it is predicted, its own reason. The built file writes each of
them once per calendar, in two tables:

  sources  source_title, source_url and checked_on, by a key such as s0123abcd
  reasons  a predicted_reason, by a key such as r0123abcd

An entry of the dated lists, of rules, weekend, operating_hours and cutoffs then has "source" in
place of the three fields, and "reason" in place of predicted_reason. Everything else stays where it
is. A key is the letter and the first 8 hexadecimal digits of the SHA-256 of its content, laid out
as every generated file is, so a new citation never renames the others.

  compact   the full form to the built format
  expand    back again, field by field (D35)

docs/built_format.md describes the format to somebody who writes a reader, and
schema/built.schema.json checks it.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

from common import CannotRun, ForbiddenValue, generated_json, load_json, parse_version, sha256

BUILT = "settlement_calendar.json"
FORMAT_VERSION = "2.0.0"
MAX_CALENDAR_BYTES = 750_000  # Raising it needs a line in an ADR (D36).

CITATION = ("source_title", "source_url", "checked_on")
CITED_LISTS = ("weekend", "rules", "closures", "ad_hoc_closures", "special_openings",
               "early_closes", "operating_hours", "cutoffs")
Json = dict[str, Any]


def key_of(letter: str, content: Any) -> str:
    return letter + sha256(generated_json(content))[:8]


def compact(full: Json, make_key: Callable[[str, Any], str] = key_of) -> Json:
    """The built format of a full form. The full form is not changed."""

    def entry_of(entry: Any, sources: Json, reasons: Json, where: str) -> Json:
        def key(letter: str, content: Any, table: Json) -> str:
            made = make_key(letter, content)
            if table.setdefault(made, content) != content:
                raise ForbiddenValue(f"{BUILT}: {where}: two contents have the key {made}")
            return made

        if not isinstance(entry, dict) or not entry.keys() >= set(CITATION) \
                or entry.keys() & {"source", "reason"}:
            raise CannotRun(f"{BUILT}: {where}: an entry does not follow schema.json")
        kept = {field: value for field, value in entry.items()
                if field not in (*CITATION, "predicted_reason")}
        kept["source"] = key("s", {field: entry[field] for field in CITATION}, sources)
        if "predicted_reason" in entry:
            kept["reason"] = key("r", entry["predicted_reason"], reasons)
        return kept

    calendars = []
    for calendar in full["calendars"]:
        sources: Json = {}
        reasons: Json = {}
        lists = {
            field: [entry_of(entry, sources, reasons, f"{calendar['calendar_id']}.{field}")
                    for entry in calendar[field]]
            for field in CITED_LISTS if field in calendar
        }
        calendars.append({**calendar, **lists, "sources": sources, "reasons": reasons})
    return {"meta": {**full["meta"], "format_version": FORMAT_VERSION}, "calendars": calendars}


def entries(calendar: Json) -> Iterator[tuple[str, Json]]:
    """(json path in the calendar, entry) for every entry that has a citation."""
    for field in CITED_LISTS:
        for index, entry in enumerate(calendar[field]):
            yield f"{field}[{index}]", entry


def table_problems(built: Json) -> list[tuple[str, str]]:
    """(json path, what is wrong) for the two tables of each calendar (D35)."""
    found = []
    for number, calendar in enumerate(built["calendars"]):
        at = f"$.calendars[{number}]"
        for field, letter, table in (("source", "s", "sources"), ("reason", "r", "reasons")):
            used = set()
            for where, entry in entries(calendar):
                if field in entry:
                    used.add(entry[field])
                    if entry[field] not in calendar[table]:
                        found.append((f"{at}.{where}.{field}",
                                      f"{entry[field]} is not in {table}"))
            for key, content in calendar[table].items():
                if key not in used:
                    found.append((f"{at}.{table}.{key}", "is used by no entry"))
                if key != key_of(letter, content):
                    found.append((f"{at}.{table}.{key}",
                                  f"is not the key of its content, {key_of(letter, content)}"))
    return found


def expand(built: Any) -> Json:
    """The full form. Refuses another major version, and a key that is in no table."""
    try:
        version = parse_version(str(built["meta"]["format_version"]))
        if version is None or version[0] != int(FORMAT_VERSION.split(".")[0]):
            raise CannotRun(
                f"{BUILT}: $.meta.format_version: is {built['meta']['format_version']}, and this "
                f"reader knows {FORMAT_VERSION}"
            )
        calendars = []
        for number, calendar in enumerate(built["calendars"]):
            full = {field: value for field, value in calendar.items()
                    if field not in ("sources", "reasons")}
            full.update({field: [] for field in CITED_LISTS})
            for where, entry in entries(calendar):
                kept = {k: v for k, v in entry.items() if k not in ("source", "reason")}
                for field, table in (("source", "sources"), ("reason", "reasons")):
                    if field in entry and entry[field] not in calendar[table]:
                        raise ForbiddenValue(
                            f"{BUILT}: $.calendars[{number}].{where}.{field}: {entry[field]} is not "
                            f"in {table}"
                        )
                kept.update(calendar["sources"][entry["source"]])
                if "reason" in entry:
                    kept["predicted_reason"] = calendar["reasons"][entry["reason"]]
                full[where.partition("[")[0]].append(kept)
            calendars.append(full)
        meta = {k: v for k, v in built["meta"].items() if k != "format_version"}
    except (KeyError, TypeError, AttributeError) as error:
        raise CannotRun(
            f"{BUILT}: $: does not follow schema/built.schema.json ({error!r})"
        ) from error
    return {"meta": meta, "calendars": calendars}


def read_full(root: Path) -> Json:
    """The full form of the built file of a repository."""
    return expand(load_json(root, BUILT))


def size(calendar: Json) -> int:
    """The bytes a calendar takes in the built file, where it is indented by 4 more spaces."""
    content = generated_json(calendar)
    return len(content) + 4 * content.count(b"\n")

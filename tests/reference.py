"""A minimal is_business_day, for the tests only. The Python wrapper comes in session S1c.

It follows docs/query_semantics.md for one calendar, taken from the built file: a date outside
the range raises (D4), a doubtful closure counts as closed with a flag (D6), a doubtful special
opening does not open the day (D12), and the answer carries the evidence of its span (D19).
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from functools import cache
from pathlib import Path
from typing import Any, NamedTuple

ROOT = Path(__file__).resolve().parent.parent
FIRM = ("published", "rule_derived")


class OutOfRange(ValueError):
    """The date is outside generation_range."""


class Answer(NamedTuple):
    is_open: bool
    doubtful: bool
    span_evidence: str


@cache
def built_calendars() -> dict[str, dict[str, Any]]:
    built = json.loads((ROOT / "settlement_calendar.json").read_text(encoding="utf-8"))
    return {calendar["calendar_id"]: calendar for calendar in built["calendars"]}


def ask(calendar: dict[str, Any], day: str) -> Answer:
    start, end = calendar["generation_range"]
    if not start <= day <= end:
        raise OutOfRange(f"{day} is outside {start}..{end}")
    span = next(s for s in calendar["verification"]["coverage"]["sources"]
                if s["from"] <= day <= s["to"])
    in_force = max((w for w in calendar["weekend"] if w["effective_from"] <= day),
                   key=lambda w: w["effective_from"])
    openings = [e for e in calendar["special_openings"] if e["date"] == day]
    closures = [e for e in calendar["closures"] if e["date"] == day]
    closures += [e for e in calendar["ad_hoc_closures"]
                 if e["date"] == day and e["status"] == "closed"]
    doubtful = any(e["evidence"] not in FIRM for e in [*openings, *closures])
    is_open = not closures and (
        date.fromisoformat(day).weekday() not in in_force["weekend_days"]
        or any(e["evidence"] in FIRM for e in openings)
    )
    return Answer(is_open, doubtful, span["evidence"])


def is_business_day(calendar: dict[str, Any], day: str) -> bool:
    return ask(calendar, day).is_open


def days(first: str, last: str) -> list[str]:
    start = date.fromisoformat(first)
    length = (date.fromisoformat(last) - start).days
    return [(start + timedelta(days=n)).isoformat() for n in range(length + 1)]


def entry(calendar: dict[str, Any], field: str, day: str) -> dict[str, Any]:
    """The one entry of a dated list on this day."""
    found = [e for e in calendar[field] if e["date"] == day]
    assert len(found) == 1, f"{field} has {len(found)} entries on {day}"
    return found[0]

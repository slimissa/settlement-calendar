"""The second engine: every question of docs/query_semantics.md, answered for the tests only.

It is written from that page and reads the full form that tools/built_format.py gives. It shares no
code with wrappers/python, and looks for no speed: one day at a time, straight from the lists. The
tests compare the two, and both answer tests/fixtures/queries/.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from functools import cache
from pathlib import Path
from typing import Any, NamedTuple

from built_format import read_full

ROOT = Path(__file__).resolve().parent.parent
# Strongest first (D38).
ORDER = ("published", "rule_derived", "tentative", "predicted", "unconfirmed")
FIRM = ORDER[:2]
KINDS = ("customer", "interbank", "securities")
Json = dict[str, Any]
Calendars = dict[str, Json]


class Refused(ValueError):
    """The question has no answer. code is the one of tests/fixtures/queries/cases.json."""

    code = "invalid_argument"


class OutOfRange(Refused):
    code = "out_of_range"


class Unpublished(Refused):
    code = "unpublished"


class UnknownCalendar(Refused):
    code = "unknown_calendar"


class NoCutoffData(Refused):
    code = "no_cutoff_data"


class NotABusinessDay(Refused):
    code = "not_a_business_day"


def strongest(evidence: list[str]) -> str:
    return next(value for value in ORDER if value in evidence)


def weakest(evidence: list[str]) -> str:
    return next(value for value in reversed(ORDER) if value in evidence)


@cache
def built_calendars() -> Calendars:
    built = read_full(ROOT)
    return {calendar["calendar_id"]: calendar for calendar in built["calendars"]}


# --- one calendar ---------------------------------------------------------------------------


def cause(kind: str, entry: Json, evidence: str) -> Json:
    return {
        "kind": kind,
        "name": entry.get("name"),
        "evidence": evidence,
        "source": {k: entry[k] for k in ("source_title", "source_url", "checked_on")},
        "reason": entry.get("predicted_reason"),
        "confidence": entry.get("prediction_confidence"),
    }


def in_range(calendar: Json, day: str) -> None:
    start, end = calendar["generation_range"]
    if not start <= day <= end:
        raise OutOfRange(f"{day} is outside {start}..{end}")


def member(calendar: Json, day: str) -> Json:
    """The first table of D38."""
    in_range(calendar, day)
    coverage = next(s["evidence"] for s in calendar["verification"]["coverage"]["sources"]
                    if s["from"] <= day <= s["to"])
    if coverage == "unpublished":
        raise Unpublished(f"nothing is published for {day}")

    def on_the_day(field: str) -> list[Json]:
        return [entry for entry in calendar[field] if entry["date"] == day]

    in_force = [w for w in calendar["weekend"] if w["effective_from"] <= day][-1]
    openings = on_the_day("special_openings")
    firm = [o for o in openings if o["evidence"] in FIRM]
    closing = []
    if date.fromisoformat(day).weekday() in in_force["weekend_days"] and not firm:
        doubtful = [cause("special_opening", o, o["evidence"]) for o in openings]
        closing += doubtful or [cause("weekend", in_force, coverage)]
    closing += [cause("closure", c, c["evidence"]) for c in on_the_day("closures")]
    closing += [cause("ad_hoc_closure", c, c["evidence"]) for c in on_the_day("ad_hoc_closures")
                if c["status"] == "closed"]
    causes = closing or [cause("special_opening", o, o["evidence"]) for o in firm]
    return {
        "calendar_id": calendar["calendar_id"],
        "open": not closing,
        "evidence": strongest([c["evidence"] for c in causes]) if causes else coverage,
        "coverage": coverage,
        "causes": causes,
    }


# --- several calendars ----------------------------------------------------------------------


def with_doubt(answer: Json) -> Json:
    return {**answer, "doubtful": answer["evidence"] in ORDER[2:]}


def joint(calendars: list[Json], day: str, mode: str) -> Json:
    for calendar in calendars:
        in_range(calendar, day)
    return together([member(calendar, day) for calendar in calendars], mode)


def together(members: list[Json], mode: str) -> Json:
    """The second table of D38."""
    opened = [m["evidence"] for m in members if m["open"]]
    closed = [m["evidence"] for m in members if not m["open"]]
    is_open = not closed if mode == "all" else bool(opened)
    if (mode, is_open) in (("all", True), ("any", False)):
        evidence = weakest(opened + closed)
    else:
        evidence = strongest(opened if is_open else closed)
    return with_doubt({"open": is_open, "evidence": evidence, "members": members})


def count(calendars: list[Json], start: str, end: str, mode: str) -> Json:
    if start > end:
        raise Refused(f"{start} is after {end}")
    for calendar in calendars:
        in_range(calendar, start)
        in_range(calendar, end)
    looked_at = [joint(calendars, day, mode) for day in days(start, end)[:-1]]
    return with_doubt({
        "days": sum(answer["open"] for answer in looked_at),
        "evidence": weakest([a["evidence"] for a in looked_at]) if looked_at else None,
    })


def step(calendars: list[Json], day: str, n: int, mode: str) -> Json:
    """n business days on or back (D43). The day itself is looked at only when n is 0."""
    for calendar in calendars:
        in_range(calendar, day)
    if n == 0:
        answer = joint(calendars, day, mode)
        if not answer["open"]:
            raise NotABusinessDay(f"{day} is not a business day")
        return with_doubt({"date": day, "evidence": answer["evidence"]})
    looked_at = []
    left = abs(n)
    while left:
        day = (date.fromisoformat(day) + timedelta(days=1 if n > 0 else -1)).isoformat()
        answer = joint(calendars, day, mode)
        looked_at.append(answer["evidence"])
        left -= answer["open"]
    return with_doubt({"date": day, "evidence": weakest(looked_at)})


# --- the questions of tests/fixtures/queries/ -------------------------------------------------


def day_of(text: str) -> str:
    if len(text) != len("YYYY-MM-DD"):
        raise Refused(f"{text} is not YYYY-MM-DD")
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError as error:
        raise Refused(str(error)) from error


def reply(registry: Calendars, question: Json) -> Json:
    """The answer to one question, or {"error": code}."""
    try:
        return {"answer": answer_to(registry, question)}
    except Refused as error:
        return {"error": error.code}


def answer_to(registry: Calendars, question: Json) -> Json:
    function = question["function"]
    ids = [question["id"]] if "id" in question else question["ids"]
    ids = [ids] if isinstance(ids, str) else list(dict.fromkeys(ids))
    if not ids:
        raise Refused("no calendar")
    for identity in ids:
        if identity not in registry:
            raise UnknownCalendar(identity)
    calendars = [registry[identity] for identity in ids]
    if function == "can_settle_at":
        if question.get("kind") not in (None, *KINDS):
            raise Refused("unknown kind")
        if datetime.fromisoformat(question["moment"]).utcoffset() is None:
            raise Refused("the moment has no offset")
        raise NoCutoffData("no cut-off is recorded")
    mode = question["mode"]
    if mode not in ("all", "any"):
        raise Refused(f"unknown mode {mode}")
    if function == "business_days_between":
        return count(calendars, day_of(question["start"]), day_of(question["end"]), mode)
    day = day_of(question["date"])
    if function == "is_business_day":
        return joint(calendars, day, mode)
    steps = {"next_business_day": 1, "previous_business_day": -1}
    return step(calendars, day, steps[function] if function in steps else question["n"], mode)


# --- shorter forms, for the tests of one calendar ---------------------------------------------


class Short(NamedTuple):
    is_open: bool
    doubtful: bool
    coverage: str


def ask(calendar: Json, day: str) -> Short:
    answer = with_doubt(member(calendar, day))
    return Short(answer["open"], answer["doubtful"], answer["coverage"])


def is_business_day(calendar: Json, day: str) -> bool:
    return ask(calendar, day).is_open


def days(first: str, last: str) -> list[str]:
    start = date.fromisoformat(first)
    length = (date.fromisoformat(last) - start).days
    return [(start + timedelta(days=n)).isoformat() for n in range(length + 1)]


def entry(calendar: Json, field: str, day: str) -> Json:
    """The one entry of a dated list on this day."""
    found = [e for e in calendar[field] if e["date"] == day]
    assert len(found) == 1, f"{field} has {len(found)} entries on {day}"
    return found[0]

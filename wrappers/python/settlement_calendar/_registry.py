"""Reading the built file, and answering questions from it."""

from __future__ import annotations

import json
import re
from bisect import bisect_right
from collections.abc import Callable, Iterable
from datetime import date, datetime, timedelta
from importlib import resources
from os import PathLike
from pathlib import Path
from typing import Any

from ._answers import (
    BASES,
    CLASSES,
    EVIDENCE,
    FIRM,
    RANK,
    Answer,
    Calendar,
    Cause,
    DayCount,
    MemberAnswer,
    Source,
    Verification,
)
from ._errors import (
    InvalidData,
    NoCutoffData,
    OutOfRange,
    UnknownCalendar,
    Unpublished,
    UnsupportedFormat,
)

FORMAT_MAJOR = 2
MODES = ("all", "any")
CUTOFF_KINDS = ("customer", "interbank", "securities")
UNPUBLISHED = "unpublished"
# The entries that can hold a status, an evidence or a scope, and the statuses each may have.
STATUSES = {
    "rules": {"closed", "early_close"},
    "closures": {"closed"},
    "ad_hoc_closures": {"closed", "delayed_open", "early_close"},
    "special_openings": {"open"},
    "early_closes": {"early_close"},
}
SCOPES = {"trading", "settlement"}
ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
Json = dict[str, Any]


# --- reading the file -----------------------------------------------------------------------


def _stored_date(text: Any) -> date:
    if not isinstance(text, str) or not ISO_DATE.fullmatch(text):
        raise InvalidData(f"{text!r} is not a date")
    try:
        return date.fromisoformat(text)
    except ValueError as error:
        raise InvalidData(f"{text!r} is not a date") from error


def _known(value: Any, allowed: Iterable[str], what: str) -> str:
    if not isinstance(value, str) or value not in allowed:
        raise InvalidData(f"{value!r} is not a known {what}")
    return value


class _Calendar:
    """One calendar, with its lists indexed by day. Built when the file is loaded."""

    def __init__(self, data: Json) -> None:
        verified = data["verification"]
        self.about = Calendar(
            calendar_id=data["calendar_id"],
            name=data["name"],
            kind=data["kind"],
            authority=data["authority"]["name"],
            country=data["country_code"],
            currencies=tuple(data["currencies"]),
            timezone=data["timezone"],
            first_day=_stored_date(data["generation_range"][0]),
            last_day=_stored_date(data["generation_range"][1]),
            verification=Verification(
                verification_class=_known(verified["class"], CLASSES, "class"),
                basis=_known(verified["basis"], BASES, "basis"),
                last_checked=_stored_date(verified["last_checked"]),
                note=verified["reference_note"],
            ),
        )
        if self.about.first_day > self.about.last_day:
            raise InvalidData("the range ends before it starts")
        sources = {
            key: Source(row["source_title"], row["source_url"], _stored_date(row["checked_on"]))
            for key, row in data["sources"].items()
        }
        reasons = data["reasons"]

        def source_of(entry: Json) -> Source:
            if entry["source"] not in sources:
                raise InvalidData(f"the key {entry['source']!r} is not in sources")
            return sources[entry["source"]]

        def cause_of(kind: str, entry: Json) -> Cause:
            reason = None
            if "reason" in entry:
                if entry["reason"] not in reasons:
                    raise InvalidData(f"the key {entry['reason']!r} is not in reasons")
                reason = reasons[entry["reason"]]
            return Cause(kind, entry["name"], entry["evidence"], source_of(entry), reason,
                         entry.get("prediction_confidence"))

        for field, allowed in STATUSES.items():
            for entry in data[field]:
                _known(entry["status"], allowed, f"status in {field}")
                if field != "rules":
                    _known(entry["evidence"], EVIDENCE, "evidence")
                if "scope" in entry:
                    _known(entry["scope"], SCOPES, "scope")
        for field in ("rules", "early_closes", "operating_hours", "cutoffs"):
            for entry in data[field]:
                source_of(entry)

        self._set_spans(verified["coverage"]["sources"])
        self._set_weekends([(_stored_date(entry["effective_from"]), frozenset(entry["weekend_days"]),
                             source_of(entry)) for entry in data["weekend"]])
        self._openings: dict[date, list[Cause]] = {}
        self._closures: dict[date, list[Cause]] = {}
        for field, kind, index in (
            ("special_openings", "special_opening", self._openings),
            ("closures", "closure", self._closures),
            ("ad_hoc_closures", "ad_hoc_closure", self._closures),
        ):
            for entry in data[field]:
                cause = cause_of(kind, entry)
                day = _stored_date(entry["date"])
                if entry["status"] in ("closed", "open"):
                    index.setdefault(day, []).append(cause)

    def _set_spans(self, spans: list[Json]) -> None:
        """The stretches of days with one evidence. They must cover the range without a gap."""
        self._span_starts: list[date] = []
        self._coverage: list[str] = []
        expected = self.about.first_day
        for span in spans:
            start, end = _stored_date(span["from"]), _stored_date(span["to"])
            if start != expected or end < start:
                raise InvalidData(f"the coverage span from {start} to {end} should start on "
                                  f"{expected}")
            self._span_starts.append(start)
            self._coverage.append(_known(span["evidence"], (*EVIDENCE, UNPUBLISHED), "evidence"))
            expected = end + timedelta(days=1)
        if expected != self.about.last_day + timedelta(days=1):
            raise InvalidData(f"the coverage ends before {self.about.last_day}")

    def _set_weekends(self, weekends: list[tuple[date, frozenset[int], Source]]) -> None:
        for _, days, _ in weekends:
            if not days <= set(range(7)):
                raise InvalidData(f"{sorted(map(str, days))} are not days of the week, 0 to 6")
        starts = [start for start, _, _ in weekends]
        if not starts or starts[0] > self.about.first_day or starts != sorted(set(starts)):
            raise InvalidData("the weekend is not known on every day of the range, or not in order")
        self._weekend_starts = starts
        # The weekend takes the evidence of the span (D38), so there is one cause for each of them.
        self._weekends = [
            (days, {evidence: Cause("weekend", None, evidence, source) for evidence in EVIDENCE})
            for _, days, source in weekends
        ]

    def check_range(self, day: date) -> None:
        if not self.about.first_day <= day <= self.about.last_day:
            raise OutOfRange(f"{self.about.calendar_id}: {day} is outside the range, "
                             f"{self.about.first_day} to {self.about.last_day}")

    def look_at(self, day: date) -> tuple[bool, str, str, tuple[Cause, ...]]:
        """(open, evidence, coverage, causes) of a day inside the range. The first table of D38."""
        coverage = self._coverage[bisect_right(self._span_starts, day) - 1]
        if coverage == UNPUBLISHED:
            raise Unpublished(
                f"{self.about.calendar_id}: {self.about.authority} has published nothing for {day}, "
                f"which is inside the range, {self.about.first_day} to {self.about.last_day}"
            )
        weekend_days, weekend = self._weekends[bisect_right(self._weekend_starts, day) - 1]
        openings = self._openings.get(day, [])
        firm = [cause for cause in openings if cause.evidence in FIRM]
        closing = []
        if day.weekday() in weekend_days and not firm:
            closing += openings or [weekend[coverage]]
        closing += self._closures.get(day, [])
        causes = closing or firm
        if not causes:
            return True, coverage, coverage, ()
        evidence = min((cause.evidence for cause in causes), key=RANK.__getitem__)
        return not closing, evidence, coverage, tuple(causes)


# --- the arguments of a question --------------------------------------------------------------


def _asked_date(value: Any, name: str) -> date:
    if isinstance(value, datetime):
        raise TypeError(f"{name} is a datetime: its day depends on a time zone that the call does "
                        "not name; pass a date")
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        raise TypeError(f"{name} must be a date or a YYYY-MM-DD string, not "
                        f"{type(value).__name__}")
    if not ISO_DATE.fullmatch(value):
        raise ValueError(f"{name} is {value!r}, not YYYY-MM-DD")
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise ValueError(f"{name} is {value!r}, which is not a day of the calendar") from error


def _asked_mode(mode: Any) -> str:
    if not isinstance(mode, str):
        raise TypeError(f"mode must be a string, not {type(mode).__name__}")
    if mode not in MODES:
        raise ValueError(f"mode is {mode!r}, not 'all' or 'any'")
    return mode


def _joint(mode: str, looks: list[tuple[bool, str]]) -> tuple[bool, str]:
    """(open, evidence) of several calendars together. The second table of D38."""
    opened = [evidence for is_open, evidence in looks if is_open]
    closed = [evidence for is_open, evidence in looks if not is_open]
    is_open = not closed if mode == "all" else bool(opened)
    if is_open == (mode == "all"):  # It took every member.
        return is_open, max(opened + closed, key=RANK.__getitem__)
    return is_open, min(opened if is_open else closed, key=RANK.__getitem__)


# --- the registry ---------------------------------------------------------------------------


class Registry:
    """The calendars of one built file. load() makes one."""

    def __init__(self, data: Any) -> None:
        _check_format(data)
        self._calendars: dict[str, _Calendar] = {}
        try:
            self._version = str(data["meta"]["version"])
            calendars = list(data["calendars"])
        except (KeyError, TypeError) as error:
            raise InvalidData(f"the file does not follow its format ({error!r})") from error
        for number, content in enumerate(calendars):
            name = content.get("calendar_id") if isinstance(content, dict) else None
            where = name if isinstance(name, str) else f"calendar number {number + 1}"
            try:
                calendar = _Calendar(content)
            except InvalidData as error:
                raise InvalidData(f"{where}: {error}") from error
            except (KeyError, TypeError, ValueError, AttributeError, IndexError) as error:
                raise InvalidData(f"{where}: does not follow the format ({error!r})") from error
            if where in self._calendars:
                raise InvalidData(f"{where}: is there twice")
            self._calendars[where] = calendar

    def __repr__(self) -> str:
        return f"<Registry {self._version}, {len(self._calendars)} calendars>"

    @property
    def version(self) -> str:
        """The release of the data, such as 1.2.3."""
        return self._version

    @property
    def calendar_ids(self) -> tuple[str, ...]:
        return tuple(self._calendars)

    def calendar(self, calendar_id: str) -> Calendar:
        """What one calendar is: its name, its authority, its range and so on."""
        return self._one(calendar_id).about

    def is_business_day(
        self, ids: str | Iterable[str], date: date | str, mode: str = "all"
    ) -> Answer:
        """Whether a day is a business day on every calendar ("all"), or on at least one ("any").

        ids is one id or several. The answer is true when the day is a business day, so it can be
        used in an if. It also says how well that is known, and why each calendar is closed.
        """
        calendars, day, mode = self._several(ids), _asked_date(date, "date"), _asked_mode(mode)
        for calendar in calendars:
            calendar.check_range(day)
        members = tuple(
            MemberAnswer(calendar.about.calendar_id, *calendar.look_at(day))
            for calendar in calendars
        )
        is_open, evidence = _joint(mode, [(m.open, m.evidence) for m in members])
        return Answer(day, mode, is_open, evidence, members)

    def business_days_between(
        self, ids: str | Iterable[str], start: date | str, end: date | str, mode: str = "all"
    ) -> DayCount:
        """The number of business days from start, included, to end, excluded."""
        calendars, mode = self._several(ids), _asked_mode(mode)
        first, last = _asked_date(start, "start"), _asked_date(end, "end")
        if first > last:
            raise ValueError(f"start, {first}, is after end, {last}")
        for calendar in calendars:
            calendar.check_range(first)
            calendar.check_range(last)
        look: list[Callable[[date], tuple[bool, str, str, tuple[Cause, ...]]]]
        look = [calendar.look_at for calendar in calendars]
        days = 0
        weakest: str | None = None
        for number in range((last - first).days):
            day = first + timedelta(days=number)
            is_open, evidence = _joint(mode, [ask(day)[:2] for ask in look])
            days += is_open
            if weakest is None or RANK[evidence] > RANK[weakest]:
                weakest = evidence
        return DayCount(first, last, mode, days, weakest)

    def can_settle_at(self, calendar_id: str, moment: datetime, kind: str | None = None) -> bool:
        """Not answered yet: the registry has no cut-off times, so this always raises NoCutoffData.

        moment is a datetime with a UTC offset. kind is customer, interbank or securities.
        """
        calendar = self._one(calendar_id)
        if not isinstance(moment, datetime):
            raise TypeError(f"moment must be a datetime, not {type(moment).__name__}")
        if moment.utcoffset() is None:
            raise ValueError(f"moment is {moment}, with no UTC offset")
        if kind is not None and not isinstance(kind, str):
            raise TypeError(f"kind must be a string or None, not {type(kind).__name__}")
        if kind is not None and kind not in CUTOFF_KINDS:
            raise ValueError(f"kind is {kind!r}, not one of {', '.join(CUTOFF_KINDS)}")
        raise NoCutoffData(
            f"{calendar.about.calendar_id}: no cut-off is recorded for {moment.isoformat()}"
        )

    def _one(self, calendar_id: Any) -> _Calendar:
        if not isinstance(calendar_id, str):
            raise TypeError(f"a calendar id must be a string, not {type(calendar_id).__name__}")
        if calendar_id not in self._calendars:
            raise UnknownCalendar(f"{calendar_id!r} is not a calendar of this registry")
        return self._calendars[calendar_id]

    def _several(self, ids: Any) -> list[_Calendar]:
        """The calendars asked, in order and without repeats. A string is one id."""
        if isinstance(ids, str):
            return [self._one(ids)]
        if not isinstance(ids, Iterable):
            raise TypeError(f"ids must be an id or several, not {type(ids).__name__}")
        found = {calendar.about.calendar_id: calendar for calendar in map(self._one, ids)}
        if not found:
            raise ValueError("ids is empty")
        return list(found.values())


def _check_format(data: Any) -> None:
    meta = data.get("meta") if isinstance(data, dict) else None
    if not isinstance(meta, dict):
        raise InvalidData("the file has no meta object")
    version = meta.get("format_version")
    match = re.fullmatch(r"([0-9]+)\.[0-9]+\.[0-9]+", version) if isinstance(version, str) else None
    if match is None or int(match[1]) != FORMAT_MAJOR:
        raise UnsupportedFormat(
            f"the file has format {version}, and this package reads format {FORMAT_MAJOR}"
        )


def load(path: str | PathLike[str] | None = None) -> Registry:
    """The registry of a built file: the one in this package, or the one at path."""
    if path is None:
        raw = resources.files(__package__).joinpath("data/settlement_calendar.json").read_bytes()
    else:
        raw = Path(path).read_bytes()
    try:
        data = json.loads(raw.decode("utf-8"))
    except ValueError as error:
        raise InvalidData(f"the file is not JSON ({error})") from error
    return Registry(data)

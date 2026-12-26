"""The answers of the registry. All of them are frozen, and compare by value."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

# Strongest first.
EVIDENCE = ("published", "rule_derived", "tentative", "predicted", "unconfirmed")
FIRM = frozenset(EVIDENCE[:2])
CLASSES = ("reference_compared", "source_verified", "single_source", "ci_unreachable")
BASES = ("divergence_report", "fetcher:implemented", "ci_network", "curated")
RANK = {evidence: rank for rank, evidence in enumerate(EVIDENCE)}


@dataclass(frozen=True, slots=True)
class Source:
    """The authority's document that gives a value, and the day it was last read."""

    title: str
    url: str
    checked_on: date


@dataclass(frozen=True, slots=True)
class Cause:
    """One reason why a day is closed, or the special opening that opens it.

    kind is weekend, closure, ad_hoc_closure or special_opening. A weekend has no name. reason and
    confidence (high, medium or low) are there for a prediction only.
    """

    kind: str
    name: str | None
    evidence: str
    source: Source
    reason: str | None = None
    confidence: str | None = None


@dataclass(frozen=True, slots=True)
class MemberAnswer:
    """The answer of one calendar. It is true when the calendar is open.

    coverage is the evidence of the stretch of days that holds the date.
    """

    calendar_id: str
    open: bool
    evidence: str
    coverage: str
    causes: tuple[Cause, ...]

    @property
    def doubtful(self) -> bool:
        return self.evidence not in FIRM

    def __bool__(self) -> bool:
        return self.open


@dataclass(frozen=True, slots=True)
class Answer:
    """The answer of all the calendars asked together. It is true when the day is a business day.

    doubtful is true when the answer rests on something weaker than a list or a rule of the
    authority, for an open day too.
    """

    date: date
    mode: str
    open: bool
    evidence: str
    members: tuple[MemberAnswer, ...]

    @property
    def doubtful(self) -> bool:
        return self.evidence not in FIRM

    def __bool__(self) -> bool:
        return self.open


@dataclass(frozen=True, slots=True)
class DayCount:
    """The business days from start, included, to end, excluded. It is true when there is one.

    evidence is that of the weakest day looked at, and None when start equals end.
    """

    start: date
    end: date
    mode: str
    days: int
    evidence: str | None

    @property
    def doubtful(self) -> bool:
        return self.evidence is not None and self.evidence not in FIRM

    def __bool__(self) -> bool:
        return self.days != 0


@dataclass(frozen=True, slots=True)
class Verification:
    """How a calendar is verified. This is about the calendar, not about a date.

    How well a date is known is the evidence of an answer. verification_class is reference_compared,
    source_verified, single_source or ci_unreachable: kinds of evidence, not a ranking. basis is what
    it rests on, and note says it in a sentence. last_checked is the day the class was computed, not
    the day a source was read: that is checked_on, in a Source.
    """

    verification_class: str
    basis: str
    last_checked: date
    note: str


@dataclass(frozen=True, slots=True)
class Calendar:
    """What a calendar is. A question about a day outside first_day to last_day raises."""

    calendar_id: str
    name: str
    kind: str
    authority: str
    country: str | None
    currencies: tuple[str, ...]
    timezone: str
    first_day: date
    last_day: date
    verification: Verification

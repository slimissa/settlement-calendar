"""Predicted closing days, for the years after an authority's list (ADR 0005, D27).

A library, like recurrence.py. PREDICTORS holds, by calendar_id, the function that gives the dates
of one year and the documents the dates rest on. tools/build.py asks it for every span whose
evidence is predicted. A calendar that is not in the table gets no predicted date.

tools/prediction_exceptions.json withdraws predicted dates, one by one, when an authority has moved
or cancelled them (D32). The new date, if there is one, is typed in calendars/.

A predicted date is not a rule_derived one: the authority can still move it or add another. Each
entry says why it was predicted, on which day, and how sure the prediction is.

Tokyo. The Act Concerning National Holidays names sixteen days (Article 2). When one of them falls
on a Sunday, the nearest later day that is not one of the sixteen is a holiday (Article 3,
paragraph 2). A day between two of them is a holiday (Article 3, paragraph 3). Banks also close
from 31 December to 3 January. Two of the sixteen are the equinoxes, announced each February for
the next year.

London. The list of England and Wales has eight days a year. One that falls on a weekend is not
listed: its substitute weekday is. A proclamation can move a day or add one.

New York. Section 24 of the General Construction Law names the days. A Sunday moves to the Monday
after it, and a Saturday stays on the Saturday. Lincoln's Birthday, Flag Day and election day are
in the law and are not predicted: the State marks the first and the last as days on which the
Reserve Bank is open, and its lists leave out Flag Day, which is a Sunday (D31).

Only whole numbers are used, so that every machine gives the same dates. Nothing here reads the
clock: PREDICTED_AS_OF is the day this module was last reviewed.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path
from typing import Any, NamedTuple

from common import CannotRun, load_json, parse_date
from recurrence import easter_sunday, last_weekday, nth_weekday

PREDICTED_AS_OF = "2026-12-25"
ONE_DAY = timedelta(days=1)

# The years for which the formula of the equinoxes was compared with a second method.
EQUINOX_YEARS = range(1980, 2100)
# (year, month) of the equinoxes less than 30 minutes from midnight in Japan. tests/test_predict.py
# computes them again. Those before 2028 are in the lists that were read, so no entry carries them.
NEAR_MIDNIGHT = frozenset({
    (1983, 9), (1989, 3), (1993, 3), (2012, 9), (2026, 3),
    (2041, 9), (2045, 9), (2055, 3), (2059, 3), (2074, 9), (2088, 3), (2092, 3),
})

HOLIDAY_ACT = "the Act Concerning National Holidays"
UNLISTED = "The list for this year has not been read."


class Prediction(NamedTuple):
    day: date
    name: str
    reason: str
    confidence: str  # high, medium or low
    basis: str  # what the date rests on: a key of Predictor.documents


class Predictor(NamedTuple):
    year: Callable[[int], list[Prediction]]
    documents: dict[str, str]  # by basis, the source_url of a document of the span


def equinox(year: int, month: int) -> date:
    """The day of the March or the September equinox in Japan, by the usual formula."""
    if year not in EQUINOX_YEARS:
        raise ValueError(f"the equinoxes of {year} were not checked")
    constant = {3: 20_843_100, 9: 23_248_800}[month]
    since = year - EQUINOX_YEARS.start
    return date(year, month, (constant + 242_194 * since) // 1_000_000 - since // 4)


def monday(year: int, month: int, n: int) -> date:
    """The nth Monday of a month, for an n that every month has."""
    first = date(year, month, 1)
    return first + timedelta(days=-first.weekday() % 7 + 7 * (n - 1))


def national_holidays(year: int) -> dict[date, Prediction]:
    """The sixteen days of Article 2."""
    named = f"Article 2 of {HOLIDAY_ACT} fixes the day. {UNLISTED}"
    found = [
        Prediction(day, name, named, "high", "national")
        for day, name in (
            (date(year, 1, 1), "New Year's Day"),
            (monday(year, 1, 2), "Coming of Age Day"),
            (date(year, 2, 23), "The Emperor's Birthday"),
            (date(year, 4, 29), "Showa Day"),
            (date(year, 5, 3), "Constitution Memorial Day"),
            (date(year, 5, 4), "Greenery Day"),
            (date(year, 5, 5), "Children's Day"),
            (monday(year, 7, 3), "Marine Day"),
            (date(year, 8, 11), "Mountain Day"),
            (monday(year, 9, 3), "Respect for the Aged Day"),
            (monday(year, 10, 2), "Sports Day"),
            (date(year, 11, 3), "Culture Day"),
            (date(year, 11, 23), "Labor Thanksgiving Day"),
        )
    ]
    found.append(Prediction(
        date(year, 2, 11), "National Foundation Day",
        f"A Cabinet Order under {HOLIDAY_ACT} fixes the day. {UNLISTED}", "high", "national",
    ))
    for month, name in ((3, "Vernal Equinox Day"), (9, "Autumnal Equinox Day")):
        near = (year, month) in NEAR_MIDNIGHT
        found.append(Prediction(
            equinox(year, month), name,
            "The computed day of the equinox in Japan. The day is announced in February of the "
            "year before."
            + (" The equinox is less than 30 minutes from midnight." if near else ""),
            "low" if near else "medium", "national",
        ))
    return {holiday.day: holiday for holiday in found}


def tokyo(year: int) -> list[Prediction]:
    """The days on which banks in Tokyo are closed, weekend days included, in date order."""
    national = national_holidays(year)
    closed = dict(national)
    for day, holiday in national.items():
        if day.weekday() == 6:
            substitute = day + ONE_DAY
            while substitute in national:
                substitute += ONE_DAY
            closed[substitute] = Prediction(
                substitute, "Substitute holiday",
                f"{holiday.name} falls on a Sunday, so the nearest later day that is not a national "
                f"holiday is one (Article 3, paragraph 2, of {HOLIDAY_ACT}).",
                holiday.confidence, "national",
            )
        between, after = day + ONE_DAY, day + 2 * ONE_DAY
        if after in national and between not in closed:
            closed[between] = Prediction(
                between, "Holiday between two national holidays",
                f"It falls between {holiday.name} and {national[after].name} (Article 3, "
                f"paragraph 3, of {HOLIDAY_ACT}).",
                max(holiday.confidence, national[after].confidence,
                    key=("high", "medium", "low").index),
                "national",
            )
    for month, number in ((1, 2), (1, 3), (12, 31)):
        day = date(year, month, number)
        closed.setdefault(day, Prediction(
            day, "Bank holiday, 31 December to 3 January",
            "Banks close from 31 December to 3 January every year.", "high", "bank",
        ))
    return [closed[day] for day in sorted(closed)]


def london(year: int) -> list[Prediction]:
    """The bank holidays of England and Wales, as the published list writes them."""
    sure = f"The published list has this day every year. {UNLISTED}"
    may = f"The published list has this day in most years, and a proclamation can move it. {UNLISTED}"
    moved = ("The day itself falls on a weekend, and the published list then names this weekday. "
             f"{UNLISTED}")
    substitute = " (substitute day)"
    new_year, christmas = date(year, 1, 1), date(year, 12, 25)
    easter = easter_sunday(year)
    days = [
        (easter - 2 * ONE_DAY, "Good Friday", sure),
        (easter + ONE_DAY, "Easter Monday", sure),
        (monday(year, 5, 1), "Early May bank holiday", may),
        (last_weekday(year, 5, 0), "Spring bank holiday", may),
        (last_weekday(year, 8, 0), "Summer bank holiday", sure),
    ]
    if new_year.weekday() < 5:
        days.append((new_year, "New Year's Day", sure))
    else:
        days.append((monday(year, 1, 1), "New Year's Day" + substitute, moved))
    christmas_name, boxing_name = "Christmas Day", "Boxing Day"
    after = christmas.weekday()
    if after == 4:  # Friday 25, then Monday 28.
        days += [(christmas, christmas_name, sure),
                 (date(year, 12, 28), boxing_name + substitute, moved)]
    elif after == 5:  # Saturday 25 and Sunday 26: Monday 27 and Tuesday 28.
        days += [(date(year, 12, 27), christmas_name + substitute, moved),
                 (date(year, 12, 28), boxing_name + substitute, moved)]
    elif after == 6:  # Sunday 25: Boxing Day stays on Monday 26, and Christmas Day moves past it.
        days += [(date(year, 12, 26), boxing_name, sure),
                 (date(year, 12, 27), christmas_name + substitute, moved)]
    else:
        days += [(christmas, christmas_name, sure), (date(year, 12, 26), boxing_name, sure)]
    return [
        Prediction(day, name, reason, "medium" if day.month == 5 else "high", "list")
        for day, name, reason in sorted(days)
    ]


def new_york(year: int) -> list[Prediction]:
    """The days that the State lists and on which the New York Reserve Bank does not operate."""
    law = "Section 24 of the New York General Construction Law names the day."
    fourth_thursday = nth_weekday(year, 11, 3, 4)
    if fourth_thursday is None:
        raise ValueError(f"November {year} has no fourth Thursday")
    found = []
    for day, name in (
        (date(year, 1, 1), "New Year's Day"),
        (monday(year, 1, 3), "Dr. Martin Luther King, Jr. Day"),
        (monday(year, 2, 3), "Washington's Birthday (Presidents' Day)"),
        (last_weekday(year, 5, 0), "Memorial Day"),
        (date(year, 6, 19), "Juneteenth"),
        (date(year, 7, 4), "Independence Day"),
        (monday(year, 9, 1), "Labor Day"),
        (monday(year, 10, 2), "Columbus Day/Indigenous People's Day"),
        (date(year, 11, 11), "Veterans' Day"),
        (fourth_thursday, "Thanksgiving Day"),
        (date(year, 12, 25), "Christmas Day"),
    ):
        sunday = day.weekday() == 6
        moved = " It falls on a Sunday, so the next day is the holiday." if sunday else ""
        found.append(Prediction(day + ONE_DAY if sunday else day, name,
                                f"{law}{moved} {UNLISTED}", "high", "law"))
    return found


CABINET_OFFICE = "https://www8.cao.go.jp/chosei/shukujitsu/gaiyou.html"
BANKING_ORDER = "https://www.japaneselawtranslation.go.jp/en/laws/view/3602/en"
BANK_OF_JAPAN = "https://www.boj.or.jp/en/about/outline/holi.htm"
UK_LIST = "https://www.gov.uk/bank-holidays"
NEW_YORK_LAW = "https://www.nysenate.gov/legislation/laws/GCN/24"
PREDICTORS = {
    "GBLO": Predictor(london, {"list": UK_LIST}),
    "JPTO": Predictor(tokyo, {"national": CABINET_OFFICE, "bank": BANKING_ORDER}),
    "JP-BOJNET": Predictor(tokyo, {"national": BANK_OF_JAPAN, "bank": BANK_OF_JAPAN}),
    "USNY": Predictor(new_york, {"law": NEW_YORK_LAW}),
}

EXCEPTIONS = "tools/prediction_exceptions.json"
EXCEPTION_FIELDS = ("calendar_id", "date", "reason", "source_title", "source_url", "checked_on")


class Withdrawals:
    """The predicted dates that an authority moved or cancelled, from tools/prediction_exceptions.json."""

    def __init__(self, exceptions: list[dict[str, str]]) -> None:
        self.index = {(e["calendar_id"], e["date"]): n for n, e in enumerate(exceptions)}
        self.used: set[tuple[str, str]] = set()

    def keep(self, identity: str, predicted: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """The predicted closures that are not withdrawn. Remembers the exceptions that were met."""
        withdrawn = {(identity, entry["date"]) for entry in predicted} & self.index.keys()
        self.used |= withdrawn
        return [entry for entry in predicted if (identity, entry["date"]) not in withdrawn]

    def unused(self) -> list[tuple[int, str, str]]:
        """(index, calendar_id, date) of each exception that withdrew nothing."""
        return sorted((n, *key) for key, n in self.index.items() if key not in self.used)


def read_withdrawals(root: Path) -> Withdrawals:
    data = load_json(root, EXCEPTIONS)
    if not isinstance(data, dict) or set(data) != {"exceptions"} \
            or not isinstance(data["exceptions"], list):
        raise CannotRun(f'{EXCEPTIONS}: $: is not {{"exceptions": [...]}}')
    seen: set[tuple[str, str]] = set()
    for index, entry in enumerate(data["exceptions"]):
        where = f"{EXCEPTIONS}: $.exceptions[{index}]"
        if not isinstance(entry, dict) or set(entry) != set(EXCEPTION_FIELDS) \
                or not all(isinstance(value, str) and value.strip() for value in entry.values()):
            raise CannotRun(f"{where}: needs text in {', '.join(EXCEPTION_FIELDS)}, and nothing else")
        for field in ("date", "checked_on"):
            if parse_date(entry[field]) is None:
                raise CannotRun(f"{where}.{field}: is not a YYYY-MM-DD date")
        if not entry["source_url"].startswith("https://"):
            raise CannotRun(f"{where}.source_url: is not an https address")
        if (entry["calendar_id"], entry["date"]) in seen:
            raise CannotRun(f"{where}: {entry['calendar_id']} {entry['date']} is there twice")
        seen.add((entry["calendar_id"], entry["date"]))
    return Withdrawals(data["exceptions"])


def predicted_closures(identity: str, span: dict[str, Any]) -> list[dict[str, Any]]:
    """The closures of one predicted span, in date order.

    The citation of each entry is that of the span's own document with the predictor's address.
    """
    predictor = PREDICTORS[identity]
    documents = {document["source_url"]: document for document in span["documents"]}
    missing = sorted(set(predictor.documents.values()) - documents.keys())
    if missing:
        raise CannotRun(
            f"calendars/{identity}.json: $.verification.coverage: the predicted span from "
            f"{span['from']} does not list {missing[0]}, which tools/predict.py cites"
        )
    first, last = date.fromisoformat(span["from"]), date.fromisoformat(span["to"])
    return [
        {
            "date": prediction.day.isoformat(),
            "name": prediction.name,
            "status": "closed",
            "predicted": True,
            "evidence": "predicted",
            **{field: documents[predictor.documents[prediction.basis]][field]
               for field in ("source_title", "source_url", "checked_on")},
            "predicted_reason": prediction.reason,
            "predicted_as_of": PREDICTED_AS_OF,
            "prediction_confidence": prediction.confidence,
            "recheck_date": span["recheck_date"],
        }
        for year in range(first.year, last.year + 1)
        for prediction in predictor.year(year)
        if first <= prediction.day <= last
    ]

#!/usr/bin/env python3
"""Compare every calendar with reference libraries, and write what was found (ADR 0010).

It runs in an environment of its own, .venv-divergence, that `make divergence` creates from
constraints-divergence.txt. The gate never runs it: tools/check_divergence.py checks its result
without a library.

What is compared (D56): every day of generation_range that is not a weekend day of the calendar and
for which the registry has an answer. Closed is what the full form of the built file says, and an
early close is an open day. tools/divergence_references.json names the reference of each calendar
in each library, or says why there is none. A day of a year that a library does not know is not
compared, and is counted.

It writes, with no network and no clock:

  docs/divergence.json   for each calendar and library: the days compared and the disagreements,
                         and the SHA-256 of the closed weekdays of the calendar
  docs/DIVERGENCE.md     the same for a person, with the verdicts of docs/divergence_triage.json
  tools/reference_comparisons.json
                         the calendars that are compared, for tools/derive_verification.py

  (no option)  needs the pinned versions, compares, and writes
  --newest     compares with whatever versions are installed, and writes nothing

Exits 1 when a disagreement has no verdict, and when a verdict covers a day that is no disagreement
(with --newest, that is only said). The files are written all the same, so that a person can read
them and correct the verdicts. Exits 2 when an input is missing or has another shape, when a library is
missing or has not the reference, and when a version is not the pinned one.

Usage:
  make divergence
  python3 tools/divergence.py --newest
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from datetime import date, timedelta
from importlib import import_module, metadata
from pathlib import Path
from typing import Any, NamedTuple

from built_format import BUILT, read_full
from common import (
    CannotRun,
    Report,
    argument_parser,
    generated_json,
    load_json,
    parse_date,
    read_text,
    sha256,
    write_file,
)

PINS = "constraints-divergence.txt"
REFERENCES = "tools/divergence_references.json"
RESULT = "docs/divergence.json"
TRIAGE = "docs/divergence_triage.json"
PAGE = "docs/DIVERGENCE.md"
COMPARISONS = "tools/reference_comparisons.json"
LIBRARIES = ("QuantLib", "holidays")
# Strongest first (ADR 0007, D38).
EVIDENCE = ("published", "rule_derived", "tentative", "predicted", "unconfirmed")
DOUBTFUL = EVIDENCE[2:]
Json = dict[str, Any]


class Day(NamedTuple):
    """What the registry says about one day that is not in the weekend."""

    date: str
    open: bool
    evidence: str


class Reference(NamedTuple):
    """One calendar of a library. closed gives None for an open day, and otherwise a name or ""."""

    first_year: int
    last_year: int
    closed: Callable[[date], str | None]


Loader = Callable[[str, Json], Reference]


# --- the inputs -----------------------------------------------------------------------------


def pins(root: Path) -> dict[str, str]:
    """The version of each package, by its name in lower case."""
    found: dict[str, str] = {}
    for number, line in enumerate(read_text(root, PINS).splitlines(), 1):
        if line and not line.startswith("#"):
            name, equal, version = line.partition("==")
            if not equal or not name or not version:
                raise CannotRun(f"{PINS}: line {number}: is not name==version")
            found[name.lower()] = version
    if not {library.lower() for library in LIBRARIES} <= found.keys():
        raise CannotRun(f"{PINS}: $: does not pin {' and '.join(LIBRARIES)}")
    return found


def is_text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def read_references(root: Path) -> Json:
    data = load_json(root, REFERENCES)
    try:
        for library in LIBRARIES:
            addresses = data["libraries"][library]["addresses"]
            if not addresses or not all(is_text(address) for address in addresses):
                raise CannotRun(f"{REFERENCES}: $.libraries.{library}.addresses: needs an address")
        for identity, entry in data["calendars"].items():
            if set(entry) != set(LIBRARIES):
                raise CannotRun(f"{REFERENCES}: $.calendars.{identity}: needs a reference, or a reason "
                                f"in \"none\", for {' and '.join(LIBRARIES)}, and nothing else")
            for library, reference in entry.items():
                label(library, reference)
    except (KeyError, TypeError, AttributeError) as error:
        raise CannotRun(f"{REFERENCES}: $: has not the shape of ADR 0010, D55 ({error!r})") from error
    references: Json = data
    return references


def label(library: str, reference: Json) -> str:
    """The words for one reference. Refuses an entry that no library could load."""
    keys = set(reference)
    texts = [value for key, value in reference.items() if key != "categories"]
    if all(is_text(value) for value in texts):
        if keys == {"none"}:
            return str(reference["none"])
        if library == "QuantLib" and keys in ({"calendar"}, {"calendar", "market"}):
            return f"{reference['calendar']}({reference.get('market', '')})"
        if library == "holidays" and keys == {"financial"}:
            return f"financial {reference['financial']}"
        if library == "holidays" and "country" in keys \
                and keys <= {"country", "subdivision", "categories"}:
            words = [f"country {reference['country']}"]
            words += [reference["subdivision"]] if "subdivision" in keys else []
            words += [" and ".join(reference["categories"])] if "categories" in keys else []
            return ", ".join(words)
    raise CannotRun(f"{REFERENCES}: $: {reference} is not a reference of {library}")


def read_triage(root: Path) -> list[Json]:
    """The verdicts. tools/check_divergence.py says whether they are good ones."""
    data = load_json(root, TRIAGE)
    if not isinstance(data, dict) or set(data) != {"comment", "verdicts"} \
            or not isinstance(data["verdicts"], list):
        raise CannotRun(f'{TRIAGE}: $: is not {{"comment": "...", "verdicts": [...]}}')
    needed = {"calendar_id", "libraries", "dates", "verdict", "reason", "sources"}
    for index, entry in enumerate(data["verdicts"]):
        where = f"{TRIAGE}: $.verdicts[{index}]"
        if not isinstance(entry, dict) or set(entry) - {"two_things"} != needed:
            raise CannotRun(f"{where}: needs {', '.join(sorted(needed))}, and at most two_things")
        if not all(is_text(entry[field]) for field in ("calendar_id", "verdict", "reason")):
            raise CannotRun(f"{where}: calendar_id, verdict and reason must be text")
        for field in ("libraries", "dates", "two_things"):
            values = entry.get(field, ["-"])
            if not isinstance(values, list) or not values or not all(is_text(v) for v in values):
                raise CannotRun(f"{where}.{field}: must be a list of text, and not empty")
        if not all(parse_date(day) for day in entry["dates"]):
            raise CannotRun(f"{where}.dates: must be YYYY-MM-DD dates")
        cited = {"source_title", "source_url", "checked_on"}
        if not isinstance(entry["sources"], list) or not all(
                isinstance(source, dict) and set(source) == cited and is_text(source["source_title"])
                and is_text(source["source_url"]) and source["source_url"].startswith("https://")
                and parse_date(source["checked_on"]) for source in entry["sources"]):
            raise CannotRun(f"{where}.sources: each needs a title, an https address and the day it was "
                            "read")
    verdicts: list[Json] = data["verdicts"]
    return verdicts


# --- what the registry says -----------------------------------------------------------------


def our_days(calendar: Json) -> list[Day]:
    """Every day of the range that is not in the weekend and that is not in an unpublished period."""
    closing: dict[str, list[str]] = {}
    for field in ("closures", "ad_hoc_closures"):
        for entry in calendar[field]:
            if entry["status"] == "closed":
                closing.setdefault(entry["date"], []).append(entry["evidence"])
    weekends = sorted(calendar["weekend"], key=lambda weekend: weekend["effective_from"])
    spans = calendar["verification"]["coverage"]["sources"]
    first, last = (date.fromisoformat(day) for day in calendar["generation_range"])
    days = []
    for number in range((last - first).days + 1):
        day = first + timedelta(days=number)
        text = day.isoformat()
        weekend = [w["weekend_days"] for w in weekends if w["effective_from"] <= text][-1]
        span = next(s["evidence"] for s in spans if s["from"] <= text <= s["to"])
        if day.weekday() not in weekend and span != "unpublished":
            found = closing.get(text)
            days.append(Day(text, not found, min(found, key=EVIDENCE.index) if found else span))
    return days


def summary(calendar: Json) -> Json:
    """What must stay the same for a comparison to stay true."""
    days = our_days(calendar)
    closed = [day.date for day in days if not day.open]
    return {
        "range": calendar["generation_range"],
        "weekdays": len(days),
        "closed_weekdays": len(closed),
        "closed_weekdays_sha256": sha256("".join(f"{day}\n" for day in closed).encode()),
    }


# --- what a library says --------------------------------------------------------------------


def load_reference(library: str, reference: Json) -> Reference:
    """One calendar of an installed library."""
    try:
        module = import_module(library)
        if library == "QuantLib":
            made = getattr(module, reference["calendar"])
            calendar = made(getattr(made, reference["market"])) if "market" in reference else made()

            def closed(day: date) -> str | None:
                return None if calendar.isBusinessDay(module.Date(day.day, day.month, day.year)) else ""

            return Reference(module.Date.minDate().year(), module.Date.maxDate().year(), closed)
        options: Json = {"language": "en_US"}
        if "subdivision" in reference:
            options["subdiv"] = reference["subdivision"]
        if "categories" in reference:
            options["categories"] = tuple(reference["categories"])
        if "financial" in reference:
            listed = module.financial_holidays(reference["financial"], **options)
        else:
            listed = module.country_holidays(reference["country"], **options)

        def named(day: date) -> str | None:
            return None if listed.is_working_day(day) else listed.get(day, "")

        return Reference(listed.start_year, listed.end_year, named)
    except (ImportError, AttributeError, NotImplementedError, ValueError) as error:
        raise CannotRun(f"{library}: cannot load {label(library, reference)} ({error})") from error


def compare(days: list[Day], reference: Reference) -> Json:
    disagreements = []
    compared = 0
    for day in days:
        value = date.fromisoformat(day.date)
        if reference.first_year <= value.year <= reference.last_year:
            compared += 1
            name = reference.closed(value)
            if day.open != (name is None):
                disagreements.append({
                    "date": day.date,
                    "registry": "open" if day.open else "closed",
                    "library": "open" if name is None else "closed",
                    "evidence": day.evidence,
                    "library_name": name or None,
                })
    return {
        "days_compared": compared,
        "days_not_known": len(days) - compared,
        "disagreements": disagreements,
    }


def compare_all(root: Path, references: Json, versions: dict[str, str], load: Loader) -> Json:
    """The content of docs/divergence.json."""
    calendars = {}
    for calendar in read_full(root)["calendars"]:
        identity = calendar["calendar_id"]
        if identity not in references["calendars"]:
            raise CannotRun(f"{REFERENCES}: $.calendars: has no {identity}")
        days = our_days(calendar)
        calendars[identity] = {**summary(calendar), "references": {
            library: {"reference": label(library, reference),
                      **compare(days, load(library, reference))}
            for library, reference in references["calendars"][identity].items()
            if "none" not in reference
        }}
    return {
        "comment": "Written by `make divergence` (ADR 0010, D56). Do not edit.",
        "libraries": versions,
        "calendars": calendars,
    }


# --- what is written ------------------------------------------------------------------------


def disagreements(result: Json) -> Iterator[tuple[str, str, Json]]:
    """(calendar, library, disagreement), in the order of the result."""
    for identity, calendar in sorted(result["calendars"].items()):
        for library, found in sorted(calendar["references"].items()):
            for item in found["disagreements"]:
                yield identity, library, item


def verdicts_for(triage: list[Json], identity: str, library: str, day: str) -> list[Json]:
    return [entry for entry in triage if entry["calendar_id"] == identity
            and library in entry["libraries"] and day in entry["dates"]]


INTRODUCTION = """# Divergence from reference libraries

`make divergence` writes this page from [the result](divergence.json) and
[the verdicts](divergence_triage.json). Do not edit it. [ADR 0010](decisions/0010-divergence.md) has
the decisions and their reasons.

## What this comparison cannot prove

- **Agreement is not proof.** For the years that no authority has published, the registry and the
  libraries apply the same rules. They can be wrong together, and two sources that copy the same rule
  are one source.
- **It says nothing of the doubt.** A doubtful day is compared like the others. Read its `evidence`.
- **A library is not an authority.** No date of this registry comes from one. A disagreement says
  where to read again.
- **Only days are compared.** An early close is an open day here, and no hour is compared.

What it can show is a slip: a day that somebody forgot, or typed a day too early.
"""


def table(headings: list[str], rows: list[list[Any]]) -> str:
    lines = [headings, ["---"] * len(headings), *rows]
    return "".join(f"| {' | '.join(str(cell) for cell in line)} |\n" for line in lines)


def rows_of(found: list[tuple[str, Json]]) -> str:
    return table(["Date", "The registry", "Its evidence", "Library", "It says"], [
        [item["date"], item["registry"], f"`{item['evidence']}`", library,
         item["library"] + (f', "{item["library_name"]}"' if item["library_name"] else "")]
        for library, item in found
    ])


def page(result: Json, references: Json, triage: list[Json]) -> bytes:
    """docs/DIVERGENCE.md."""
    versions = " and ".join(f"{name} {version}" for name, version in result["libraries"].items())
    rows = []
    for identity, entry in sorted(references["calendars"].items()):
        calendar = result["calendars"].get(identity, {"references": {}})
        for library, reference in sorted(entry.items()):
            found = calendar["references"].get(library)
            if found is None:
                rows.append([f"`{identity}`", library, label(library, reference), "-", "-", "-"])
            else:
                rows.append([f"`{identity}`", library, f"`{found['reference']}`",
                             found["days_compared"], found["days_not_known"],
                             len(found["disagreements"])])
    parts = [INTRODUCTION, f"\n## What was compared\n\nThe versions are {versions}. Every day of a "
             "calendar's range that is not in its weekend is compared.\n\n",
             table(["Calendar", "Library", "Reference", "Days compared",
                    "Days of years it does not know", "Disagreements"], rows),
             "\n## Each disagreement\n"]
    everything = list(disagreements(result))
    if not everything:
        parts.append("\nThere is none.\n")
    for entry in triage:
        covered = [(library, item) for identity, library, item in everything
                   if verdicts_for([entry], identity, library, item["date"])]
        if covered:
            parts.append(f"\n### `{entry['calendar_id']}`: {', '.join(sorted(set(entry['dates'])))}\n\n"
                         f"{rows_of(covered)}\n**`{entry['verdict']}`:** {entry['reason']}\n\n")
            parts.append("".join(
                f"- [{source['source_title']}]({source['source_url']}), read on "
                f"{source['checked_on']}\n"
                for source in entry["sources"]))
    without = [found for found in everything
               if not verdicts_for(triage, found[0], found[1], found[2]["date"])]
    if without:
        parts.append("\n### Without a verdict\n\n" + "".join(
            f"- `{identity}`, {library}, {item['date']}: the registry says {item['registry']}, and the "
            f"library {item['library']}\n" for identity, library, item in without))
    return "".join(parts).encode("utf-8")


def comparisons(result: Json) -> bytes:
    """tools/reference_comparisons.json (ADR 0008, D45)."""
    return generated_json({
        "comment": "Written by `make divergence` (ADR 0010, D58). Do not edit. The calendars that are "
                   "compared with a reference library, each with the library and its version.",
        "comparisons": [
            {"calendar_id": identity, "library": library,
             "library_version": result["libraries"][library]}
            for identity, calendar in sorted(result["calendars"].items())
            for library in sorted(calendar["references"])
        ],
    })


def outputs(result: Json, references: Json, triage: list[Json]) -> dict[str, bytes]:
    """The files that follow from the result and from what a person typed."""
    return {PAGE: page(result, references, triage), COMPARISONS: comparisons(result)}


def without_disagreement(result: Json, triage: list[Json]) -> Iterator[tuple[int, str, str, str]]:
    """(index of the verdict, calendar, library, day) for each day on which the two agree."""
    there = {(identity, library, item["date"]) for identity, library, item in disagreements(result)}
    for index, entry in enumerate(triage):
        for library in entry["libraries"]:
            for day in entry["dates"]:
                if (entry["calendar_id"], library, day) not in there:
                    yield index, entry["calendar_id"], library, day


# --- the command ----------------------------------------------------------------------------


def installed(names: list[str]) -> dict[str, str]:
    found = {}
    for name in names:
        try:
            found[name] = metadata.version(name)
        except metadata.PackageNotFoundError as error:
            raise CannotRun(f"{name}: is not installed; run make divergence") from error
    return found


def main(argv: list[str] | None = None, load: Loader = load_reference,
         versions: Callable[[list[str]], dict[str, str]] = installed) -> int:
    parser = argument_parser(__doc__)
    parser.add_argument("--newest", action="store_true",
                        help="compare with the installed versions, and write nothing")
    args = parser.parse_args(argv)
    root: Path = args.root
    report = Report("divergence")
    done = ""
    try:
        wanted = pins(root)
        if not args.newest:
            for name, version in versions(sorted(wanted)).items():
                if version != wanted[name]:
                    raise CannotRun(f"{PINS}: $: pins {name} {wanted[name]}, and {version} is "
                                    "installed; run make divergence")
        found = versions(list(LIBRARIES))
        references, triage = read_references(root), read_triage(root)
        result = compare_all(root, references, found, load)
        everything = list(disagreements(result))
        for identity, library, item in everything:
            if not verdicts_for(triage, identity, library, item["date"]):
                report.problem(TRIAGE, "$.verdicts", f"has no verdict on {identity}, {item['date']}: "
                               f"the registry says {item['registry']} ({item['evidence']}), and "
                               f"{library} {found[library]} says {item['library']}")
        for index, identity, library, day in without_disagreement(result, triage):
            agrees = f"{library} {found.get(library)} agrees with the registry on {identity}, {day}"
            if args.newest:
                print(f"note: {agrees}; its verdict goes when this version is pinned")
            else:
                report.problem(TRIAGE, f"$.verdicts[{index}]", "covers a day that is no disagreement: "
                               f"{agrees}")
        if not args.newest:
            write_file(root / RESULT, generated_json(result))
            for name, content in outputs(result, references, triage).items():
                write_file(root / name, content)
        told = " and ".join(f"{name} {version}" for name, version in found.items())
        done = (f"{len(result['calendars'])} calendars, {told}, {len(everything)} disagreements with a "
                "verdict")
    except CannotRun as error:
        report.failed(error)
    except (KeyError, TypeError, StopIteration, IndexError) as error:
        report.blocked(f"{BUILT}: $: a calendar does not follow schema.json ({error!r})")
    return report.finish(done)


if __name__ == "__main__":
    raise SystemExit(main())

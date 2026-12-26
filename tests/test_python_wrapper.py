"""wrappers/python, against the shared cases, the second engine, and what a user may write."""

from __future__ import annotations

import copy
import dataclasses
import json
import re
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta, timezone
from functools import cache
from pathlib import Path
from typing import Any

import pytest
import settlement_calendar as sc
from built_format import key_of
from hypothesis import given
from hypothesis import strategies as st
from reference import ORDER, ROOT, built_calendars, days, member, together
from settlement_calendar import _answers

Json = dict[str, Any]
FOLDER = ROOT / "tests/fixtures/queries"
INVENTED: Json = json.loads((FOLDER / "registry.json").read_text(encoding="utf-8"))
CASES: list[Json] = json.loads((FOLDER / "cases.json").read_text(encoding="utf-8"))["cases"]
STEPS: list[Json] = json.loads((FOLDER / "steps.json").read_text(encoding="utf-8"))["cases"]
REAL = sc.load()
SMALL = sc.load(FOLDER / "registry.json")
# Specified in D43, and not in this wrapper before session S4.
LATER = {"next_business_day", "previous_business_day", "add_business_days"}


# --- the shared cases -----------------------------------------------------------------------


def as_json(answer: Any) -> Json:
    """A member answer, an answer or a count, in the form of the cases."""
    if isinstance(answer, sc.Answer):
        return {"open": answer.open, "evidence": answer.evidence, "doubtful": answer.doubtful,
                "members": [as_json(found) for found in answer.members]}
    if isinstance(answer, sc.DayCount):
        return {"days": answer.days, "evidence": answer.evidence, "doubtful": answer.doubtful}
    return {
        "calendar_id": answer.calendar_id, "open": answer.open, "evidence": answer.evidence,
        "coverage": answer.coverage,
        "causes": [{
            "kind": cause.kind, "name": cause.name, "evidence": cause.evidence,
            "source": {"source_title": cause.source.title, "source_url": cause.source.url,
                       "checked_on": cause.source.checked_on.isoformat()},
            "reason": cause.reason, "confidence": cause.confidence,
        } for cause in answer.causes],
    }


CODES = {sc.UnknownCalendar: "unknown_calendar", sc.OutOfRange: "out_of_range",
         sc.Unpublished: "unpublished", sc.NoCutoffData: "no_cutoff_data",
         ValueError: "invalid_argument"}


def reply(registry: sc.Registry, question: Json) -> Json:
    arguments = {k: v for k, v in question.items() if k != "function"}
    if question["function"] == "can_settle_at":
        arguments["calendar_id"] = arguments.pop("id")
        arguments["moment"] = datetime.fromisoformat(arguments["moment"])
    try:
        return {"answer": as_json(getattr(registry, question["function"])(**arguments))}
    except tuple(CODES) as error:
        return {"error": CODES[type(error)]}


ASKED = [(name, registry, case) for registry, cases in ((SMALL, CASES), (REAL, STEPS))
         for case in cases if case["question"]["function"] not in LATER
         for name in [case.get("name") or case["asks"]]]


@pytest.mark.parametrize(("registry", "case"), [a[1:] for a in ASKED], ids=[a[0] for a in ASKED])
def test_every_shared_case(registry: sc.Registry, case: Json) -> None:
    wanted = {key: case[key] for key in ("answer", "error") if key in case}
    assert reply(registry, case["question"]) == wanted


def test_only_the_steps_are_left_out() -> None:
    left = {case["question"]["function"] for case in [*CASES, *STEPS]} - {
        case["question"]["function"] for _, _, case in ASKED}
    assert left == LATER
    assert not any(hasattr(sc.Registry, name) for name in LATER)


# --- every day of every calendar ------------------------------------------------------------


@cache
def second_engine(identity: str) -> dict[str, Json]:
    calendar = built_calendars()[identity]
    # The engine reads the whole lists for each day. One year at a time is the same, and quicker.
    found = {}
    for year in range(2025, 2100):
        part = {**calendar, **{
            field: [e for e in calendar[field] if e["date"].startswith(str(year))]
            for field in ("closures", "ad_hoc_closures", "special_openings")}}
        first, last = (max(calendar["generation_range"][0], f"{year}-01-01"),
                       min(calendar["generation_range"][1], f"{year}-12-31"))
        if first <= last:
            found.update({day: member(part, day) for day in days(first, last)})
    return found


@pytest.mark.parametrize("identity", sorted(built_calendars()))
def test_the_two_engines_agree_on_every_day(identity: str) -> None:
    expected = second_engine(identity)
    first, last = built_calendars()[identity]["generation_range"]
    assert (min(expected), max(expected)) == (first, last)
    assert len(expected) == (date.fromisoformat(last) - date.fromisoformat(first)).days + 1
    for day, wanted in expected.items():
        answer = REAL.is_business_day(identity, day)
        assert as_json(answer.members[0]) == wanted
        assert (answer.open, answer.evidence) == (wanted["open"], wanted["evidence"]), day


JOINT = (("EUTA", "NYFD"), ("GBLO", "USNY", "JPTO"), ("USGS", "US-SIFMA-SETTLEMENT"))


@pytest.mark.parametrize("ids", JOINT, ids="+".join)
def test_the_two_engines_agree_on_joint_calendars(ids: tuple[str, ...]) -> None:
    engines = [second_engine(identity) for identity in ids]
    common = sorted(set.intersection(*(set(engine) for engine in engines)))
    assert len(common) > 1400
    for mode in ("all", "any"):
        wanted = [together([engine[day] for engine in engines], mode) for day in common]
        for day, expected in zip(common, wanted, strict=True):
            assert as_json(REAL.is_business_day(ids, day, mode)) == expected, (day, mode)
        count = REAL.business_days_between(ids, common[0], common[-1], mode)
        assert count.days == sum(answer["open"] for answer in wanted[:-1])
        assert count.evidence == max((a["evidence"] for a in wanted[:-1]), key=ORDER.index)


# --- what a user writes ---------------------------------------------------------------------


def test_an_answer_can_be_used_in_an_if() -> None:
    """An object is true in Python unless it says otherwise."""
    said = []
    if REAL.is_business_day("EUTA", "2027-03-25"):
        said.append("open")
    if REAL.is_business_day("EUTA", "2027-03-26"):
        said.append("a closed day must not be true")
    if REAL.is_business_day("EUTA", "2027-03-26").members[0]:
        said.append("nor may its member")
    if REAL.business_days_between("EUTA", "2027-03-25", "2027-03-25"):
        said.append("no day must not be true")
    if REAL.business_days_between("EUTA", "2027-03-26", "2027-03-30"):
        said.append("four closed days must not be true")
    if REAL.business_days_between("EUTA", "2027-03-25", "2027-03-26"):
        said.append("one day")
    assert said == ["open", "one day"]


def test_a_date_and_a_string_are_the_same_question() -> None:
    day = date(2027, 3, 26)
    assert REAL.is_business_day("EUTA", day) == REAL.is_business_day(["EUTA"], day.isoformat())
    assert REAL.is_business_day(iter(["EUTA", "EUTA"]), day) == REAL.is_business_day("EUTA", day)


def ask(ids: Any = "EUTA", day: Any = "2027-03-26", mode: Any = "all") -> Callable[[], Any]:
    return lambda: REAL.is_business_day(ids, day, mode)


def count(start: Any = "2027-01-01", end: Any = "2028-01-01", ids: Any = "EUTA",
          mode: Any = "all") -> Callable[[], Any]:
    return lambda: REAL.business_days_between(ids, start, end, mode)


def settle(identity: Any = "EUTA", moment: Any = datetime(2027, 1, 4, tzinfo=UTC),
           kind: Any = None) -> Callable[[], Any]:
    return lambda: REAL.can_settle_at(identity, moment, kind)


NOON = datetime(2027, 3, 26, 12)
REFUSED: dict[str, tuple[Callable[[], Any], type[Exception], str]] = {
    "a datetime": (ask(day=NOON), TypeError, "date is a datetime: its day depends on a time zone"),
    "a datetime with an offset": (ask(day=NOON.replace(tzinfo=UTC)), TypeError, "date is a datetime"),
    "a datetime in a count": (count(end=NOON), TypeError, "end is a datetime"),
    "a number as a date": (ask(day=20270326), TypeError, "date must be a date or a YYYY-MM-DD string, "
                                                         "not int"),
    "no date": (ask(day=None), TypeError, "date must be a date or a YYYY-MM-DD string, not NoneType"),
    "a date without its zeros": (ask(day="2026-2-3"), ValueError, "date is '2026-2-3', not YYYY-MM-DD"),
    "a date that does not exist": (ask(day="2026-02-30"), ValueError,
                                   "date is '2026-02-30', which is not a day of the calendar"),
    "a date in another form": (ask(day="20260203"), ValueError, "not YYYY-MM-DD"),
    "a date with a time": (ask(day="2026-02-03T00:00"), ValueError, "not YYYY-MM-DD"),
    "digits of another script": (ask(day="２０２６-02-03"), ValueError, "not YYYY-MM-DD"),
    "two ids in one string": (ask("EUTA,NYFD"), sc.UnknownCalendar,
                              "'EUTA,NYFD' is not a calendar of this registry"),
    "an unknown id": (ask(["EUTA", "ABCD"]), sc.UnknownCalendar, "'ABCD' is not a calendar"),
    "no id": (ask(None), TypeError, "ids must be an id or several, not NoneType"),
    "an empty list": (ask([]), ValueError, "ids is empty"),
    "a list of numbers": (ask([1]), TypeError, "a calendar id must be a string, not int"),
    "bytes": (ask(b"EUTA"), TypeError, "a calendar id must be a string, not int"),
    "an unknown mode": (ask(mode="ALL"), ValueError, "mode is 'ALL', not 'all' or 'any'"),
    "no mode": (ask(mode=None), TypeError, "mode must be a string, not NoneType"),
    "out of range": (ask(["NYFD", "EUTA"], "2100-01-01"), sc.OutOfRange,
                     "NYFD: 2100-01-01 is outside the range, 2025-01-01 to 2099-12-31"),
    "out of range, closed elsewhere": (ask(["EUTA", "JPTO"], "2025-01-01"), sc.OutOfRange,
                                       "JPTO: 2025-01-01 is outside the range, 2026-01-01 to"),
    "start after end": (count("2027-01-02", "2027-01-01"), ValueError,
                        "start, 2027-01-02, is after end, 2027-01-01"),
    "the end of a count out of range": (count("2099-12-31", "2100-01-01"), sc.OutOfRange,
                                        "EUTA: 2100-01-01 is outside"),
    "no cut-off": (settle(), sc.NoCutoffData, "EUTA: no cut-off is recorded for 2027-01-04T00:00:00"),
    "a moment without an offset": (settle(moment=NOON), ValueError, "with no UTC offset"),
    "a date as a moment": (settle(moment=date(2027, 1, 4)), TypeError,
                           "moment must be a datetime, not date"),
    "an unknown kind": (settle(kind="retail"), ValueError, "kind is 'retail', not one of customer"),
    "a number as a kind": (settle(kind=1), TypeError, "kind must be a string or None, not int"),
    "several ids for a cut-off": (settle(["EUTA"]), TypeError, "a calendar id must be a string"),
}


@pytest.mark.parametrize(("question", "error", "message"), REFUSED.values(), ids=REFUSED)
def test_a_wrong_question_says_what_is_wrong(
    question: Callable[[], Any], error: type[Exception], message: str
) -> None:
    with pytest.raises(error) as caught:
        question()
    assert type(caught.value) is error
    assert message in str(caught.value)


def test_an_unpublished_day_names_its_calendar() -> None:
    with pytest.raises(sc.Unpublished) as caught:
        SMALL.is_business_day("ZZ-GAP", "2050-02-01")
    assert str(caught.value) == ("ZZ-GAP: Invented Authority has published nothing for 2050-02-01, "
                                 "which is inside the range, 2050-01-01 to 2050-03-31")


def test_every_error_has_the_same_base() -> None:
    errors = [getattr(sc, name) for name in sc.__all__
              if isinstance(getattr(sc, name), type) and issubclass(getattr(sc, name), Exception)]
    assert len(errors) == 7
    assert all(issubclass(error, sc.SettlementCalendarError) for error in errors)


def test_a_moment_with_any_offset_is_accepted() -> None:
    tokyo = datetime(2027, 1, 4, 9, tzinfo=timezone(timedelta(hours=9)))
    with pytest.raises(sc.NoCutoffData, match=r"2027-01-04T09:00:00\+09:00"):
        REAL.can_settle_at("JP-BOJNET", tokyo, "interbank")


# --- the registry and its answers -------------------------------------------------------------


def test_what_a_calendar_is() -> None:
    assert REAL.version == (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    assert set(REAL.calendar_ids) == set(built_calendars())
    for identity, full in built_calendars().items():
        found = REAL.calendar(identity)
        *plain, _ = dataclasses.astuple(found)  # The verification has a test of its own.
        assert tuple(plain) == (
            identity, full["name"], full["kind"], full["authority"]["name"], full["country_code"],
            tuple(full["currencies"]), full["timezone"],
            *map(date.fromisoformat, full["generation_range"]))


def test_the_verification_of_a_calendar_is_that_of_its_file() -> None:
    files = sorted((ROOT / "calendars").glob("*.json"))
    assert len(files) == len(REAL.calendar_ids)
    for path in files:
        said = json.loads(path.read_text(encoding="utf-8"))["verification"]
        found = REAL.calendar(path.stem).verification
        assert isinstance(found, sc.Verification)
        assert (found.verification_class, found.basis, found.last_checked.isoformat(), found.note) == (
            said["class"], said["basis"], said["last_checked"], said["reference_note"])


def test_the_classes_are_those_of_the_schema() -> None:
    fields = json.loads((ROOT / "schema.json").read_text(encoding="utf-8"))[
        "definitions"]["verification"]["properties"]
    assert sorted(_answers.CLASSES) == sorted(fields["class"]["enum"])
    assert sorted(_answers.BASES) == sorted(fields["basis"]["enum"])


def test_answers_are_frozen() -> None:
    answer = REAL.is_business_day("GBLO", "2026-12-28")
    counted = REAL.business_days_between("GBLO", "2026-12-28", "2026-12-29")
    cause = answer.members[0].causes[0]
    for thing in (answer, answer.members[0], cause, cause.source, counted, REAL.calendar("GBLO"),
                  REAL.calendar("GBLO").verification):
        with pytest.raises(dataclasses.FrozenInstanceError):
            setattr(thing, dataclasses.fields(thing)[0].name, None)
        assert hash(thing) == hash(copy.copy(thing))


IDS = sorted(REAL.calendar_ids)
published = st.dates(date(2026, 1, 1), date(2027, 12, 31))
some_ids = st.lists(st.sampled_from(IDS), min_size=1, max_size=4)
modes = st.sampled_from(["all", "any"])


@given(some_ids, st.lists(published, min_size=3, max_size=3), modes)
def test_a_count_cut_in_two_gives_the_same_days(ids: list[str], cuts: list[date], mode: str) -> None:
    a, b, c = sorted(cuts)
    whole = REAL.business_days_between(ids, a, c, mode)
    parts = [REAL.business_days_between(ids, a, b, mode), REAL.business_days_between(ids, b, c, mode)]
    assert whole.days == sum(part.days for part in parts)
    evidence = [part.evidence for part in parts if part.evidence is not None]
    assert whole.evidence == (max(evidence, key=ORDER.index) if evidence else None)


@given(some_ids, published)
def test_open_everywhere_is_open_somewhere(ids: list[str], day: date) -> None:
    if REAL.is_business_day(ids, day, "all"):
        assert REAL.is_business_day(ids, day, "any")


@given(some_ids, published, modes, st.randoms(use_true_random=False))
def test_the_order_of_the_ids_changes_nothing(
    ids: list[str], day: date, mode: str, random: Any
) -> None:
    first = REAL.is_business_day(ids, day, mode)
    random.shuffle(ids)
    second = REAL.is_business_day(ids, day, mode)
    assert (first.open, first.evidence) == (second.open, second.evidence)
    assert set(first.members) == set(second.members)


# --- reading a file -------------------------------------------------------------------------


def load(tmp_path: Path, change: Callable[[Json], Any]) -> sc.Registry:
    data = copy.deepcopy(INVENTED)
    change(data)
    path = tmp_path / "file.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return sc.load(path)


def main_calendar(data: Json) -> Json:
    return next(c for c in data["calendars"] if c["calendar_id"] == "ZZ-MAIN")


def in_main(change: Callable[[Json], Any]) -> Callable[[Json], Any]:
    return lambda data: change(main_calendar(data))


BROKEN: dict[str, tuple[Callable[[Json], Any], str]] = {
    "status of a closure": (in_main(lambda c: c["closures"][0].update(status="half")),
                            "'half' is not a known status in closures"),
    "status of an ad hoc entry": (in_main(lambda c: c["ad_hoc_closures"][0].update(status="open")),
                                  "'open' is not a known status in ad_hoc_closures"),
    "evidence of a closure": (in_main(lambda c: c["closures"][0].update(evidence="rumour")),
                              "'rumour' is not a known evidence"),
    "evidence of an early close": (in_main(lambda c: c["early_closes"][0].update(evidence="rumour")),
                                   "'rumour' is not a known evidence"),
    "evidence of a span": (in_main(lambda c: c["verification"]["coverage"]["sources"][0].update(
        evidence="rumour")), "'rumour' is not a known evidence"),
    "scope": (in_main(lambda c: c["early_closes"][0].update(scope="lunch")),
              "'lunch' is not a known scope"),
    "a class": (in_main(lambda c: c["verification"].update({"class": "certain"})),
                "'certain' is not a known class"),
    "a basis": (in_main(lambda c: c["verification"].update(basis="hope")),
                "'hope' is not a known basis"),
    "the day of a class": (in_main(lambda c: c["verification"].update(last_checked="today")),
                           "'today' is not a date"),
    "a key of no source": (in_main(lambda c: c["closures"][0].update(source="s00000000")),
                           "the key 's00000000' is not in sources"),
    "a key of no source, in a weekend": (in_main(lambda c: c["weekend"][0].update(source="s0")),
                                         "the key 's0' is not in sources"),
    "a key of no source, in an early close": (
        in_main(lambda c: c["early_closes"][0].update(source="s0")), "is not in sources"),
    "a key of no reason": (in_main(lambda c: c.update(reasons={})), "is not in reasons"),
    "a missing field": (in_main(lambda c: c.pop("weekend")), "does not follow the format"),
    "a missing date": (in_main(lambda c: c["closures"][0].pop("date")), "does not follow the format"),
    "a bad date": (in_main(lambda c: c["closures"][0].update(date="2050-02-30")),
                   "'2050-02-30' is not a date"),
    "a range the wrong way round": (in_main(lambda c: c["generation_range"].reverse()),
                                    "the range ends before it starts"),
    "a gap in the coverage": (in_main(lambda c: c["verification"]["coverage"]["sources"].pop(1)),
                              "should start on 2050-02-01"),
    "a coverage that stops early": (in_main(lambda c: c["verification"]["coverage"]["sources"].pop()),
                                    "the coverage ends before 2050-03-31"),
    "a weekend that starts late": (
        in_main(lambda c: c["weekend"][0].update(effective_from="2050-01-02")),
        "the weekend is not known on every day"),
    "a weekend with names": (in_main(lambda c: c["weekend"][0].update(weekend_days=["Saturday"])),
                             "are not days of the week"),
    "a weekend with a day 7": (in_main(lambda c: c["weekend"][0].update(weekend_days=[6, 7])),
                               "are not days of the week"),
    "an id that is there twice": (lambda d: d["calendars"].append(main_calendar(d)),
                                  "is there twice"),
}


@pytest.mark.parametrize(("change", "message"), BROKEN.values(), ids=BROKEN)
def test_a_broken_calendar_raises_at_load(
    tmp_path: Path, change: Callable[[Json], Any], message: str
) -> None:
    with pytest.raises(sc.InvalidData) as caught:
        load(tmp_path, change)
    assert str(caught.value).startswith("ZZ-MAIN: ") and message in str(caught.value)


@pytest.mark.parametrize("version", ["3.0.0", "1.1.0", "2", None])
def test_another_major_version_is_refused(tmp_path: Path, version: str | None) -> None:
    with pytest.raises(sc.UnsupportedFormat, match=re.escape(
            f"the file has format {version}, and this package reads format 2")):
        load(tmp_path, lambda d: d["meta"].update(format_version=version))


def test_the_file_of_the_first_release_is_refused(tmp_path: Path) -> None:
    """The file of v0.1.0 has no format_version."""
    with pytest.raises(sc.UnsupportedFormat, match="the file has format None"):
        load(tmp_path, lambda d: d["meta"].pop("format_version"))


@pytest.mark.parametrize("text", ["", "{", "[]", "1", "{}", '{"meta": 1}', "\xff"])
def test_another_file_is_refused(tmp_path: Path, text: str) -> None:
    (tmp_path / "file.json").write_bytes(text.encode("latin-1"))
    with pytest.raises(sc.InvalidData):
        sc.load(tmp_path / "file.json")
    with pytest.raises(FileNotFoundError):
        sc.load(str(tmp_path / "absent.json"))


def test_a_calendar_that_is_no_object_is_named_by_its_number(tmp_path: Path) -> None:
    with pytest.raises(sc.InvalidData, match="calendar number 6: does not follow the format"):
        load(tmp_path, lambda d: d["calendars"].append(None))


def test_what_a_minor_version_adds_is_ignored(tmp_path: Path) -> None:
    def later(data: Json) -> None:
        data["meta"].update(format_version="2.9.1", colour="blue")
        data["new_table"] = {}
        for calendar in data["calendars"]:
            calendar.update(kind="something_new", colours={"c0": "blue"})
            row = {"source_title": "a", "source_url": "https://example.org", "pages": [1],
                   "checked_on": "2050-01-02"}
            calendar["sources"][key_of("s", row)] = row
            for field in ("weekend", "closures", "ad_hoc_closures", "special_openings"):
                for entry in calendar[field]:
                    entry["colour"] = "c0"

    changed = load(tmp_path, later)
    assert changed.calendar("ZZ-MAIN").kind == "something_new"
    for case in CASES:
        if case["question"]["function"] not in LATER:
            assert reply(changed, case["question"]) == reply(SMALL, case["question"]), case["name"]


# --- the documents --------------------------------------------------------------------------


def test_the_install_command_names_no_older_release() -> None:
    """scripts/release.sh writes it. Before a release, it may name the next one."""
    now = tuple(map(int, REAL.version.split(".")))
    for name in ("README.md", "wrappers/python/README.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        found = re.findall(r"settlement-calendar@v(\d+)\.(\d+)\.(\d+)#subdirectory=wrappers/python", text)
        assert len(found) == 1 and tuple(map(int, found[0])) >= now, name

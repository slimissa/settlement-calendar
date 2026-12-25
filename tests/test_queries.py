"""tests/fixtures/queries/: the questions and answers that every wrapper shares, and the second engine."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import jsonschema
import pytest
from built_format import expand, table_problems
from reference import ORDER, ROOT, built_calendars, reply

FOLDER = ROOT / "tests/fixtures/queries"
Json = dict[str, Any]


def read(name: str) -> Any:
    return json.loads((FOLDER / name).read_text(encoding="utf-8"))


REGISTRY: Json = read("registry.json")
CASES: list[Json] = read("cases.json")["cases"]
STEPS: list[Json] = read("steps.json")["cases"]
INVENTED = {c["calendar_id"]: c for c in expand(REGISTRY)["calendars"]}
CODES = {"unknown_calendar", "out_of_range", "unpublished", "no_cutoff_data", "not_a_business_day",
         "invalid_argument"}

# Every row of D38 and D43, and every situation that a wrapper can get wrong. Each needs a case.
ROWS = {
    "one: open", "one: opened", "one: closed",
    *(f"{mode}: {state}" for mode in ("all", "any") for state in ("open", "closed")),
    *(f"count: {length} {mode}" for length in ("no day", "one day", "several days")
      for mode in ("all", "any")),
    *(f"{step}: {mode} {state}"
      for step in ("next", "previous", "add above 0", "add below 0", "add 0")
      for mode in ("all", "any") for state in ("open", "closed")),
    "causes: weekend and closure", "causes: weekend and ad hoc closure",
    "causes: closure and ad hoc closure",
    "opening: firm", "opening: doubtful", "opening: firm with a closure",
    "opening: doubtful with a closure",
    "unchanged: delayed_open", "unchanged: ad hoc early_close",
    "unchanged: early_closes trading", "unchanged: early_closes settlement",
    "weekend: day before a change", "weekend: day of a change", "weekend: none",
    "range: first day", "range: last day", "range: day before", "range: day after",
    "range: a member outside", "unpublished: inside", "unpublished: a member",
    "unpublished: a count", "count: end excluded", "ids: repeated", "ids: order", "ids: a string",
    "steps: across a doubtful day", "steps: past the end", "steps: past the start",
    "steps: the date is not looked at", "steps: unpublished",
}


def test_every_rule_has_a_case() -> None:
    covered = {name for case in CASES for name in case["covers"]}
    assert ROWS - covered == set()
    names = [case["name"] for case in CASES]
    assert len(names) == len(set(names))


def expected(case: Json) -> Json:
    """The answer or the error of a case, and never both."""
    found = {key: case[key] for key in ("answer", "error") if key in case}
    assert len(found) == 1
    assert found.get("error") in {None, *CODES}
    return found


@pytest.mark.parametrize("case", CASES, ids=[case["name"] for case in CASES])
def test_the_second_engine_answers_every_case(case: Json) -> None:
    assert reply(INVENTED, case["question"]) == expected(case)


@pytest.mark.parametrize("case", STEPS, ids=[case["asks"] for case in STEPS])
def test_the_second_engine_answers_the_real_calendars(case: Json) -> None:
    assert reply(built_calendars(), case["question"]) == expected(case)


def test_the_answers_are_whole() -> None:
    """A field that a case leaves out would never be compared."""
    for case in CASES:
        if case["question"]["function"] == "is_business_day" and "answer" in case:
            assert set(case["answer"]) == {"open", "evidence", "doubtful", "members"}
            for member in case["answer"]["members"]:
                assert set(member) == {"calendar_id", "open", "evidence", "coverage", "causes"}
                for cause in member["causes"]:
                    assert set(cause) == {"kind", "name", "evidence", "source", "reason",
                                          "confidence"}
                    assert len(cause["source"]) == 3


def test_every_evidence_closes_and_weakens_somewhere() -> None:
    answers = [c["answer"] for c in CASES
               if "answer" in c and c["question"]["function"] == "is_business_day"]
    assert {a["evidence"] for a in answers if not a["open"]} == set(ORDER)
    assert {a["doubtful"] for a in answers if a["open"]} == {True, False}


def test_the_invented_registry_is_a_real_file() -> None:
    schema = json.loads((ROOT / "schema/built.schema.json").read_text(encoding="utf-8"))
    checker = jsonschema.Draft7Validator.FORMAT_CHECKER
    jsonschema.Draft7Validator(schema, format_checker=checker).validate(REGISTRY)
    assert table_problems(REGISTRY) == []


def test_the_steps_stay_where_the_authorities_have_published() -> None:
    assert 35 <= len(STEPS) <= 40
    assert {"EUTA", "NYFD", "GBLO", "JPTO", "USNY", "USGS"} == {
        identity for case in STEPS for identity in case["question"]["ids"]
    }
    for case in STEPS:
        found = re.findall(r"\d{4}-\d{2}-\d{2}", json.dumps(case))
        assert all("2026-01-01" <= day <= "2028-01-01" for day in found), case["asks"]
        assert case.get("answer", {}).get("evidence", "published") == "published", case["asks"]
    assert {case["question"].get("n") for case in STEPS} >= {1, 2, 5, -1, -5, 0}
    assert any(len(case["question"]["ids"]) == 3 for case in STEPS)


def test_the_files_belong_to_no_language() -> None:
    for path in sorted(Path(FOLDER).iterdir()):
        assert path.suffix == ".json"
        text = path.read_text(encoding="utf-8")
        assert text.endswith("\n") and "\r" not in text
        assert not re.search(r"datetime|TypeError|ValueError|None\b", text), path.name

"""schema.json: the valid fixtures pass, and every rule has a negative fixture that breaks it.

tests/fixtures/calendars/invalid.json lists the negative fixtures. Each is one edit to one valid
document, with the path and the keyword that must fail, and the schema rule it breaks. A fixture
whose path fails several constraints at once, such as a malformed date, names one of them.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import jsonschema
import pytest
from schema_rules import follow, rules, rules_broken_by, validator

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "calendars"
ENTRY = {"complete": "calendar", "minimal": "calendar", "registry": "registry"}
PREDICTION = {
    "predicted_reason": "Invented reason.",
    "predicted_as_of": "2050-01-02",
    "prediction_confidence": "high",
}


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


SCHEMA: dict[str, Any] = load(ROOT / "schema.json")
DOCUMENTS: dict[str, Any] = {name: load(FIXTURES / f"{name}.json") for name in ENTRY}
INVALID: list[dict[str, Any]] = load(FIXTURES / "invalid.json")
DATED = ("closures", "ad_hoc_closures", "special_openings", "early_closes")


def errors(name: str, data: Any) -> list[jsonschema.ValidationError]:
    return list(validator(SCHEMA, ENTRY[name]).iter_errors(data))


def broken(case: dict[str, Any]) -> Any:
    """The case's valid document with its one edit applied."""
    data = copy.deepcopy(DOCUMENTS[case["document"]])
    *parents, last = case["at"]
    target = data
    for key in parents:
        target = target[key]
    if case.get("remove"):
        del target[last]
    else:
        target[last] = case["set"]
    return data


def label(case: dict[str, Any]) -> str:
    return " ".join(case["rule"])


def test_schema_is_valid_draft_07() -> None:
    assert SCHEMA["$schema"] == "http://json-schema.org/draft-07/schema#"
    jsonschema.Draft7Validator.check_schema(SCHEMA)
    text = json.dumps(SCHEMA, indent=2, ensure_ascii=False) + "\n"
    assert (ROOT / "schema.json").read_bytes() == text.encode("utf-8")


def nodes(node: Any, path: str = "") -> Iterator[tuple[str, dict[str, Any]]]:
    if isinstance(node, dict):
        yield path, node
        for key, child in node.items():
            yield from nodes(child, f"{path}/{key}")
    elif isinstance(node, list):
        for index, child in enumerate(node):
            yield from nodes(child, f"{path}/{index}")


def test_every_object_is_closed_and_every_property_described() -> None:
    objects = [(p, n) for p, n in nodes(SCHEMA["definitions"]) if n.get("type") == "object"]
    assert len(objects) > 10
    for path, node in objects:
        assert node["additionalProperties"] is False, path
        for name, child in node["properties"].items():
            assert child.get("description"), f"{path}/{name}"


def test_no_number_field_accepts_a_float() -> None:
    assert '"number"' not in (ROOT / "schema.json").read_text(encoding="utf-8")


@pytest.mark.parametrize("name", ENTRY)
def test_valid_fixture_passes(name: str) -> None:
    assert errors(name, DOCUMENTS[name]) == []
    # The root oneOf, which editors use, accepts it too.
    assert list(jsonschema.Draft7Validator(SCHEMA).iter_errors(DOCUMENTS[name])) == []


def test_complete_fixture_uses_every_field() -> None:
    declared: set[tuple[str, str]] = set()
    used: set[tuple[str, str]] = set()

    def visit(node: Any, data: list[Any], path: list[str]) -> None:
        node, path = follow(SCHEMA, node, path)
        here = "/".join(path)
        for name, child in node.get("properties", {}).items():
            declared.add((here, name))
            values = [item[name] for item in data if name in item]
            if values:
                used.add((here, name))
            visit(child, [v for v in values if isinstance(v, (dict, list))], [*path, name])
        if "items" in node:
            visit(node["items"], [v for item in data for v in item], [*path, "items"])

    visit({"$ref": "#/definitions/calendar"}, [DOCUMENTS["complete"]], [])
    assert len(declared) > 80
    assert declared - used == set()


@pytest.mark.parametrize(
    ("at", "field"),
    [("", "kind"), ("", "fetcher_status"), ("verification", "class"), ("verification", "basis")],
)
def test_every_value_of_a_single_valued_enum_is_accepted(at: str, field: str) -> None:
    definition = SCHEMA["definitions"][at or "calendar"]["properties"][field]
    for value in definition["enum"]:
        data = copy.deepcopy(DOCUMENTS["complete"])
        (data[at] if at else data)[field] = value
        assert errors("complete", data) == [], value


def test_complete_fixture_uses_every_value_of_the_other_enums() -> None:
    complete = DOCUMENTS["complete"]
    spans = complete["verification"]["coverage"]["sources"]

    def values(items: list[dict[str, Any]], field: str) -> set[Any]:
        return {item[field] for item in items if field in item}

    dated = [entry for group in DATED for entry in complete[group]]
    definitions = SCHEMA["definitions"]
    for items, field, name in (
        (complete["rules"], "rule", "rule"),
        (complete["rules"], "status", "rule"),
        (complete["ad_hoc_closures"], "status", "ad_hoc_closure"),
        (dated, "prediction_confidence", "closure"),
        (complete["operating_hours"], "open_day_offset", "operating_hours_entry"),
        (complete["operating_hours"], "close_day_offset", "operating_hours_entry"),
        (complete["cutoffs"], "kind", "cutoff"),
        (complete["cutoffs"], "day_type", "cutoff"),
        (complete["cutoffs"], "day_offset", "cutoff"),
        (spans, "evidence", "coverage_span"),
        (complete["verification"]["hours"], "applies_to", "hours_evidence"),
        (complete["verification"]["hours"], "status", "hours_evidence"),
    ):
        assert values(items, field) == set(definitions[name]["properties"][field]["enum"]), field
    assert values(complete["closures"], "evidence") == set(definitions["evidence"]["enum"])
    assert values(complete["early_closes"], "scope") == set(definitions["scope"]["enum"])


def test_fixtures_are_invented() -> None:
    for path in FIXTURES.iterdir():
        text = path.read_text(encoding="utf-8")
        urls = [part.split('"')[0] for part in text.split('_url": "')[1:]]
        assert all(url.startswith("https://example.org/") for url in urls), path.name


@pytest.mark.parametrize("case", INVALID, ids=label)
def test_invalid_fixture_fails_for_the_stated_reason(case: dict[str, Any]) -> None:
    found = errors(case["document"], broken(case))
    assert {error.json_path for error in found} == {case["path"]}
    assert case["keyword"] in [error.validator for error in found]
    assert tuple(case["rule"]) in broken_rules(case)


def broken_rules(case: dict[str, Any]) -> set[tuple[str, ...]]:
    """The rules this case proves: its own, and the conditionals around it."""
    return {
        rule
        for error in errors(case["document"], broken(case))
        for rule in rules_broken_by(SCHEMA, ENTRY[case["document"]], error)
        if rule[0] == "conditional" or rule == tuple(case["rule"])
    }


def test_every_enum_and_conditional_has_a_negative_fixture(
    capsys: pytest.CaptureFixture[str],
) -> None:
    wanted = rules(SCHEMA)
    proved = {rule for case in INVALID for rule in broken_rules(case)}
    counts = {kind: sum(rule[0] == kind for rule in wanted) for kind in sorted({r[0] for r in wanted})}
    with capsys.disabled():
        print(f"\n{len(INVALID)} negative fixtures; schema rules: {counts}")
        print(f"rules without a negative fixture: {sorted(wanted - proved)}")
    assert set(counts) >= {"enum", "const", "required", "conditional", "not"}
    assert sorted(wanted - proved) == []


@pytest.mark.parametrize("kind", ["enum", "conditional"])
def test_a_new_rule_without_a_fixture_is_noticed(kind: str) -> None:
    schema = copy.deepcopy(SCHEMA)
    if kind == "enum":
        schema["definitions"]["calendar"]["properties"]["name"] = {"enum": ["A"]}
        new = ("enum", "/definitions/calendar/properties/name")
    else:
        schema["definitions"]["cutoff"]["allOf"] = [{"if": {}, "then": {}}]
        new = ("conditional", "/definitions/cutoff/allOf/0")
    assert new in rules(schema) - rules(SCHEMA)


# The table in ADR 0001: evidence, and the predicted values it allows.
AGREEMENT = {
    "published": {False},
    "rule_derived": {True},
    "predicted": {True},
    "tentative": {False},
    "unconfirmed": {False, True},
}


@pytest.mark.parametrize("group", DATED)
@pytest.mark.parametrize("evidence", AGREEMENT)
def test_evidence_table(group: str, evidence: str) -> None:
    def accepted(predicted: bool, extra: dict[str, Any]) -> bool:
        data = copy.deepcopy(DOCUMENTS["complete"])
        entry = data[group][0]
        for field in (*PREDICTION, "recheck_date"):
            entry.pop(field, None)
        entry.update(evidence=evidence, predicted=predicted, **extra)
        return errors("complete", data) == []

    recheck = {"recheck_date": "2050-02-01"}
    needed = {
        **(PREDICTION if evidence == "predicted" else {}),
        **(recheck if evidence in ("predicted", "tentative", "unconfirmed") else {}),
    }
    assert {p for p in (False, True) if accepted(p, needed)} == AGREEMENT[evidence]
    allowed = min(AGREEMENT[evidence])
    for field in needed:
        assert not accepted(allowed, {k: v for k, v in needed.items() if k != field}), field
    if evidence != "predicted":
        for field, value in PREDICTION.items():
            assert not accepted(allowed, {**needed, field: value}), field
    assert accepted(allowed, {**needed, **recheck}) is (evidence != "published")


@pytest.mark.parametrize(
    ("status", "fields", "valid"),
    [
        ("closed", {}, True),
        ("closed", {"scope": "settlement"}, False),
        ("early_close", {"early_close_time": "12:00", "scope": "trading"}, True),
        ("early_close", {"early_close_time": "12:00", "scope": "settlement"}, True),
        ("early_close", {"early_close_time": "12:00"}, False),
        ("early_close", {"early_close_time": "12:00", "scope": "invented"}, False),
        ("delayed_open", {"delayed_open_time": "12:00", "scope": "settlement"}, True),
        ("delayed_open", {"delayed_open_time": "12:00"}, False),
    ],
)
def test_ad_hoc_scope(status: str, fields: dict[str, str], valid: bool) -> None:
    data = copy.deepcopy(DOCUMENTS["complete"])
    data["ad_hoc_closures"][0].update(status=status, **fields)
    assert (errors("complete", data) == []) is valid


def test_special_opening_is_only_ever_open() -> None:
    data = copy.deepcopy(DOCUMENTS["complete"])
    data["special_openings"][0]["status"] = "closed"
    assert [error.json_path for error in errors("complete", data)] == [
        "$.special_openings[0].status"
    ]


PARAMETERS = {"month": 1, "day": 1, "weekday": "monday", "n": 1, "offset_days": 1}


@pytest.mark.parametrize(
    ("rule", "needed"),
    [
        ("fixed_date", {"month", "day"}),
        ("fixed_with_weekend_adjustment", {"month", "day"}),
        ("fixed_with_sunday_observance", {"month", "day"}),
        ("fixed_with_thursday_observance", {"month", "day"}),
        ("nth_weekday", {"month", "weekday", "n"}),
        ("last_weekday", {"month", "weekday"}),
        ("easter_offset", {"offset_days"}),
    ],
)
def test_rule_takes_exactly_its_own_parameters(rule: str, needed: set[str]) -> None:
    def accepted(fields: set[str]) -> bool:
        data = copy.deepcopy(DOCUMENTS["complete"])
        base = {k: v for k, v in data["rules"][0].items() if k not in PARAMETERS}
        data["rules"] = [{**base, "rule": rule, **{f: PARAMETERS[f] for f in fields}}]
        return errors("complete", data) == []

    assert accepted(needed)
    for field in PARAMETERS:
        assert not accepted(needed ^ {field}), field


@pytest.mark.parametrize(
    ("value", "valid"),
    [
        ("ZZAA", True),
        ("ZZ-SYSTEM", True),
        ("ZZ-SYSTEM-PART2", True),
        ("EU-S2", True),
        ("INTL-SYS-QAA", True),
        ("ZZAA-SYSTEM", False),
        ("INTL", True),  # four letters, so the shape of an FpML code; V13 checks the meaning
        ("INTX-SYSTEM", False),
        ("ZZ", False),
        ("ZZ-", False),
        ("ZZ--A", False),
        ("zz-system", False),
        ("ZZ_SYSTEM", False),
    ],
)
def test_calendar_id_shape(value: str, valid: bool) -> None:
    data = {**DOCUMENTS["complete"], "calendar_id": value}
    assert (errors("complete", data) == []) is valid


def test_patterns_use_no_lookaround() -> None:
    """Go and Rust regular expressions have none, and the schema must load there too."""
    patterns = [n["pattern"] for _, n in nodes(SCHEMA) if isinstance(n.get("pattern"), str)]
    assert patterns and not any("(?" in pattern for pattern in patterns)


@pytest.mark.parametrize("days", [[], [6], [4, 5], [0, 1, 2, 3, 4, 5, 6]])
def test_weekend_holds_zero_to_seven_days(days: list[int]) -> None:
    data = copy.deepcopy(DOCUMENTS["complete"])
    data["weekend"][0]["weekend_days"] = days
    assert errors("complete", data) == []


@pytest.mark.parametrize("field", ["rules", "closures", "ad_hoc_closures",
                                   "special_openings", "early_closes", "operating_hours", "cutoffs", "currencies"])
def test_lists_may_be_empty(field: str) -> None:
    assert errors("complete", {**DOCUMENTS["complete"], field: []}) == []


@pytest.mark.parametrize(
    ("evidence", "unconfirmed", "recheck", "valid"),
    [
        ("published", [], None, True),
        ("published", ["2050-01-05"], None, False),
        ("published", ["2050-01-05"], "2050-02-01", True),
        ("rule_derived", [], None, True),
        ("predicted", [], None, False),
        ("unpublished", [], None, False),
        ("unpublished", [], "2050-02-01", True),
    ],
)
def test_span_recheck_date(
    evidence: str, unconfirmed: list[str], recheck: str | None, valid: bool
) -> None:
    data = copy.deepcopy(DOCUMENTS["minimal"])
    span = data["verification"]["coverage"]["sources"][0]
    span.update(evidence=evidence, unconfirmed=unconfirmed, recheck_date=recheck)
    assert (errors("minimal", data) == []) is valid

"""The format of settlement_calendar.json: tools/built_format.py and schema/built.schema.json."""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any

import built_format
import jsonschema
import pytest
import repo_tree
from build import main as build
from built_format import BUILT, CITATION, CITED_LISTS, compact, expand, key_of, size, table_problems
from common import CannotRun, ForbiddenValue, generated_json
from hypothesis import given, settings
from hypothesis import strategies as st
from repo_tree import COMPLETE, read, write
from validate import main as validate

ROOT = Path(__file__).resolve().parent.parent
Json = dict[str, Any]
SOURCE: Json = json.loads((ROOT / "schema.json").read_text(encoding="utf-8"))
SCHEMA: Json = json.loads((ROOT / "schema/built.schema.json").read_text(encoding="utf-8"))
DOCUMENT = (ROOT / "docs/built_format.md").read_text(encoding="utf-8")
EXAMPLE: Json = json.loads(DOCUMENT.split("```json\n")[1].split("```")[0])
COMMITTED = read(ROOT / BUILT)


# --- a second reader, written from docs/built_format.md and from nothing else ---------------


def second_reader(file: Json) -> Json:
    if file["meta"]["format_version"].split(".")[0] != "2":
        raise SystemExit("unknown major version")
    lists = ["weekend", "rules", "closures", "ad_hoc_closures", "special_openings",
             "early_closes", "operating_hours", "cutoffs"]
    result = json.loads(json.dumps(file))
    del result["meta"]["format_version"]
    for calendar in result["calendars"]:
        sources, reasons = calendar.pop("sources"), calendar.pop("reasons")
        for name in lists:
            for entry in calendar[name]:
                row = sources[entry.pop("source")]
                entry["source_title"] = row["source_title"]
                entry["source_url"] = row["source_url"]
                entry["checked_on"] = row["checked_on"]
                if "reason" in entry:
                    entry["predicted_reason"] = reasons[entry.pop("reason")]
    return dict(result)


@pytest.mark.parametrize("built", [COMMITTED, EXAMPLE], ids=["the real file", "the example"])
def test_two_readers_agree(built: Json) -> None:
    before = copy.deepcopy(built)
    assert expand(built) == second_reader(built)
    assert built == before, "expand must not change its input"


def test_the_example_is_a_real_file() -> None:
    jsonschema.Draft7Validator(SCHEMA).validate(EXAMPLE)
    assert table_problems(EXAMPLE) == []
    full = expand(EXAMPLE)
    jsonschema.Draft7Validator(
        {"$ref": "#/definitions/registry", "definitions": SOURCE["definitions"]}
    ).validate(full)
    assert compact(full) == EXAMPLE
    assert full["calendars"][0]["closures"][1]["predicted_reason"].startswith("Invented Day falls")


# --- there and back -------------------------------------------------------------------------


def test_the_real_file_comes_back() -> None:
    assert generated_json(compact(expand(COMMITTED))) == (ROOT / BUILT).read_bytes()
    assert table_problems(COMMITTED) == []


DEFINITIONS = dict(zip(CITED_LISTS, (
    "weekend_entry", "rule", "closure", "ad_hoc_closure", "special_opening", "early_close",
    "operating_hours_entry", "cutoff"), strict=True))
values = st.one_of(st.text(max_size=5), st.integers(), st.booleans(), st.none())
few_texts = st.sampled_from(["", "a", "b", "é", "s0123abcd", "\u2028", '"'])


@st.composite
def generated_entries(draw: st.DrawFn, definition: str) -> Json:
    """Every required field, and each optional one or not. Few citations, so that some repeat."""
    declared = SOURCE["definitions"][definition]
    shared = (*CITATION, "predicted_reason")
    return {
        name: draw(few_texts if name in shared else values)
        for name in declared["properties"]
        if name in declared["required"] or draw(st.booleans())
    }


@st.composite
def generated_calendars(draw: st.DrawFn) -> Json:
    calendar: Json = {"calendar_id": draw(st.text(max_size=3)), "note": draw(values),
                      "verification": {"hours": [], "coverage": {"sources": [{"source": "a"}]}}}
    for name, definition in DEFINITIONS.items():
        calendar[name] = draw(st.lists(generated_entries(definition), max_size=3))
    return calendar


# A whole registry is slow to draw: the weekly profile would take longer than its job may.
FEWER = settings(max_examples=min(settings.default.max_examples, 3_000))
registries = st.fixed_dictionaries({
    "meta": st.fixed_dictionaries({"version": st.text(max_size=3)}),
    "calendars": st.lists(generated_calendars(), max_size=2),
})


@FEWER
@given(registries)
def test_any_registry_comes_back(full: Json) -> None:
    before = copy.deepcopy(full)
    built = compact(full)
    assert full == before, "compact must not change its input"
    assert expand(built) == second_reader(built) == full
    assert table_problems(built) == []
    for calendar in built["calendars"]:
        rows = [json.dumps(row, sort_keys=True) for row in calendar["sources"].values()]
        assert len(rows) == len(set(rows)), "each citation is there once"


def shuffled(node: Any, random: Any) -> Any:
    if isinstance(node, dict):
        names = list(node)
        random.shuffle(names)
        return {name: shuffled(node[name], random) for name in names}
    return [shuffled(child, random) for child in node] if isinstance(node, list) else node


@FEWER
@given(registries, st.randoms(use_true_random=False))
def test_the_order_of_the_fields_does_not_change_the_bytes(full: Json, random: Any) -> None:
    assert generated_json(compact(full)) == generated_json(compact(shuffled(full, random)))


def test_a_key_depends_on_its_content_alone() -> None:
    citation = {"source_title": "a", "source_url": "b", "checked_on": "c"}
    assert key_of("s", citation) == key_of("s", dict(reversed(citation.items())))
    assert re.fullmatch(r"s[0-9a-f]{8}", key_of("s", citation))
    first = compact(expand(EXAMPLE))["calendars"][0]
    longer = expand(EXAMPLE)
    longer["calendars"][0]["closures"].insert(0, {
        **longer["calendars"][0]["closures"][0], "source_title": "Another list"})
    second = compact(longer)["calendars"][0]
    assert first["sources"].items() < second["sources"].items(), "a new row renames no other"


# --- what is refused ------------------------------------------------------------------------


def test_two_contents_with_one_key_are_refused() -> None:
    with pytest.raises(ForbiddenValue, match="two contents have the key same"):
        compact(expand(EXAMPLE), make_key=lambda letter, content: "same")


@pytest.mark.parametrize(
    "change",
    [lambda e: e.pop("source_url"), lambda e: e.update(source="a"), lambda e: e.update(reason="a")],
    ids=["no address", "a source already", "a reason already"],
)
def test_an_entry_of_another_shape_is_refused(change: Any) -> None:
    full = expand(EXAMPLE)
    change(full["calendars"][0]["closures"][0])
    with pytest.raises(CannotRun, match="ZZ-INVENTED.closures: an entry does not follow"):
        compact(full)


@pytest.mark.parametrize("version", ["3.0.0", "1.1.0", "2", "", None])
def test_another_major_version_is_refused(version: str | None) -> None:
    built = copy.deepcopy(EXAMPLE)
    built["meta"]["format_version"] = version
    with pytest.raises(CannotRun, match=r"\$\.meta\.format_version"):
        expand(built)


def test_a_minor_version_is_read() -> None:
    built = copy.deepcopy(EXAMPLE)
    built["meta"]["format_version"] = "2.7.1"
    assert expand(built) == expand(EXAMPLE)


@pytest.mark.parametrize("built", [{}, {"meta": {"format_version": "2.0.0"}}, [], {
    "meta": {"format_version": "2.0.0"}, "calendars": [{"calendar_id": "ZZAA"}]}])
def test_another_shape_cannot_be_read(built: Any) -> None:
    with pytest.raises(CannotRun, match="does not follow schema/built.schema.json"):
        expand(built)


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    root = repo_tree.build(tmp_path / "repo")
    assert build(["--root", str(root)]) == 0
    assert validate(["--root", str(root)]) == 0
    return root


def dangling(calendar: Json) -> str:
    calendar["closures"][0]["source"] = "s00000000"
    return "$.calendars[0].closures[0].source: s00000000 is not in sources"


def dangling_reason(calendar: Json) -> str:
    entry = next(e for e in calendar["closures"] if "reason" in e)
    index = calendar["closures"].index(entry)
    entry["reason"] = "r00000000"
    return f"$.calendars[0].closures[{index}].reason: r00000000 is not in reasons"


def unused(calendar: Json) -> str:
    row = {"source_title": "Unused", "source_url": "https://example.org/u",
           "checked_on": "2050-01-02"}
    calendar["sources"][key_of("s", row)] = row
    return f"$.calendars[0].sources.{key_of('s', row)}: is used by no entry"


def wrong_key(calendar: Json) -> str:
    key = calendar["weekend"][0]["source"]
    calendar["sources"][key]["source_title"] = "Changed by hand"
    right = key_of("s", calendar["sources"][key])
    return f"$.calendars[0].sources.{key}: is not the key of its content, {right}"


@pytest.mark.parametrize("change", [dangling, dangling_reason, unused, wrong_key])
def test_broken_tables_fail_the_gate(
    tree: Path, capsys: pytest.CaptureFixture[str], change: Any
) -> None:
    built = read(tree / BUILT)
    message = change(built["calendars"][0])
    write(tree / BUILT, built)
    capsys.readouterr()
    assert validate(["--root", str(tree)]) == 1
    assert f"{BUILT}: {message} (ADR 0006, D35)" in capsys.readouterr().err.splitlines()
    if change in (dangling, dangling_reason):
        with pytest.raises(ForbiddenValue, match="is not in"):
            expand(built)


def test_version_3_fails_the_gate(tree: Path, capsys: pytest.CaptureFixture[str]) -> None:
    built = read(tree / BUILT)
    built["meta"]["format_version"] = "3.0.0"
    write(tree / BUILT, built)
    capsys.readouterr()
    assert validate(["--root", str(tree)]) == 1
    assert f"{BUILT}: $.meta.format_version: '2.0.0' was expected" in capsys.readouterr().err


def test_a_calendar_over_the_limit_fails_the_build(
    tree: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    before = (tree / BUILT).read_bytes()
    calendar = next(c for c in read(tree / BUILT)["calendars"]
                    if f"calendars/{c['calendar_id']}.json" == COMPLETE)
    capsys.readouterr()
    monkeypatch.setattr("build.MAX_CALENDAR_BYTES", size(calendar))
    assert build(["--root", str(tree)]) == 0, "the limit itself is allowed"
    monkeypatch.setattr("build.MAX_CALENDAR_BYTES", size(calendar) - 1)
    assert build(["--root", str(tree)]) == 1
    assert (f"$.calendars[0]: {calendar['calendar_id']} has {size(calendar)} bytes, more than the "
            f"limit of {size(calendar) - 1}") in capsys.readouterr().err
    assert (tree / BUILT).read_bytes() == before


def test_the_size_is_the_one_in_the_file() -> None:
    assert built_format.MAX_CALENDAR_BYTES == 750_000
    empty = len(generated_json({**COMMITTED, "calendars": []})) + len("\n  ")
    sizes = [size(calendar) for calendar in COMMITTED["calendars"]]
    # Between two calendars there is a comma as well.
    assert empty + sum(sizes) + len(sizes) - 1 == len((ROOT / BUILT).read_bytes())


def test_the_build_notices_a_loss(
    tree: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def careless(full: Json) -> Json:
        built = compact(full)
        built["calendars"][0]["closures"][0].pop("evidence")
        return built

    monkeypatch.setattr("build.compact", careless)
    assert build(["--root", str(tree)]) == 1
    assert "$: does not expand to the full form (ADR 0006, D35)" in capsys.readouterr().err


# --- the schema -----------------------------------------------------------------------------


def objects(node: Any) -> list[Json]:
    """Every schema of an object, at any depth."""
    if isinstance(node, list):
        return [found for child in node for found in objects(child)]
    if not isinstance(node, dict):
        return []
    here = [node] if node.get("type") == "object" else []
    return here + [found for child in node.values() for found in objects(child)]


def test_the_schema_is_closed_and_names_the_version() -> None:
    jsonschema.Draft7Validator.check_schema(SCHEMA)
    assert SCHEMA["$schema"] == "http://json-schema.org/draft-07/schema#"
    assert all(found["additionalProperties"] is False for found in objects(SCHEMA))
    version = SCHEMA["definitions"]["meta"]["properties"]["format_version"]["const"]
    assert version == built_format.FORMAT_VERSION and SCHEMA["$id"].endswith(f"/built/{version}")


def as_built(name: str, definition: Json) -> Json:
    """A definition of schema.json, as the built format must have it."""
    text = json.dumps(definition).replace('"predicted_reason"', '"reason"')
    changed: Json = json.loads(text)
    fields = changed.get("properties", {})
    if name in DEFINITIONS.values():
        for field in CITATION:
            del fields[field]
        fields["source"] = SCHEMA["definitions"][name]["properties"]["source"]
        changed["required"] = [f for f in changed["required"] if f not in CITATION] + ["source"]
        if "reason" in fields:
            fields["reason"] = SCHEMA["definitions"][name]["properties"]["reason"]
    if name == "calendar":
        for table in ("sources", "reasons"):
            fields[table] = SCHEMA["definitions"][name]["properties"][table]
        changed["required"] += ["sources", "reasons"]
    if name == "meta":
        for field in ("format_version", "schema_version"):  # schema.json has its own version only.
            fields[field] = SCHEMA["definitions"][name]["properties"][field]
        changed["required"].append("format_version")
    changed["required"] = sorted(changed.get("required", []))
    changed.pop("description", None)
    return changed


@pytest.mark.parametrize("name", sorted(SOURCE["definitions"].keys() - {"registry"}))
def test_the_two_schemas_agree(name: str) -> None:
    found = dict(SCHEMA["definitions"][name])
    found["required"] = sorted(found.get("required", []))
    found.pop("description", None)
    assert found == as_built(name, SOURCE["definitions"][name])


def test_the_new_definitions() -> None:
    added = SCHEMA["definitions"].keys() - SOURCE["definitions"].keys()
    assert added == {"citation", "source_key", "reason_key"}
    source = {"$ref": "#/definitions/source_key"}
    for name in DEFINITIONS.values():
        fields = SCHEMA["definitions"][name]["properties"]
        assert {k: v for k, v in fields["source"].items() if k != "description"} == source
    closure = SOURCE["definitions"]["closure"]["properties"]
    assert SCHEMA["definitions"]["citation"]["properties"] == {f: closure[f] for f in CITATION}


# --- the document ---------------------------------------------------------------------------


def test_the_document_names_every_list_and_the_version() -> None:
    said = DOCUMENT.split("names its citation by a key:")[1].split("\n\n")[0]
    assert set(re.findall(r"`(\w+)`", said)) == set(CITED_LISTS)
    assert DOCUMENT.startswith(f"# The built file: format {built_format.FORMAT_VERSION}\n")

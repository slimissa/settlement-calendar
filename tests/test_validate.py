"""tools/validate.py: a valid tree, and for each V rule what it refuses and what it allows."""

from __future__ import annotations

import copy
import zoneinfo
from collections.abc import Callable
from pathlib import Path
from typing import Any

import build
import pytest
import repo_tree
from built_format import compact
from repo_tree import COMPLETE, MINIMAL, read, write
from validate import RULES, main

Edit = Callable[[Any], Any]


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    return repo_tree.build(tmp_path / "repo")


def run(root: Path) -> int:
    return main(["--root", str(root)])


def edit(tree: Path, name: str, change: Edit) -> None:
    data = read(tree / name)
    change(data)
    write(tree / name, data)


def spans(data: Any) -> Any:
    return data["verification"]["coverage"]["sources"]


def set_range(data: Any, start: str, end: str) -> None:
    """Move the range, and the coverage with it."""
    data["generation_range"] = [start, end]
    data["verification"]["coverage"].update({"from": start, "to": end})
    spans(data)[0].update({"from": start, "to": end})


def rename(data: Any, identity: str, **fields: Any) -> None:
    data.update(calendar_id=identity, **fields)


def test_valid_tree_passes(tree: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(tree) == 0
    assert capsys.readouterr().out == "validate: OK (2 calendars)\n"


def test_repository_passes() -> None:
    assert main([]) == 0


def test_no_calendar(tree: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tree / COMPLETE).unlink()
    (tree / MINIMAL).unlink()
    assert run(tree) == 0
    assert capsys.readouterr().out == "validate: OK (0 calendars)\n"


AT = "$.verification.coverage"
# (rule, file, change, the lines expected on stderr after "<file>: ")
BROKEN: list[tuple[str, str, Edit, list[str]]] = [
    ("V2 weekend", COMPLETE, lambda d: d["weekend"][1].update(effective_from="2050-01-01"),
     ["$.weekend[1].effective_from: V2: 2050-01-01 is not after 2050-01-01"]),
    ("V2 operating_hours", COMPLETE,
     lambda d: d["operating_hours"][1].update(effective_from="2049-01-01"),
     ["$.operating_hours[1].effective_from: V2: 2049-01-01 is not after 2050-01-01"]),
    ("V2 cutoffs", COMPLETE, lambda d: d["cutoffs"].append(copy.deepcopy(d["cutoffs"][0])),
     ["$.cutoffs[4].effective_from: V2: 2050-01-01 is not after 2050-01-01"]),
    ("V3", MINIMAL, lambda d: d["weekend"][0].update(effective_from="2050-01-02"),
     ["$.weekend[0].effective_from: V3: 2050-01-02 is after the range starts, 2050-01-01"]),
    ("V4", MINIMAL, lambda d: set_range(d, "2050-12-31", "2050-12-30"),
     ["$.generation_range: V4: 2050-12-31 is after 2050-12-30"]),
    ("V5 closures", COMPLETE, lambda d: d["closures"][0].update(date="2049-12-31"),
     ["$.closures[0].date: V5: 2049-12-31 is outside 2050-01-01..2050-12-31"]),
    ("V5 ad_hoc_closures", COMPLETE, lambda d: d["ad_hoc_closures"][2].update(date="2051-01-01"),
     ["$.ad_hoc_closures[2].date: V5: 2051-01-01 is outside 2050-01-01..2050-12-31"]),
    ("V5 early_closes", COMPLETE, lambda d: d["early_closes"][1].update(date="2051-01-01"),
     ["$.early_closes[1].date: V5: 2051-01-01 is outside 2050-01-01..2050-12-31"]),
    ("V5 special_openings", COMPLETE,
     lambda d: d["special_openings"][0].update(date="2049-12-31"),
     ["$.special_openings[0].date: V5: 2049-12-31 is outside 2050-01-01..2050-12-31"]),
    ("V6 special_openings", COMPLETE,
     lambda d: d["special_openings"][1].update(date="2050-01-15"),
     ["$.special_openings[1]: V6: 2050-01-15 is not after 2050-01-15"]),
    ("V6 ad_hoc_closures scope", COMPLETE,
     lambda d: d["ad_hoc_closures"][2].update(date="2050-06-09", scope="settlement"),
     ["$.ad_hoc_closures[2]: V6: 2050-06-09 settlement is not after 2050-06-09 trading"]),
    ("V6 closures", COMPLETE, lambda d: d["closures"][1].update(date="2050-01-11"),
     ["$.closures[1]: V6: 2050-01-11 is not after 2050-01-11"]),
    ("V6 ad_hoc_closures", COMPLETE, lambda d: d["ad_hoc_closures"].reverse(),
     ["$.ad_hoc_closures[1]: V6: 2050-06-09 trading is not after 2050-06-10 settlement",
      "$.ad_hoc_closures[2]: V6: 2050-06-08 is not after 2050-06-09 trading"]),
    ("V6 early_closes", COMPLETE, lambda d: d["early_closes"].reverse(),
     ["$.early_closes[1]: V6: 2050-08-03 settlement is not after 2050-08-03 trading"]),
    ("V7 ad_hoc_closures", COMPLETE, lambda d: d["ad_hoc_closures"][0].update(date="2050-05-17"),
     ["$.ad_hoc_closures[0].date: V7: 2050-05-17 is fully closed in closures"]),
    ("V7 early_closes", COMPLETE, lambda d: d["early_closes"][0].update(date="2050-05-17"),
     ["$.early_closes[0].date: V7: 2050-05-17 is fully closed in closures"]),
    ("V7 special_openings", COMPLETE,
     lambda d: d["closures"][0].update(date="2050-01-15"),
     ["$.special_openings[0].date: V7: 2050-01-15 is fully closed in closures"]),
    ("V7 an ad hoc closure beside a planned early close", COMPLETE,
     lambda d: d["early_closes"][0].update(date="2050-06-08"),
     ["$.early_closes[0].date: V7: 2050-06-08 is fully closed in ad_hoc_closures"]),
    ("V7 an ad hoc closure beside an ad hoc early close", COMPLETE,
     lambda d: d["ad_hoc_closures"][1].update(date="2050-06-08"),
     ["$.ad_hoc_closures[1].date: V7: 2050-06-08 is fully closed in ad_hoc_closures"]),
    ("V8 from", MINIMAL, lambda d: d["verification"]["coverage"].update({"from": "2050-01-02"}),
     [f"{AT}.from: V8: 2050-01-02 is not 2050-01-01, as in generation_range"]),
    ("V8 to", MINIMAL, lambda d: d["verification"]["coverage"].update({"to": "2050-12-30"}),
     [f"{AT}.to: V8: 2050-12-30 is not 2050-12-31, as in generation_range"]),
    ("V8 gap at the start", MINIMAL, lambda d: spans(d)[0].update({"from": "2050-01-03"}),
     [f"{AT}.sources[0]: V8: leaves a gap from 2050-01-01 to 2050-01-02"]),
    ("V8 gap at the end", MINIMAL, lambda d: spans(d)[0].update({"to": "2050-12-30"}),
     [f"{AT}.sources: V8: leaves a gap from 2050-12-31 to 2050-12-31"]),
    ("V8 gap in the middle", COMPLETE, lambda d: spans(d)[1].update({"from": "2050-04-02"}),
     [f"{AT}.sources[1]: V8: leaves a gap from 2050-04-01 to 2050-04-01"]),
    ("V8 overlap", COMPLETE, lambda d: spans(d)[1].update({"from": "2050-03-31"}),
     [f"{AT}.sources[1]: V8: 2050-03-31 overlaps the spans before it, which end on 2050-03-31"]),
    ("V8 outside", MINIMAL, lambda d: spans(d)[0].update({"to": "2051-01-01"}),
     [f"{AT}.sources[0]: V8: 2050-01-01..2051-01-01 goes outside 2050-01-01..2050-12-31"]),
    ("V8 reversed span", MINIMAL,
     lambda d: spans(d)[0].update({"from": "2050-12-31", "to": "2050-01-01"}),
     [f"{AT}.sources[0]: V8: 2050-12-31 is after 2050-01-01",
      f"{AT}.sources: V8: leaves a gap from 2050-01-01 to 2050-12-31"]),
    ("V8 no span", MINIMAL, lambda d: spans(d).clear(),
     [f"{AT}.sources: V8: leaves a gap from 2050-01-01 to 2050-12-31"]),
    ("V9 unconfirmed", COMPLETE, lambda d: spans(d)[0].update(unconfirmed=["2050-04-01"]),
     [f"{AT}.sources[0].unconfirmed[0]: V9: 2050-04-01 is outside 2050-01-01..2050-03-31"]),
    ("V9 contradicted_by", COMPLETE, lambda d: spans(d)[0].update(contradicted_by=["2049-12-31"]),
     [f"{AT}.sources[0].contradicted_by[0]: V9: 2049-12-31 is outside 2050-01-01..2050-03-31"]),
    ("V10", COMPLETE, lambda d: spans(d)[1]["documents"][1].update(covers_to="2050-07-01"),
     [f"{AT}.sources[1].documents[1].covers_to: V10: is 2050-07-01, but "
      "https://example.org/list already has 2050-06-30"]),
    ("V11", COMPLETE, lambda d: d["rules"][0].update(effective_to="2049-12-31"),
     ["$.rules[0].effective_to: V11: 2049-12-31 is before 2050-01-01"]),
    ("V12", MINIMAL, lambda d: d.update(timezone="Invented/Nowhere"),
     ["$.timezone: V12: Invented/Nowhere is not an IANA time zone"]),
    ("V13 FpML id with no code", MINIMAL, lambda d: d.update(fpml_business_center=None),
     ["$.fpml_business_center: V13: is None, but the id ZZAA is an FpML code"]),
    ("V13 FpML id with another code", MINIMAL, lambda d: d.update(fpml_business_center="ZZBB"),
     ["$.fpml_business_center: V13: is ZZBB, but the id ZZAA is an FpML code"]),
    ("V13 scoped id with a code", COMPLETE, lambda d: d.update(fpml_business_center="ZZAA"),
     ["$.fpml_business_center: V13: is ZZAA, but a scoped id needs null"]),
    ("V13 another country", COMPLETE, lambda d: d.update(country_code="ZY"),
     ["$.country_code: V13: is ZY, but the id's scope is ZZ"]),
    ("V13 no country", COMPLETE, lambda d: d.update(country_code=None),
     ["$.country_code: V13: is None, but the id's scope is ZZ"]),
    ("V15", COMPLETE, lambda d: d["ad_hoc_closures"][2].update(date="2050-08-03"),
     ["$.ad_hoc_closures[2]: V15: 2050-08-03 already has a settlement early close in "
      "early_closes"]),
    ("V16 equal", COMPLETE, lambda d: d["operating_hours"][1].update(close="00:00", close_day_offset=0),
     ["$.operating_hours[1].close: V16: 00:00 (day +0) is not after 00:00 (day +0)"]),
    ("V16 before", COMPLETE, lambda d: d["operating_hours"][0].update(open_day_offset=0),
     ["$.operating_hours[0].close: V16: 19:00 (day +0) is not after 21:00 (day +0)"]),
    ("V17 a weekday", COMPLETE, lambda d: d["special_openings"][0].update(date="2050-01-14"),
     ["$.special_openings[0].date: V17: 2050-01-14 is not a weekend day, under the weekend in "
      "force from 2050-01-01"]),
    ("V17 a later weekend", COMPLETE,
     lambda d: d["special_openings"][1].update(date="2050-07-02"),
     ["$.special_openings[1].date: V17: 2050-07-02 is not a weekend day, under the weekend in "
      "force from 2050-07-01"]),
    ("line feed", COMPLETE, lambda d: d["cutoffs"][0].update(time="17:00\n"),
     ["$.cutoffs[0].time: ends with a line feed"]),
    ("schema", MINIMAL, lambda d: d.update(kind="invented", weekend=[]),
     ["$.kind: 'invented' is not one of ['payment_system', 'securities_settlement', "
      "'market_association', 'banking_day', 'fx_settlement', 'benchmark_publication']",
      "$.weekend: [] should be non-empty"]),
]


@pytest.mark.parametrize(("file", "change", "expected"), [b[1:] for b in BROKEN],
                         ids=[b[0] for b in BROKEN])
def test_broken_rule(
    tree: Path, capsys: pytest.CaptureFixture[str], file: str, change: Edit, expected: list[str]
) -> None:
    edit(tree, file, change)
    assert run(tree) == 1
    assert capsys.readouterr().err.splitlines() == [f"{file}: {line}" for line in expected]


def replace(tree: Path, name: str, change: Edit) -> str:
    """Rename a calendar to the id the change gives it."""
    data = read(tree / name)
    change(data)
    (tree / name).unlink()
    file = f"calendars/{data['calendar_id']}.json"
    write(tree / file, data)
    return file


IDENTITY: list[tuple[str, Edit, list[str]]] = [
    ("V13 EU", lambda d: rename(d, "EU-INVENTED"),
     ["$.country_code: V13: is ZZ, but the scope EU needs null"]),
    ("V13 INTL", lambda d: rename(d, "INTL-INVENTED"),
     ["$.country_code: V13: is ZZ, but the scope INTL needs null"]),
    ("V13 benchmark of two parts", lambda d: rename(d, "ZZ-INVENTED", kind="benchmark_publication"),
     ["$.calendar_id: V13: ZZ-INVENTED is not <scope>-<ADMINISTRATOR>-<BENCHMARK>"]),
    ("V13 benchmark with a code",
     lambda d: rename(d, "ZZ-INVENTED-RATE", kind="benchmark_publication",
                      fpml_business_center="ZZAA"),
     ["$.fpml_business_center: V13: is ZZAA, but a scoped id needs null"]),
    ("V13 benchmark with an FpML id",
     lambda d: rename(d, "ZZBB", kind="benchmark_publication", fpml_business_center="ZZBB"),
     ["$.calendar_id: V13: ZZBB is not <scope>-<ADMINISTRATOR>-<BENCHMARK>",
      "$.fpml_business_center: V13: is ZZBB, but a benchmark needs null"]),
    ("V14 no currency", lambda d: rename(d, "INTL-CLS", country_code=None),
     ["$.calendar_id: V14: INTL-CLS is not INTL-CLS-<CCY>"]),
    ("V14 bad currency", lambda d: rename(d, "INTL-CLS-QAAA", country_code=None),
     ["$.calendar_id: V14: INTL-CLS-QAAA is not INTL-CLS-<CCY>"]),
    ("V14 other currencies", lambda d: rename(d, "INTL-CLS-QAA", country_code=None),
     ["$.currencies: V14: is ['QAA', 'QBB'], but the id needs ['QAA']"]),
]


@pytest.mark.parametrize(("change", "expected"), [i[1:] for i in IDENTITY],
                         ids=[i[0] for i in IDENTITY])
def test_broken_identity(
    tree: Path, capsys: pytest.CaptureFixture[str], change: Edit, expected: list[str]
) -> None:
    file = replace(tree, COMPLETE, change)
    assert run(tree) == 1
    assert capsys.readouterr().err.splitlines() == [f"{file}: {line}" for line in expected]


def next_cutoff(data: Any) -> None:
    data["cutoffs"].append({**data["cutoffs"][0], "effective_from": "2050-07-01"})


ALLOWED: list[tuple[str, str, Edit]] = [
    ("V1 another id", MINIMAL, lambda d: rename(d, "ZZBB", fpml_business_center="ZZBB")),
    ("V2 a later cut-off of one kind", COMPLETE, next_cutoff),
    ("V2 equal dates in rules", COMPLETE, lambda d: d["rules"].append(d["rules"][0])),
    ("V3 a weekend older than the range", MINIMAL,
     lambda d: d["weekend"][0].update(effective_from="1999-01-01")),
    ("V4 a range of one day", MINIMAL, lambda d: set_range(d, "2050-01-01", "2050-01-01")),
    ("V5 the last day of the range", COMPLETE,
     lambda d: d["closures"][4].update(date="2050-12-31")),
    ("V6 one date with two scopes", COMPLETE, lambda d: None),
    ("V6 a closure on a weekend day", COMPLETE,
     lambda d: d["closures"][0].update(date="2050-01-08")),
    ("V6 one ad hoc date with two scopes", COMPLETE,
     lambda d: d["ad_hoc_closures"][1].update(date="2050-06-10", scope="settlement")
     or d["ad_hoc_closures"][2].update(scope="trading")),
    ("V7 a delayed open on the day of a planned early close", COMPLETE,
     lambda d: d["ad_hoc_closures"].append(
         {**d["ad_hoc_closures"][1], "date": "2050-08-03"})),
    ("V15 the other scope", COMPLETE,
     lambda d: (d["early_closes"].pop(), d["ad_hoc_closures"][2].update(
         date="2050-08-03", scope="trading"))),
    ("V16 across midnight", COMPLETE, lambda d: None),
    ("V17 a weekend day", COMPLETE,
     lambda d: d["special_openings"][1].update(date="2050-02-06")),
    ("V8 one span for the range", COMPLETE,
     lambda d: (spans(d).__delitem__(slice(1, None)), spans(d)[0].update({"to": "2050-12-31"}))),
    ("V9 the last day of a span", COMPLETE,
     lambda d: spans(d)[0].update(unconfirmed=["2050-03-31"])),
    ("V10 one covers_to in two spans", COMPLETE, lambda d: None),
    ("V11 a rule of one day", COMPLETE, lambda d: d["rules"][0].update(effective_to="2050-01-01")),
    ("V12 a real zone", MINIMAL, lambda d: d.update(timezone="America/New_York")),
    ("V13 EU", COMPLETE, lambda d: rename(d, "EU-INVENTED", country_code=None)),
    ("V13 INTL", COMPLETE, lambda d: rename(d, "INTL-INVENTED", country_code=None)),
    ("V13 benchmark", COMPLETE,
     lambda d: rename(d, "ZZ-INVENTED-RATE", kind="benchmark_publication")),
    ("V13 benchmark of four parts", COMPLETE,
     lambda d: rename(d, "ZZ-INVENTED-RATE-3M", kind="benchmark_publication")),
    ("V13 a country for an FpML id", MINIMAL, lambda d: d.update(country_code="ZZ")),
    ("V14 CLS", COMPLETE,
     lambda d: rename(d, "INTL-CLS-QAA", country_code=None, currencies=["QAA"])),
]


@pytest.mark.parametrize(("file", "change"), [a[1:] for a in ALLOWED], ids=[a[0] for a in ALLOWED])
def test_allowed(
    tree: Path, capsys: pytest.CaptureFixture[str], file: str, change: Edit
) -> None:
    replace(tree, file, change)
    assert run(tree) == 0, capsys.readouterr().err


def test_every_rule_has_a_negative_and_a_positive_test() -> None:
    numbers = {"V1"} | {rule.__name__.split("_")[0].upper() for rule in RULES}
    assert numbers == {f"V{n}" for n in range(1, 18)}
    refused = {name.split()[0] for name, *_ in [*BROKEN, *IDENTITY]} | {"V1"}
    assert numbers <= refused
    assert numbers <= {name.split()[0] for name, *_ in ALLOWED}


def test_v1_file_name_and_duplicate_id(tree: Path, capsys: pytest.CaptureFixture[str]) -> None:
    write(tree / "calendars/ZZBB.json", read(tree / MINIMAL))
    assert run(tree) == 1
    assert capsys.readouterr().err.splitlines() == [
        "calendars/ZZBB.json: $.calendar_id: V1: needs the file name calendars/ZZAA.json",
        "calendars/ZZBB.json: $.calendar_id: V1: ZZAA is already in calendars/ZZAA.json",
    ]


def test_built_file_is_checked(tree: Path, capsys: pytest.CaptureFixture[str]) -> None:
    calendar = read(tree / MINIMAL)
    twice = compact({"meta": {}, "calendars": [calendar, calendar]})["calendars"]
    edit(tree, "settlement_calendar.json", lambda d: d.update(calendars=twice))
    assert run(tree) == 1
    assert "$.calendars[1].calendar_id: V1: ZZAA is already in" in capsys.readouterr().err
    edit(tree, "settlement_calendar.json", lambda d: d["meta"].update(license="Invented"))
    assert run(tree) == 1
    assert "settlement_calendar.json: $.meta.license:" in capsys.readouterr().err


def test_rules_run_on_the_built_file(tree: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The build can add a date that breaks a rule which the file in calendars/ satisfies."""
    def ad_hoc_on_a_ruled_day(data: Any) -> None:
        data["ad_hoc_closures"][0]["date"] = "2050-04-14"

    edit(tree, COMPLETE, ad_hoc_on_a_ruled_day)
    assert build.main(["--root", str(tree)]) == 0
    capsys.readouterr()
    assert run(tree) == 1
    assert capsys.readouterr().err.splitlines() == [
        "settlement_calendar.json: $.calendars[0].ad_hoc_closures[0].date: V7: 2050-04-14 is "
        "fully closed in closures",
    ]


def test_problems_in_every_file_are_printed(
    tree: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    edit(tree, COMPLETE, lambda d: d.update(timezone="Invented/Nowhere"))
    edit(tree, MINIMAL, lambda d: d.update(kind="invented"))
    assert run(tree) == 1
    assert len(capsys.readouterr().err.splitlines()) == 2


def test_no_time_zone_data_cannot_run(tree: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(zoneinfo, "available_timezones", set)
    assert run(tree) == 2


@pytest.mark.parametrize(
    "name", ["schema.json", "schema/built.schema.json", "settlement_calendar.json"]
)
def test_missing_file_cannot_run(tree: Path, name: str) -> None:
    (tree / name).unlink()
    assert run(tree) == 2


@pytest.mark.parametrize("name", ["schema.json", MINIMAL])
def test_bad_json_cannot_run(tree: Path, name: str) -> None:
    (tree / name).write_text("{", encoding="utf-8")
    assert run(tree) == 2


def test_unusable_schema_and_missing_folder_cannot_run(tree: Path, tmp_path: Path) -> None:
    write(tree / "schema.json", {"definitions": {}})
    assert run(tree) == 2
    assert run(tmp_path) == 2

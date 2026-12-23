"""tools/vendor_fpml.py, on an invented coding scheme."""

from __future__ import annotations

import json
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

import pytest
from common import sha256
from vendor_fpml import UNIVERSES, Source, Universe, main

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "fpml"
XML = (FIXTURES / "scheme.xml").read_bytes()


@dataclass
class Case:
    """A temporary repository, an archive, and the table that describes it."""

    root: Path
    archive: Path
    universe: Universe

    def write(self) -> int:
        args = ["--write", "--schemes-zip", str(self.archive), "--date", "2026-01-02"]
        return main(["--root", str(self.root), *args], (self.universe,))

    def check(self) -> int:
        return main(["--root", str(self.root), "--check"], (self.universe,))

    def with_source(self, **changes: str) -> None:
        self.universe = replace(self.universe, source=replace(self.universe.source, **changes))

    def files(self) -> dict[str, bytes]:
        return {
            p.relative_to(self.root).as_posix(): p.read_bytes()
            for p in self.root.rglob("*")
            if p.is_file()
        }


MakeCase = Callable[..., Case]


@pytest.fixture
def make_case(tmp_path: Path) -> MakeCase:
    def make(xml: bytes = XML) -> Case:
        path = tmp_path / "schemes.zip"
        with zipfile.ZipFile(path, "w") as opened:
            opened.writestr("list/scheme.xml", xml)
        source = Source(sha256(path.read_bytes()), "list/scheme.xml", sha256(xml), "1.0.0", "1-0",
                        "2001-02-03", "https://example.org/")
        universe = Universe("scheme", source, "http://example.org/invented-scheme", 2)
        return Case(tmp_path / "repo", path, universe)

    return make


def test_write_then_check(make_case: MakeCase) -> None:
    case = make_case()
    assert case.write() == 0
    files = case.files()
    assert sorted(files) == ["tools/fpml/scheme.json", "tools/fpml/scheme.meta.json"]
    assert json.loads(files["tools/fpml/scheme.json"]) == {"codes": ["TEST/A", "TEST/B"]}
    assert case.check() == 0
    assert case.files() == files, "--check must not write"
    assert case.write() == 0
    assert case.files() == files, "two writes must give identical bytes"
    assert not any(b"nvented desc" in content or b"must never" in content
                   for content in files.values())


def test_wrong_count_exits_1(make_case: MakeCase, capsys: pytest.CaptureFixture[str]) -> None:
    case = make_case()
    case.universe = replace(case.universe, count=3)
    assert case.write() == 1
    assert "has 2 codes, not 3" in capsys.readouterr().err
    assert case.files() == {}


def test_wrong_archive_hash_exits_1(
    make_case: MakeCase, capsys: pytest.CaptureFixture[str]
) -> None:
    case = make_case()
    case.archive.write_bytes(case.archive.read_bytes() + b"\0")
    assert case.write() == 1
    assert "schemes.zip: $: SHA-256 is" in capsys.readouterr().err
    assert case.files() == {}


def test_wrong_member_hash_exits_1(
    make_case: MakeCase, capsys: pytest.CaptureFixture[str]
) -> None:
    case = make_case()
    case.with_source(member_sha256="0" * 64)
    assert case.write() == 1
    assert "schemes.zip: list/scheme.xml: SHA-256 is" in capsys.readouterr().err


@pytest.mark.parametrize("content", [b"<gcl:CodeList", b"", b"not xml"])
def test_unreadable_scheme_exits_2(make_case: MakeCase, content: bytes) -> None:
    case = make_case(content)
    assert case.write() == 2
    assert case.files() == {}


def test_absent_archive_exits_2(make_case: MakeCase) -> None:
    case = make_case()
    case.archive.unlink()
    assert case.write() == 2


def test_absent_member_exits_2(make_case: MakeCase) -> None:
    case = make_case()
    case.with_source(member="other.xml")
    assert case.write() == 2


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        (b"/invented-scheme<", b"/another-scheme<", "canonical URI is"),
        (b"<Version>1-0<", b"<Version>1-1<", "version is '1-1', not '1-0'"),
        (b"2001-02-03", b"2001-02-04", "publication date is '2001-02-04'"),
        (b'Id="Code"', b'Id="Other"', "the first column is not Code"),
        (b">TEST/B<", b">TEST/A<", "holds a code twice"),
    ],
)
def test_scheme_identity_is_checked(
    make_case: MakeCase, capsys: pytest.CaptureFixture[str], old: bytes, new: bytes, message: str
) -> None:
    assert old in XML
    assert make_case(XML.replace(old, new)).write() == 1
    assert message in capsys.readouterr().err


@pytest.mark.parametrize(
    ("name", "content", "message"),
    [
        ("scheme.json", None, "tools/fpml/scheme.json: $: is missing"),
        ("scheme.meta.json", None, "tools/fpml/scheme.meta.json: $: is missing"),
        ("stray.json", "{}\n", "tools/fpml/stray.json: $: is not declared"),
        ("scheme.json", '{"codes": ["TEST/A"]}\n', "$.codes: has 1 codes, not 2"),
        ("scheme.json", '{"codes": ["TEST/B", "TEST/A"]}\n', "$.codes: is not sorted"),
        ("scheme.json", '{"codes": ["TEST/B", "TEST/B"]}\n', "$.codes: holds a code twice"),
        ("scheme.json", '{"codes": 5}\n', "$.codes: is not a list"),
        ("scheme.json", '{"codes": ["TEST/A", "TEST/B"]}\n', "$: is not in the generated layout"),
        ("scheme.json", '{"codes": ["TEST/A", "TEST/C"]}\n', "snapshot_sha256: does not match"),
    ],
)
def test_check_finds_a_changed_file(
    make_case: MakeCase,
    capsys: pytest.CaptureFixture[str],
    name: str,
    content: str | None,
    message: str,
) -> None:
    case = make_case()
    case.write()
    path = case.root / "tools/fpml" / name
    if content is None:
        path.unlink()
    else:
        path.write_text(content, encoding="utf-8")
    assert case.check() == 1
    assert message in capsys.readouterr().err


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("2001-02-03", "2001-02-04", "$: differs from the table"),
        ("2026-01-02", "someday", "$.meta.vendored_at: is missing or not a date"),
    ],
)
def test_check_finds_changed_provenance(
    make_case: MakeCase, capsys: pytest.CaptureFixture[str], old: str, new: str, message: str
) -> None:
    case = make_case()
    case.write()
    path = case.root / "tools/fpml/scheme.meta.json"
    path.write_text(path.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")
    assert case.check() == 1
    assert f"tools/fpml/scheme.meta.json: {message}" in capsys.readouterr().err


def test_check_with_bad_json_exits_2(make_case: MakeCase) -> None:
    case = make_case()
    case.write()
    (case.root / "tools/fpml/scheme.json").write_text("{", encoding="utf-8")
    assert case.check() == 2


@pytest.mark.parametrize(
    "args", [[], ["--write"], ["--write", "--date", "2026-01-02"], ["--check", "--date", "2026-01-02"]]
)
def test_bad_arguments_exit_2(tmp_path: Path, args: list[str]) -> None:
    with pytest.raises(SystemExit) as caught:
        main(["--root", str(tmp_path), *args])
    assert caught.value.code == 2


def test_committed_code_list() -> None:
    assert main(["--check"]) == 0
    assert {u.name: u.count for u in UNIVERSES} == {"business_center": 212}


def test_committed_meta_follows_contract_cc_2() -> None:
    for universe in UNIVERSES:
        meta = json.loads((ROOT / universe.meta).read_text(encoding="utf-8"))["meta"]
        assert {"source", "source_version", "vendored_at", "review_by", "refresh_cadence"} <= set(meta)
        assert len(meta["source_version"].split(".")) == 3

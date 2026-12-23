"""qlf-sentinel's client contract: the release manifest, the gates, the sources, the consumers."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import gen_registry_release
import gen_sentinel_sources
import jsonschema
import pytest
import repo_tree
import update_facts
from common import sha256
from repo_tree import COMPLETE, MINIMAL, read, write

ROOT = Path(__file__).resolve().parent.parent
Capture = pytest.CaptureFixture[str]


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    """The small repository, with one vendored file, a changelog and its facts."""
    root = repo_tree.build(tmp_path / "repo")
    schema = (ROOT / "registry_release.schema.json").read_text(encoding="utf-8")
    (root / "registry_release.schema.json").write_text(schema, encoding="utf-8")
    vendored = (root / "tools/iso4217_snapshot.json").read_bytes()
    write(root / "tools/iso4217_snapshot.meta.json", {"meta": {
        "source": "iso4217", "source_version": "1.0.0", "vendored_at": "2050-01-02",
        "review_by": "2050-03-01", "source_url": "https://example.org/iso4217.json",
        "snapshot_sha256": sha256(vendored),
    }})
    changelog(root, "[0.1.0] - unreleased")
    assert update_facts.main(["--root", str(root)]) == 0
    return root


def changelog(root: Path, heading: str) -> None:
    (root / "CHANGELOG.md").write_text(f"## {heading}\n\n- Text.\n", encoding="utf-8")


# --- CC-1: gen_registry_release.py ----------------------------------------------------------


def release(root: Path, *args: str) -> int:
    return gen_registry_release.main(["--root", str(root), *args])


def test_release_manifest_describes_the_files(tree: Path) -> None:
    assert release(tree) == 0
    assert release(tree, "--check") == 0
    data = read(tree / "registry_release.json")
    assert (data["version"], data["tag"], data["released"]) == ("0.0.0", "v0.0.0", None)
    assert data["commit"] is None and data["tag_object"] is None
    for entry in data["files"]:
        content = (tree / entry["path"]).read_bytes()
        assert (entry["bytes"], entry["sha256"]) == (len(content), sha256(content))
    assert [entry["file"] for entry in data["vendors"]] == ["tools/iso4217_snapshot.json"]
    assert data["counts"] == read(tree / "docs/facts.json")


@pytest.mark.parametrize(
    ("heading", "released"),
    [("[0.1.0] - 2050-01-02", "2050-01-02"), ("[0.1.0] - unreleased", None),
     ("[0.2.0] - 2050-01-02", None)],
)
def test_released_is_the_date_of_this_version(
    tree: Path, heading: str, released: str | None
) -> None:
    (tree / "VERSION").write_text("0.1.0\n", encoding="utf-8")
    changelog(tree, heading)
    assert release(tree) == 0
    assert read(tree / "registry_release.json")["released"] == released


def test_stale_release_manifest_exits_1(tree: Path, capsys: Capture) -> None:
    assert release(tree) == 0
    (tree / "schema.json").write_bytes((tree / "schema.json").read_bytes() + b"\n")
    assert release(tree, "--check") == 1
    assert "registry_release.json: $: is not current" in capsys.readouterr().err


def test_changed_vendored_file_exits_1(tree: Path, capsys: Capture) -> None:
    (tree / "tools/iso4217_snapshot.json").write_text("{}\n", encoding="utf-8")
    assert release(tree) == 1
    assert "which is not the one in tools/iso4217_snapshot.meta.json" in capsys.readouterr().err
    assert not (tree / "registry_release.json").exists()


def test_manifest_that_breaks_its_schema_exits_1(tree: Path) -> None:
    (tree / "VERSION").write_text("one\n", encoding="utf-8")
    assert release(tree) == 1


@pytest.mark.parametrize(
    "name", ["schema.json", "settlement_calendar.json", "VERSION", "CHANGELOG.md",
             "docs/facts.json", "registry_release.schema.json",
             "tools/iso4217_snapshot.meta.json"],
)
def test_release_manifest_cannot_run(tree: Path, name: str) -> None:
    (tree / name).unlink()
    assert release(tree) == 2


def test_release_manifest_check_needs_the_file(tree: Path) -> None:
    assert release(tree, "--check") == 2


# --- CC-3: tools/sentinel_gates.json --------------------------------------------------------

GATES: list[dict[str, Any]] = read(ROOT / "tools/sentinel_gates.json")["gates"]


def test_gates_follow_the_vendored_schema() -> None:
    schema = read(ROOT / "tools/sentinel_gates.schema.json")
    jsonschema.Draft202012Validator.check_schema(schema)
    jsonschema.Draft202012Validator(schema).validate({"gates": GATES})
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.Draft202012Validator(schema).validate({"gates": [{**GATES[0], "argv": ["sh"]}]})


def test_gates_are_the_steps_of_make_gate() -> None:
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    recipe = re.search(r"^gate:\n((?:\t.+\n)+)", makefile, flags=re.MULTILINE)
    assert recipe is not None
    steps = [line.strip().replace("$(PYTHON)", "python3") for line in recipe[1].splitlines()]
    assert [" ".join(gate["argv"]) for gate in GATES] == steps
    assert len({gate["id"] for gate in GATES}) == len(GATES)


def test_only_the_pinned_tags_need_the_network() -> None:
    assert [gate["id"] for gate in GATES if gate["network"]] == ["vendor_snapshots"]
    assert all(gate["ok_exit_codes"] == [0] for gate in GATES)


# --- CC-4: gen_sentinel_sources.py ----------------------------------------------------------


def sources(root: Path, *args: str) -> int:
    return gen_sentinel_sources.main(["--root", str(root), *args])


def test_sources_come_from_metas_and_calendars(tree: Path) -> None:
    assert sources(tree) == 0
    assert sources(tree, "--check") == 0
    data = read(tree / "tools/sentinel_sources.json")["sources"]
    by_url = {entry["url"]: entry for entry in data}
    assert len(by_url) == len(data) == len({entry["id"] for entry in data})
    assert by_url["https://example.org/iso4217.json"] == {
        "id": "iso4217", "kind": "registry", "url": "https://example.org/iso4217.json",
        "used_by": ["tools/iso4217_snapshot.json"],
    }
    assert by_url["https://example.org/list"]["kind"] == "authority"
    assert by_url["https://example.org/list"]["used_by"] == [COMPLETE, MINIMAL]
    cited = set(re.findall(r'"source_url": "([^"]+)"', (tree / COMPLETE).read_text("utf-8")))
    assert cited <= set(by_url)


def test_stale_sources_exit_1(tree: Path) -> None:
    assert sources(tree) == 0
    (tree / COMPLETE).unlink()
    assert sources(tree, "--check") == 1


def test_sources_cannot_run(tree: Path) -> None:
    assert sources(tree, "--check") == 2
    (tree / MINIMAL).write_text("{", encoding="utf-8")
    assert sources(tree) == 2


def test_kinds_of_the_repository_sources() -> None:
    data = read(ROOT / "tools/sentinel_sources.json")["sources"]
    kinds = {entry["id"]: entry["kind"] for entry in data if entry["kind"] != "authority"}
    assert kinds == {
        "fpml": "coding_scheme", "iso10383": "registry", "iso3166": "registry",
        "iso4217": "registry", "qlf-sentinel": "contract",
    }


# --- CC-5: tools/consumers.json -------------------------------------------------------------


def consumer_problems(data: Any) -> list[str]:
    """The shape qlf-sentinel detects."""
    problems = []
    for index, entry in enumerate(data["consumers"]):
        if not all(isinstance(entry.get(k), str) for k in ("name", "repo", "snapshot_path")):
            problems.append(f"consumers[{index}]: name, repo and snapshot_path must be strings")
        fields = entry.get("fields_read")
        if not isinstance(fields, list) or not all(isinstance(f, str) for f in fields):
            problems.append(f"consumers[{index}]: fields_read must be a list of strings")
    return problems


def test_consumers_have_the_shape_of_the_contract() -> None:
    assert consumer_problems(read(ROOT / "tools/consumers.json")) == []
    good = {"name": "A", "repo": "a/b", "snapshot_path": "c.json", "fields_read": ["d"]}
    assert consumer_problems({"consumers": [good]}) == []
    assert len(consumer_problems({"consumers": [{**good, "repo": None}, {"name": "A"}]})) == 3


def test_repository_files_are_current() -> None:
    assert gen_sentinel_sources.main(["--check"]) == 0
    assert gen_registry_release.main(["--check"]) == 0

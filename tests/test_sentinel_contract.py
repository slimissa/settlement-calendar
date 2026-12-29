"""qlf-sentinel's client contract: the gates, the sources and the consumers.

The release manifest, CC-1, is in test_gen_registry_release.py.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import gen_sentinel_sources
import jsonschema
import pytest
import repo_tree
from repo_tree import COMPLETE, MINIMAL, read, write

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    """The small repository, with one vendored file."""
    return repo_tree.build(tmp_path / "repo")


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


def resolves(path: str) -> bool:
    """Whether a path such as calendars[].closures[].date is in the schema of the built file."""
    schema = read(ROOT / "schema/built.schema.json")
    node = schema
    for part in path.split("."):
        node = node.get("properties", {}).get(part.removesuffix("[]"))
        if node is None:
            return False
        if part.endswith("[]"):
            node = node.get("items", {})
        if "$ref" in node:
            node = schema["definitions"][node["$ref"].rpartition("/")[2]]
    return True


def test_what_the_consumers_read_and_copy_exists_here() -> None:
    consumers = read(ROOT / "tools/consumers.json")["consumers"]
    assert [entry["repo"] for entry in consumers] == ["slimissa/fin-conventions"]
    for entry in consumers:
        assert re.fullmatch(r"[\w.-]+/[\w.-]+", entry["repo"])
        assert re.fullmatch(r"(?:[\w-]+/)*[\w-]+\.json", entry["snapshot_path"])
        assert [path for path in entry["fields_read"] if not resolves(path)] == []
        assert len(set(entry["fields_read"])) == len(entry["fields_read"]) > 0
        assert all((ROOT / path).is_file() for path in entry["also_copies"])
    assert not resolves("calendars[].closed") and not resolves("calendars.closures[].date")


def test_repository_files_are_current() -> None:
    assert gen_sentinel_sources.main(["--check"]) == 0

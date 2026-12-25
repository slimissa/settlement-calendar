"""tools/gen_registry_release.py (contract CC-1), on invented repositories and releases."""

from __future__ import annotations

import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import gen_registry_release
import jsonschema
import pytest
import repo_tree
import update_facts
from common import Report, sha256
from gen_registry_release import FILES, OUTPUT, SCHEMA
from repo_tree import git, read, write

ROOT = Path(__file__).resolve().parent.parent
KEYS = ["registry", "version", "schema_version", "released", "tag", "files", "counts", "vendors"]
Capture = pytest.CaptureFixture[str]


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    """The small repository at version 1.2.3, with one vendored file."""
    root = repo_tree.build(tmp_path / "repo")
    for name in FILES:
        if not (root / name).exists():
            (root / name).parent.mkdir(exist_ok=True)
            shutil.copy(ROOT / name, root / name)
    vendored = (root / "tools/iso4217_snapshot.json").read_bytes()
    write(root / "tools/iso4217_snapshot.meta.json", {"meta": {
        "source": "iso4217", "source_version": "1.0.0", "vendored_at": "2050-01-02",
        "review_by": "2050-03-01", "snapshot_sha256": sha256(vendored),
    }})
    assert update_facts.main(["--root", str(root)]) == 0
    version(root, "1.2.3")
    git(root, "init", "--quiet", "--initial-branch=main")
    git(root, "config", "user.name", "Test")
    git(root, "config", "user.email", "test@example.org")
    return root


def version(root: Path, number: str, state: str = "2050-01-02") -> None:
    (root / "VERSION").write_text(f"{number}\n", encoding="utf-8")
    (root / "CHANGELOG.md").write_text(f"## [{number}] - {state}\n\n- Text.\n", encoding="utf-8")


def run(root: Path, *args: str) -> int:
    return gen_registry_release.main(["--root", str(root), *args])


def errors(capsys: Capture) -> list[str]:
    return capsys.readouterr().err.splitlines()


def tag(root: Path, name: str) -> None:
    git(root, "add", "--all")
    git(root, "commit", "--quiet", "--allow-empty", "-m", name)
    git(root, "tag", "--annotate", name, "-m", name)


# --- from the working tree ------------------------------------------------------------------


def test_manifest_describes_the_files(tree: Path) -> None:
    assert run(tree) == 0
    assert run(tree, "--check") == 0
    data = read(tree / OUTPUT)
    assert sorted(data) == sorted(KEYS)
    assert (data["version"], data["tag"], data["released"]) == ("1.2.3", "v1.2.3", "2050-01-02")
    assert [entry["path"] for entry in data["files"]] == sorted(FILES)
    for entry in data["files"]:
        content = (tree / entry["path"]).read_bytes()
        assert (entry["bytes"], entry["sha256"]) == (len(content), sha256(content))
        assert entry.get("layer") == FILES[entry["path"]]
        assert ("layer" in entry) == (FILES[entry["path"]] is not None)
    assert [entry["file"] for entry in data["vendors"]] == ["tools/iso4217_snapshot.json"]
    assert data["counts"] == read(tree / "docs/facts.json")


def test_manifest_of_this_repository_follows_the_schema() -> None:
    report = Report("test")
    release = gen_registry_release.build_release(ROOT, report)
    assert report.problems == []
    assert sorted(release) == sorted(KEYS)
    layered = {entry["path"] for entry in release["files"] if "layer" in entry}
    assert layered == {"schema.json", "settlement_calendar.json"}


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d.update(commit=None),
        lambda d: d.update(tag_object=None),
        lambda d: d.update(distribution="source-only"),
        lambda d: d.update(released=None),
        lambda d: d.update(released="2050-02-30"),
        lambda d: d.update(registry="other"),
        lambda d: d.pop("tag"),
        lambda d: d["files"][0].update(layer=4),
        lambda d: d["files"][0].pop("bytes"),
    ],
    ids=["commit", "tag_object", "distribution", "null date", "bad date", "registry", "no tag",
         "layer", "no size"],
)
def test_schema_refuses(tree: Path, change: Callable[[Any], object]) -> None:
    assert run(tree) == 0
    data = read(tree / OUTPUT)
    validator = jsonschema.Draft7Validator(
        read(ROOT / SCHEMA), format_checker=jsonschema.Draft7Validator.FORMAT_CHECKER
    )
    assert validator.is_valid(data)
    change(data)
    assert not validator.is_valid(data)


@pytest.mark.parametrize(("number", "state"), [("1.2.3", "unreleased"), ("1.2.4", "2050-01-02")])
def test_a_version_without_a_date_is_not_written(
    tree: Path, capsys: Capture, number: str, state: str
) -> None:
    version(tree, number, state)
    (tree / "VERSION").write_text("1.2.3\n", encoding="utf-8")
    assert run(tree) == 1
    assert errors(capsys) == [
        "CHANGELOG.md: $: has no dated section for 1.2.3, the one in VERSION"
    ]
    assert not (tree / OUTPUT).exists()


def test_stale_manifest_exits_1(tree: Path, capsys: Capture) -> None:
    assert run(tree) == 0
    (tree / "NOTICE").write_text("changed\n", encoding="utf-8")
    assert run(tree, "--check") == 1
    assert f"{OUTPUT}: $: is not the manifest of this tree" in errors(capsys)[0]


def test_changed_vendored_file_exits_1(tree: Path, capsys: Capture) -> None:
    (tree / "tools/iso4217_snapshot.json").write_text("{}\n", encoding="utf-8")
    assert run(tree) == 1
    assert "which is not the one in tools/iso4217_snapshot.meta.json" in errors(capsys)[0]
    assert not (tree / OUTPUT).exists()


def test_manifest_that_breaks_its_schema_exits_1(tree: Path) -> None:
    facts = read(tree / "docs/facts.json")
    write(tree / "docs/facts.json", {**facts, "calendars": -1})
    assert run(tree) == 1


@pytest.mark.parametrize("name", [*FILES, "CHANGELOG.md", "docs/facts.json",
                                  "tools/iso4217_snapshot.meta.json"])
def test_missing_file_cannot_run(tree: Path, name: str) -> None:
    (tree / name).unlink()
    assert run(tree) == 2


def test_check_needs_the_manifest(tree: Path) -> None:
    assert run(tree, "--check") == 2


# --- from a tag -----------------------------------------------------------------------------


def release(root: Path, number: str, change: Callable[[Any], object] = lambda data: None) -> None:
    """Commit and tag a release whose manifest was changed by hand."""
    version(root, number)
    assert run(root) == 0
    data = read(root / OUTPUT)
    change(data)
    write(root / OUTPUT, data)
    tag(root, f"v{number}")


def test_newest_tag_is_the_highest_version(tree: Path, capsys: Capture) -> None:
    release(tree, "1.10.0")
    release(tree, "1.9.1", lambda d: d["files"][0].update(bytes=1))  # Made later, and wrong.
    for other in ("wrappers/go/v9.0.0", "v9.0.0-rc1", "v9.0"):
        git(tree, "tag", other)
    capsys.readouterr()
    assert run(tree, "--check-newest-tag") == 0
    assert f"OK (v1.10.0, {len(FILES)} files read from the tag)" in capsys.readouterr().out
    assert run(tree, "--check-tag", "v1.9.1") == 1


def test_the_working_tree_is_not_read(tree: Path) -> None:
    release(tree, "1.2.3")
    for name in (OUTPUT, SCHEMA, "schema.json"):
        (tree / name).unlink()
    (tree / "NOTICE").write_text("changed\n", encoding="utf-8")
    assert run(tree, "--check-newest-tag") == 0


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda d: d["files"][0].update(bytes=1), "bytes, not 1"),
        (lambda d: d["files"][0].update(sha256="0" * 64), f"not {'0' * 64}"),
        (lambda d: d["files"][0].update(path="gone.txt"),
         "v1.2.3: gone.txt: is listed but not in the release"),
        (lambda d: d.update(tag="v1.0.0"),
         f"v1.2.3: {OUTPUT}: describes version 1.2.3 and tag v1.0.0"),
        (lambda d: d.update(version="1.0.0"),
         f"v1.2.3: {OUTPUT}: describes version 1.0.0 and tag v1.2.3"),
        (lambda d: d.pop("files"), "'files' is a required property"),
    ],
    ids=["size", "hash", "missing file", "tag", "version", "schema"],
)
def test_release_that_differs_from_its_manifest(
    tree: Path, capsys: Capture, change: Callable[[Any], object], message: str
) -> None:
    release(tree, "1.0.0")
    release(tree, "1.2.3", change)
    capsys.readouterr()
    assert run(tree, "--check-newest-tag") == 1
    lines = errors(capsys)
    assert len(lines) == 1 and message in lines[0]
    assert run(tree, "--check-tag", "v1.0.0") == 0


def test_an_older_format_is_checked_by_the_schema_of_its_tag(tree: Path) -> None:
    """v0.1.0 has a manifest with commit, tag_object and distribution."""
    old = {"commit": None, "tag_object": None, "distribution": "source-only"}
    schema = read(tree / SCHEMA)
    write(tree / SCHEMA, {
        **schema, "required": [*schema["required"], *old],
        "properties": {**schema["properties"], **dict.fromkeys(old, {})},
    })
    version(tree, "0.1.0")
    release_data = gen_registry_release.build_release(tree, Report("test"))
    write(tree / OUTPUT, {**release_data, **old})
    tag(tree, "v0.1.0")
    write(tree / SCHEMA, schema)
    release(tree, "0.2.0")
    assert run(tree, "--check-tag", "v0.1.0") == 0
    assert run(tree, "--check-newest-tag") == 0


@pytest.mark.parametrize("name", [OUTPUT, SCHEMA])
def test_release_without_a_manifest(tree: Path, capsys: Capture, name: str) -> None:
    assert run(tree) == 0
    (tree / name).unlink()
    tag(tree, "v1.2.3")
    assert run(tree, "--check-newest-tag") == 1
    assert errors(capsys) == [f"v1.2.3: {name}: is not in the release"]


def test_no_release_yet(tree: Path, capsys: Capture) -> None:
    assert run(tree, "--check-newest-tag") == 0
    assert "no vX.Y.Z tag exists" in capsys.readouterr().out


def test_unknown_tag_and_shallow_clone_cannot_run(tree: Path, tmp_path: Path) -> None:
    release(tree, "1.2.3")
    assert run(tree, "--check-tag", "v9.9.9") == 2
    git(tree, "commit", "--quiet", "--allow-empty", "-m", "Later")
    clone = tmp_path / "shallow"
    git(tmp_path, "clone", "--quiet", "--depth=1", tree.as_uri(), str(clone))
    assert run(clone, "--check-newest-tag") == 2


@pytest.mark.parametrize(
    "args", [["--check-tag", "1.2.3"], ["--check-tag", "v1.2.3-rc1"], ["--check-tag"],
             ["--check", "--check-newest-tag"]],
)
def test_bad_arguments_exit_2(tree: Path, args: list[str]) -> None:
    with pytest.raises(SystemExit) as caught:
        run(tree, *args)
    assert caught.value.code == 2

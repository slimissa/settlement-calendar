"""tools/check_version_consistency.py."""

from __future__ import annotations

from pathlib import Path

import pytest
from check_version_consistency import main
from common import BLOCK_END, BLOCK_START
from repo_tree import write

Capture = pytest.CaptureFixture[str]


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    """A repository on its second release."""
    texts = {
        "VERSION": "0.2.0\n",
        "README.md": f"{BLOCK_START}\n\n| Newest release | 0.2.0 |\n\n{BLOCK_END}\n",
        "CHANGELOG.md": "## [Unreleased]\n\n## [0.2.0] - 2050-02-01\n\n- B.\n\n"
                        "## [0.1.0] - 2050-01-02\n\n- A.\n",
    }
    for name, text in texts.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    write(tmp_path / "settlement_calendar.json", {"meta": {"version": "0.2.0"}})
    release = {"version": "0.2.0", "tag": "v0.2.0", "released": "2050-02-01"}
    write(tmp_path / "registry_release.json", release)
    return tmp_path


def edit(root: Path, name: str, old: str, new: str) -> None:
    text = (root / name).read_text(encoding="utf-8")
    assert old in text
    (root / name).write_text(text.replace(old, new, 1), encoding="utf-8")


def run(root: Path) -> int:
    return main(["--root", str(root)])


def test_released_version_passes(tree: Path) -> None:
    assert run(tree) == 0


def test_changes_may_wait(tree: Path) -> None:
    edit(tree, "CHANGELOG.md", "## [Unreleased]\n", "## [Unreleased]\n\n- C.\n")
    assert run(tree) == 0


def nothing_released(tree: Path, changelog: str) -> None:
    for name in ("VERSION", "README.md", "settlement_calendar.json"):
        edit(tree, name, "0.2.0", "0.0.0")
    release = {"version": "0.0.0", "tag": "v0.0.0", "released": None}
    write(tree / "registry_release.json", release)
    (tree / "CHANGELOG.md").write_text(changelog, encoding="utf-8")


def test_before_the_first_release(tree: Path) -> None:
    nothing_released(tree, "## [Unreleased]\n\n- A.\n")
    assert run(tree) == 0
    released = "## [Unreleased]\n\n## [0.1.0] - 2050-01-02\n\n- A.\n"
    (tree / "CHANGELOG.md").write_text(released, encoding="utf-8")
    assert run(tree) == 1


@pytest.mark.parametrize(
    ("name", "old", "new", "message"),
    [
        ("settlement_calendar.json", "0.2.0", "0.1.0", "$.meta.version: is 0.1.0, not 0.2.0"),
        ("registry_release.json", '"version": "0.2.0"', '"version": "0.1.0"',
         "$.version: is 0.1.0, not 0.2.0"),
        ("registry_release.json", "v0.2.0", "v0.1.0", "$.tag: is v0.1.0, not v0.2.0"),
        ("registry_release.json", "2050-02-01", "2050-02-02",
         "$.released: is 2050-02-02, not 2050-02-01"),
        ("README.md", "0.2.0", "0.1.0", "Newest release: is 0.1.0, not 0.2.0"),
        ("README.md", "| Newest release | 0.2.0 |", "", "Newest release: is None, not 0.2.0"),
        ("CHANGELOG.md", "[0.2.0]", "[0.3.0]", "its newest version is not 0.2.0"),
        ("CHANGELOG.md", "[0.2.0] - 2050-02-01", "[0.2.0] - 2050-02-02",
         "$.released: is 2050-02-01, not 2050-02-02"),
    ],
)
def test_disagreement_exits_1(
    tree: Path, capsys: Capture, name: str, old: str, new: str, message: str
) -> None:
    edit(tree, name, old, new)
    assert run(tree) == 1
    assert message in capsys.readouterr().err


def test_readme_without_its_table_exits_1(tree: Path) -> None:
    (tree / "README.md").write_text("# Nothing\n", encoding="utf-8")
    assert run(tree) == 1


@pytest.mark.parametrize(
    "name", ["VERSION", "README.md", "CHANGELOG.md", "settlement_calendar.json",
             "registry_release.json"],
)
def test_missing_file_cannot_run(tree: Path, name: str) -> None:
    (tree / name).unlink()
    assert run(tree) == 2


def test_unusable_files_cannot_run(tree: Path) -> None:
    write(tree / "settlement_calendar.json", {})
    assert run(tree) == 2
    (tree / "VERSION").write_text("two\n", encoding="utf-8")
    assert run(tree) == 2


def test_repository_agrees() -> None:
    assert main([]) == 0

"""tools/sync_wrappers.py, on an invented repository."""

from __future__ import annotations

from pathlib import Path

import pytest
from sync_wrappers import COPIES, main

ORIGINALS = [original for original, _ in COPIES]


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    for name in ORIGINALS:
        (tmp_path / name).write_bytes(f"{name}\n".encode())
    assert run(tmp_path) == 0
    return tmp_path


def run(root: Path, *args: str) -> int:
    return main(["--root", str(root), *args])


def test_copies_are_the_same_bytes(tree: Path) -> None:
    assert run(tree, "--check") == 0
    for original, copy in COPIES:
        assert (tree / copy).read_bytes() == (tree / original).read_bytes()


@pytest.mark.parametrize("original", ORIGINALS)
def test_a_copy_that_is_wrong_exits_1(
    tree: Path, capsys: pytest.CaptureFixture[str], original: str
) -> None:
    copy = dict(COPIES)[original]
    capsys.readouterr()
    (tree / copy).write_text("old\n")
    assert run(tree, "--check") == 1
    assert capsys.readouterr().err.startswith(f"{copy}: $: differs from {original}; run python3")
    assert (tree / copy).read_text() == "old\n", "--check must not write"
    (tree / copy).unlink()
    assert run(tree, "--check") == 1
    assert capsys.readouterr().err.startswith(f"{copy}: $: is missing; run python3")
    assert run(tree) == run(tree, "--check") == 0


def test_a_new_version_makes_the_copy_old(tree: Path) -> None:
    (tree / "VERSION").write_text("9.9.9\n")
    assert run(tree, "--check") == 1


def test_a_missing_original_cannot_run(tree: Path) -> None:
    (tree / "VERSION").unlink()
    assert run(tree, "--check") == run(tree) == 2


def test_repository_is_up_to_date() -> None:
    assert main(["--check"]) == 0

"""The package of wrappers/python: built, installed and used without a network or this repository."""

from __future__ import annotations

import doctest
import io
import re
import shutil
import subprocess
import sys
import zipfile
from contextlib import redirect_stdout
from pathlib import Path

import pytest
import settlement_calendar

ROOT = Path(__file__).resolve().parent.parent
WRAPPER = ROOT / "wrappers/python"
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
PIP = [sys.executable, "-m", "pip", "--disable-pip-version-check", "--quiet"]

QUESTION = """
import sys
sys.path.insert(0, sys.argv[1])
import importlib.metadata
import settlement_calendar as sc
registry = sc.load()
answer = registry.is_business_day(["EUTA", "NYFD"], "2027-03-26")
print(sc.__file__)
print(importlib.metadata.version("settlement-calendar-registry"), registry.version)
print(answer.open, answer.evidence, [member.open for member in answer.members])
"""


def pip(*arguments: str, folder: Path) -> None:
    done = subprocess.run([*PIP, *arguments], cwd=folder, capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stdout + done.stderr


@pytest.fixture(scope="module")
def wheel(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Built from a copy, because the build writes into its folder."""
    base = tmp_path_factory.mktemp("package")
    shutil.copytree(WRAPPER, base / "source", ignore=shutil.ignore_patterns("__pycache__"))
    pip("wheel", "--no-build-isolation", "--no-deps", "--no-index", "--wheel-dir", "dist", "./source",
        folder=base)
    (made,) = (base / "dist").iterdir()
    return made


def test_the_wheel_holds_the_package_and_its_data(wheel: Path) -> None:
    assert wheel.name == f"settlement_calendar_registry-{VERSION}-py3-none-any.whl"
    with zipfile.ZipFile(wheel) as content:
        names = set(content.namelist())
        assert {name for name in names if not name.startswith("settlement_calendar_registry-")} == {
            f"settlement_calendar/{name}" for name in (
                "__init__.py", "_answers.py", "_errors.py", "_registry.py", "py.typed",
                "data/VERSION", "data/settlement_calendar.json")}
        info = f"settlement_calendar_registry-{VERSION}.dist-info"
        assert {f"{info}/licenses/LICENSE", f"{info}/licenses/NOTICE"} <= names
        metadata = content.read(f"{info}/METADATA").decode("utf-8")
        data = content.read("settlement_calendar/data/settlement_calendar.json")
    assert data == (ROOT / "settlement_calendar.json").read_bytes()
    assert "\nRequires-Python: >=3.12\n" in metadata and "\nRequires-Dist:" not in metadata
    assert "\nAuthor: Le P'tit\n" in metadata and "\nLicense-Expression: Apache-2.0\n" in metadata


def test_the_installed_package_answers_alone(wheel: Path, tmp_path: Path) -> None:
    pip("install", "--no-index", "--no-deps", "--target", "installed", str(wheel), folder=tmp_path)
    done = subprocess.run(
        [sys.executable, "-I", "-c", QUESTION, str(tmp_path / "installed")],
        cwd=tmp_path, capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr
    file, versions, answer = done.stdout.splitlines()
    assert Path(file).is_relative_to(tmp_path) and not Path(file).is_relative_to(ROOT)
    assert versions == f"{VERSION} {VERSION}"
    assert answer == "False published [False, True]"


def test_the_build_leaves_nothing_in_the_repository(wheel: Path) -> None:
    left = [path for pattern in ("build", "dist", "*.egg-info") for path in WRAPPER.rglob(pattern)]
    assert left == []


def test_the_package_imports_the_standard_library_only() -> None:
    found = set()
    for path in (WRAPPER / "settlement_calendar").glob("*.py"):
        text = path.read_text(encoding="utf-8")
        found |= set(re.findall(r"^\s*(?:from|import) (\w+)", text, flags=re.MULTILINE))
        assert not re.search(r"\b(?:today|now|urlopen|environ)\b", text), path.name
    assert found - {"settlement_calendar"} <= sys.stdlib_module_names


def test_the_page_of_the_package_says_what_happens() -> None:
    result = doctest.testfile(str(WRAPPER / "README.md"), module_relative=False)
    assert result.failed == 0 and result.attempted >= 10


def test_the_example_of_the_readme_runs() -> None:
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    (example,) = re.findall(r"```python\n(.+?)```", text, flags=re.DOTALL)
    said = io.StringIO()
    with redirect_stdout(said):
        exec(compile(example, "README.md", "exec"), {})
    assert said.getvalue() == "closed, as published\n"


def test_the_page_names_every_error_and_call() -> None:
    text = (WRAPPER / "README.md").read_text(encoding="utf-8")
    for name in settlement_calendar.__all__:
        if name not in {"Cause", "MemberAnswer", "Source"}:
            assert f"`{name}" in text or f".{name}" in text, name
    for name in vars(settlement_calendar.Registry):
        if not name.startswith("_"):
            assert f"registry.{name}" in text, name

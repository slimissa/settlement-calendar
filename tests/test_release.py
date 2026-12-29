"""scripts/release.sh, against a temporary clone, a temporary bare origin and a fake gh.

The clone holds the real scripts, tools and generators, with its own changelog and a short gate
list, so that these tests never run the whole gate inside itself. Nothing uses the network.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from importlib import metadata
from pathlib import Path

import pytest
import repo_tree

ROOT = Path(__file__).resolve().parent.parent
AUTHOR = "Le P'tit"
VERSION = "1.2.3"
BODY = "First line of the release.\n\n- A point with `code`.\n#5 starts like a git comment.\n\nLast."
COPIED = ("README.md", "CONTRIBUTING.md", "scripts", "tools", "calendars", "docs", "schema.json", "schema", "wrappers",
          "tests/fixtures/queries",
          "registry_release.schema.json",
          "settlement_calendar.json", "LICENSE", "NOTICE", ".gitignore", ".gitattributes")
COMMANDS = ("bash", "cat", "cmp", "date", "dirname", "env", "git", "grep", "mkdir", "mktemp",
            "sed", "sh")

FAKE_GATE = """import os, sys
print("fake gate")
sys.exit(int(os.environ.get("FAKE_GATE_EXIT", "0")))
"""
# Answers "auth status" and "run list". FAKE_CI is a list of answers, one per call; the last one
# repeats. Each call is recorded.
FAKE_GH = """import json, os, pathlib, subprocess, sys
log = pathlib.Path(os.environ["FAKE_LOG"])
with log.open("a") as file:
    file.write(" ".join(sys.argv[1:]) + "\\n")
if sys.argv[1:3] == ["auth", "status"]:
    sys.exit(int(os.environ.get("FAKE_AUTH_EXIT", "0")))
calls = sum(line.startswith("run list") for line in log.read_text().splitlines())
answers = os.environ.get("FAKE_CI", "green").split(",")
answer = answers[min(calls, len(answers)) - 1]
if answer == "error":
    sys.exit(1)
head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
run = {"databaseId": 4242, "headSha": head, "event": "push", "workflowName": "validate", "status": "completed",
       "conclusion": "success"}
if answer == "red":
    run["conclusion"] = "failure"
if answer == "running":
    run.update(status="in_progress", conclusion="")
if answer == "other":
    run["headSha"] = "0" * 40
print(json.dumps([] if answer == "none" else [run]))
"""


@dataclass
class Clone:
    root: Path
    origin: Path
    bin: Path
    environment: dict[str, str] = field(default_factory=dict)

    @property
    def temporary(self) -> Path:
        """Where the script makes its temporary folders. Empty when it cleaned up."""
        return self.root.parent / "temporary"

    def git(self, *args: str) -> str:
        return repo_tree.git(self.root, *args).strip()

    def release(self, version: str = VERSION, **extra: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["bash", "scripts/release.sh", version],
            cwd=self.root, env={**self.environment, **extra}, capture_output=True, text=True,
            check=False, timeout=120,
        )

    def commit(self, text: str, push: bool = True) -> None:
        self.git("add", "--all")
        self.git("commit", "--quiet", "--allow-empty", "-m", text)
        if push:
            self.git("push", "--quiet", "origin", "main")

    def edit(self, name: str, old: str, new: str) -> None:
        text = (self.root / name).read_text(encoding="utf-8")
        assert old in text
        (self.root / name).write_text(text.replace(old, new), encoding="utf-8")

    def state(self) -> tuple[str, str, str, str]:
        """Everything a refused release must leave alone."""
        return (
            self.git("rev-parse", "HEAD"),
            self.git("status", "--porcelain"),
            self.git("tag", "--list"),
            repo_tree.git(self.origin, "for-each-ref"),
        )


def script(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")
    path.chmod(0o755)


@pytest.fixture(scope="module")
def template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """An origin and a clone of it, made once and copied for each test."""
    base = tmp_path_factory.mktemp("release")
    origin, root = base / "origin.git", base / "clone"
    base.joinpath("bin").mkdir()
    root.mkdir()
    for name in COPIED:
        source = ROOT / name
        if source.is_dir():
            shutil.copytree(source, root / name, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copy(source, root / name)
    # The pins of the interpreter that runs the tests: its own versions are not what is tested.
    pin = f"jsonschema=={metadata.version('jsonschema')}\n"
    for name in ("requirements.txt", "requirements-dev.txt", "constraints.txt"):
        (root / name).write_text(pin, encoding="utf-8")
    (root / "VERSION").write_text("0.0.0\n", encoding="utf-8")
    (root / "CHANGELOG.md").write_text(
        f"# Changelog\n\n## [Unreleased]\n\n{BODY}\n", encoding="utf-8"
    )
    (root / "fake_gate.py").write_text(FAKE_GATE, encoding="utf-8")
    repo_tree.write(root / "tools/release_claims.json", {VERSION: [{"file": "schema.json"}]})
    commands = [["tools/build.py", "--check"], ["tools/update_facts.py", "--check"],
                ["tools/check_doc_facts.py"], ["tools/sync_wrappers.py", "--check"], ["tools/check_version_consistency.py"],
                ["fake_gate.py"]]
    repo_tree.write(root / "tools/sentinel_gates.json", {"gates": [
        {"id": f"gate{index}", "argv": ["python3", *argv], "network": False, "timeout_s": 60,
         "ok_exit_codes": [0]}
        for index, argv in enumerate(commands)
    ]})
    # Nothing is released yet, so there is no manifest to generate.
    repo_tree.write(root / "registry_release.json",
                    {"version": "0.0.0", "tag": "v0.0.0", "released": None})
    for tool in ("build", "sync_wrappers", "update_facts", "gen_sentinel_sources"):
        subprocess.run([sys.executable, f"tools/{tool}.py"], cwd=root, check=True,
                       capture_output=True)
    repo_tree.git(base, "init", "--quiet", "--bare", "--initial-branch=main", str(origin))
    repo_tree.git(root, "init", "--quiet", "--initial-branch=main")
    repo_tree.git(root, "config", "user.name", AUTHOR)
    repo_tree.git(root, "config", "user.email", "test@example.org")
    repo_tree.git(root, "remote", "add", "origin", str(origin))
    repo_tree.git(root, "add", "--all")
    repo_tree.git(root, "commit", "--quiet", "-m", "Start")
    repo_tree.git(root, "push", "--quiet", "origin", "main")
    for name in COMMANDS:
        found = shutil.which(name)
        assert found is not None, name
        (base / "bin" / name).symlink_to(found)
    # A wrapper, not a link: a link would lose the virtual environment of this interpreter.
    script(base / "bin/python3", f'#!/bin/sh\nexec "{sys.executable}" "$@"\n')
    # A machine can have its own rm before the usual one, which then needs the whole PATH.
    script(base / "bin/rm", f'#!/bin/sh\nPATH="{os.environ["PATH"]}" exec rm "$@"\n')
    script(base / "bin/gh", f'#!/bin/sh\nexec "{sys.executable}" "$(dirname "$0")/fake_gh.py" "$@"\n')
    (base / "bin/fake_gh.py").write_text(FAKE_GH, encoding="utf-8")
    script(base / "bin/sleep", '#!/bin/sh\necho "sleep $1" >> "$FAKE_LOG"\n')
    return base


@pytest.fixture
def clone(template: Path, tmp_path: Path) -> Clone:
    base = tmp_path / "work"
    shutil.copytree(template, base, symlinks=True)
    made = Clone(base / "clone", base / "origin.git", base / "bin")
    made.git("remote", "set-url", "origin", str(made.origin))
    made.temporary.mkdir()
    made.environment = {
        "TMPDIR": str(made.temporary),
        "PATH": str(made.bin), "HOME": str(base), "GIT_CONFIG_NOSYSTEM": "1", "LC_ALL": "C.UTF-8",
        "FAKE_LOG": str(base / "log"), "PYTHONDONTWRITEBYTECODE": "1",
    }
    return made


def log(clone: Clone) -> list[str]:
    path = Path(clone.environment["FAKE_LOG"])
    return path.read_text(encoding="utf-8").splitlines() if path.exists() else []


# --- preconditions --------------------------------------------------------------------------


def other_clone_pushes(clone: Clone) -> None:
    other = clone.root.parent / "other"
    repo_tree.git(clone.root, "clone", "--quiet", str(clone.origin), str(other))
    repo_tree.git(other, "config", "user.name", "Someone")
    repo_tree.git(other, "config", "user.email", "someone@example.org")
    repo_tree.git(other, "commit", "--quiet", "--allow-empty", "-m", "Later")
    repo_tree.git(other, "push", "--quiet", "origin", "main")


def tag_on_origin_only(clone: Clone) -> None:
    clone.git("tag", f"v{VERSION}")
    clone.git("push", "--quiet", "origin", f"v{VERSION}")
    clone.git("tag", "--delete", f"v{VERSION}")


def change(name: str, old: str, new: str) -> Callable[[Clone], None]:
    def act(clone: Clone) -> None:
        clone.edit(name, old, new)
        clone.commit("Change")

    return act


PRECONDITIONS: list[tuple[str, Callable[[Clone], object], str]] = [
    ("pinned modules", change("constraints.txt", "jsonschema==", "jsonschema==0."),
     "python3 has not the modules"),
    ("author", lambda c: c.git("config", "user.name", "Someone Else"),
     "git user.name must be Le P'tit"),
    ("email", lambda c: c.git("config", "--unset", "user.email"), "git user.email is not set"),
    ("author in the environment", lambda c: c.environment.update(GIT_AUTHOR_NAME="Someone"),
     "GIT_AUTHOR_NAME or GIT_COMMITTER_NAME is set"),
    ("branch", lambda c: c.git("switch", "--quiet", "--create", "topic"),
     "the branch is topic, not main"),
    ("changed file", lambda c: c.edit("README.md", "# settlement", "# changed"),
     "the working tree is not clean"),
    ("untracked file", lambda c: (c.root / "new.txt").write_text("new"),
     "the working tree is not clean"),
    ("ahead of origin", lambda c: c.commit("Local", push=False), "HEAD is not origin/main"),
    ("behind origin", other_clone_pushes, "HEAD is not origin/main"),
    ("no origin", lambda c: shutil.rmtree(c.origin), "cannot fetch origin/main"),
    ("tag here", lambda c: c.git("tag", f"v{VERSION}"), f"the tag v{VERSION} exists here"),
    ("tag on origin", tag_on_origin_only, f"the tag v{VERSION} exists on origin"),
    ("same version", change("VERSION", "0.0.0", VERSION),
     f"VERSION is {VERSION}, and {VERSION} is not above it"),
    ("lower version", change("VERSION", "0.0.0", "1.10.0"),
     f"VERSION is 1.10.0, and {VERSION} is not above it"),
    ("section exists", change("CHANGELOG.md", BODY, f"{BODY}\n\n## [{VERSION}] - 2050-01-02\n"),
     f"CHANGELOG.md already has a section for {VERSION}"),
    ("nothing waits", change("CHANGELOG.md", BODY, "### Added"),
     "CHANGELOG.md: [Unreleased] is empty"),
    *((f"placeholder {word}", change("CHANGELOG.md", "Last.", f"{word}: last."),
       f"CHANGELOG.md: [Unreleased] holds {word}") for word in ("TODO", "TBD", "XXX")),
    ("no claim", change("tools/release_claims.json", VERSION, "1.2.4"),
     f"tools/release_claims.json has no claim for {VERSION}"),
    ("gh missing", lambda c: (c.bin / "gh").unlink(), "the gh command is missing"),
    ("gh logged out", lambda c: c.environment.update(FAKE_AUTH_EXIT="1"), "gh is not logged in"),
]


@pytest.mark.parametrize(("act", "message"), [p[1:] for p in PRECONDITIONS],
                         ids=[p[0] for p in PRECONDITIONS])
@pytest.mark.parametrize("dry", ["", "1"], ids=["release", "dry run"])
def test_refuses_on_a_precondition(
    clone: Clone, act: Callable[[Clone], object], message: str, dry: str
) -> None:
    act(clone)
    if clone.origin.exists():
        before = clone.state()
    done = clone.release(DRY_RUN=dry)
    assert done.returncode == 1, done.stdout + done.stderr
    assert message in done.stderr
    assert "== 2." not in done.stdout
    if clone.origin.exists():
        assert clone.state() == before
    assert list(clone.temporary.iterdir()) == []


def test_the_unreleased_text_of_this_repository_can_be_released() -> None:
    """E2 refuses a placeholder on the day of the release. This refuses it on the day it is written."""
    steps = (ROOT / "scripts/release_steps.py").read_text(encoding="utf-8")
    pattern = re.search(r'^PLACEHOLDER = re\.compile\(r"(.+)"\)$', steps, flags=re.MULTILINE)
    assert pattern is not None and re.search(pattern[1], "a TODO")
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    unreleased = text.split("\n## [Unreleased]\n")[1].split("\n## [")[0]
    assert re.findall(pattern[1], unreleased) == []


@pytest.mark.parametrize("version", ["1.2", "v1.2.3", "1.2.3-rc1", ""])
def test_refuses_a_version_of_another_shape(clone: Clone, version: str) -> None:
    done = clone.release(version)
    assert done.returncode == 1 and "is not X.Y.Z" in done.stderr


def test_refuses_an_unclear_dry_run(clone: Clone) -> None:
    before = clone.state()
    done = clone.release(DRY_RUN="true")
    assert done.returncode == 1 and "use DRY_RUN=1" in done.stderr
    assert clone.state() == before


# --- the gate -------------------------------------------------------------------------------


@pytest.mark.parametrize(("code", "word"), [("1", "failed (exit 1)"),
                                            ("2", "could not run (exit 2)")])
def test_failing_gate_restores_the_tree(clone: Clone, code: str, word: str) -> None:
    before = clone.state()
    done = clone.release(FAKE_GATE_EXIT=code)
    assert done.returncode == 1
    assert f"python3 fake_gate.py: {word}" in done.stderr
    assert "every file is back as it was" in done.stderr
    assert clone.state() == before
    assert (clone.root / "VERSION").read_text(encoding="utf-8") == "0.0.0\n"


def test_false_release_claim_restores_the_tree(clone: Clone) -> None:
    clone.edit("tools/release_claims.json", "schema.json", "gone.json")
    clone.commit("Claim")
    before = clone.state()
    done = clone.release()
    assert done.returncode == 1
    assert f"check_release_claims.py {VERSION}: failed" in done.stderr
    assert clone.state() == before


def test_manifest_that_does_not_match_restores_the_tree(clone: Clone) -> None:
    """The gates run after the generators, so a gate that writes makes the manifest wrong."""
    clone.edit("fake_gate.py", 'print("fake gate")', 'open("NOTICE", "a").write("More.\\n")')
    clone.commit("A gate that writes")
    before = clone.state()
    done = clone.release()
    assert done.returncode == 1
    assert "gen_registry_release.py --check: failed (exit 1)" in done.stderr
    assert clone.state() == before


def test_failing_generator_restores_the_tree(clone: Clone) -> None:
    (clone.root / "calendars/ZZAA.json").write_text("{", encoding="utf-8")
    clone.commit("Bad calendar")
    before = clone.state()
    done = clone.release()
    assert done.returncode == 2, "the exit code of the generator is kept"
    assert "== 4." not in done.stdout
    assert clone.state() == before


def test_file_left_out_of_the_commit_stops_the_release(clone: Clone) -> None:
    clone.edit("fake_gate.py", 'print("fake gate")', 'open("left.txt", "w").close()')
    clone.commit("A gate that writes")
    head = clone.git("rev-parse", "HEAD")
    done = clone.release()
    assert done.returncode == 1
    assert "files are left unstaged or untracked: ?? left.txt" in done.stderr
    assert clone.git("rev-parse", "HEAD") == head
    assert clone.git("status", "--porcelain") == "?? left.txt"


# --- CI -------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("answers", "message", "polls"),
    [
        ("red", "CI is red on", 1),
        ("none,running,red", "CI is red on", 3),
        ("none", "CI is not green after 600s", 41),
        ("running", "CI is not green after 600s", 41),
        ("other", "CI is not green after 600s", 41),
        ("error", "CI is not green after 600s", 41),
    ],
)
def test_no_tag_without_green_ci(
    clone: Clone, answers: str, message: str, polls: int
) -> None:
    done = clone.release(FAKE_CI=answers)
    assert done.returncode == 1
    assert message in done.stderr and "nothing is tagged" in done.stderr
    assert clone.git("tag", "--list") == ""
    assert repo_tree.git(clone.origin, "tag", "--list") == ""
    assert clone.git("log", "-1", "--format=%s") == f"Release v{VERSION}"
    assert sum(line.startswith("run list") for line in log(clone)) == polls


def test_revert_after_red_ci_allows_the_same_release(clone: Clone) -> None:
    """The recovery that docs/RELEASE_PATTERN.md gives."""
    assert clone.release(FAKE_CI="red").returncode == 1
    before = clone.git("show", "HEAD^:CHANGELOG.md")
    clone.git("revert", "--no-edit", "HEAD")
    assert clone.git("show", "HEAD:CHANGELOG.md") == before, "the text waits again"
    clone.git("push", "--quiet", "origin", "main")
    done = clone.release()
    assert done.returncode == 0, done.stderr


# --- a whole release ------------------------------------------------------------------------


def test_full_release(clone: Clone) -> None:
    done = clone.release(FAKE_CI="none,running,green")
    assert done.returncode == 0, done.stdout + done.stderr
    tag = f"v{VERSION}"
    assert clone.git("status", "--porcelain") == ""
    assert clone.git("log", "--format=%s").splitlines() == [
        f"docs: {tag} verification", f"Release {tag}", "Start",
    ]
    assert set(clone.git("log", "--format=%an|%cn").splitlines()) == {f"{AUTHOR}|{AUTHOR}"}

    # The tag is annotated, on the release commit, with the changelog section byte for byte.
    commit = clone.git("rev-parse", "HEAD^")
    assert clone.git("cat-file", "-t", tag) == "tag"
    assert clone.git("rev-parse", f"{tag}^{{commit}}") == commit
    header, _, text = repo_tree.git(clone.root, "cat-file", "tag", tag).partition("\n\n")
    assert f"\ntagger {AUTHOR} <" in header
    assert text == f"Release {tag}\n\n{BODY}\n"

    # Origin has both commits and the tag.
    refs = repo_tree.git(clone.origin, "for-each-ref", "--format=%(refname) %(objectname)")
    assert refs.splitlines() == [
        f"refs/heads/main {clone.git('rev-parse', 'HEAD')}",
        f"refs/tags/{tag} {clone.git('rev-parse', tag)}",
    ]

    # Every version site moved.
    read = clone.root.joinpath
    assert read("VERSION").read_text("utf-8") == f"{VERSION}\n"
    assert f"\n| Newest release | {VERSION} |\n" in read("README.md").read_text("utf-8")
    heading = re.search(rf"^## \[{VERSION}\] - (\d{{4}}-\d\d-\d\d)$",
                        read("CHANGELOG.md").read_text("utf-8"), flags=re.MULTILINE)
    assert heading is not None
    assert read("CHANGELOG.md").read_text("utf-8") == (
        f"# Changelog\n\n## [Unreleased]\n\n{heading[0]}\n\n{BODY}\n"
    )
    release = json.loads(read("registry_release.json").read_bytes())
    assert (release["version"], release["released"]) == (VERSION, heading[1])
    schema = json.loads(read("registry_release.schema.json").read_bytes())
    assert sorted(release) == sorted(schema["required"])
    checked = subprocess.run([sys.executable, "tools/gen_registry_release.py", "--check-newest-tag"],
                             cwd=clone.root, capture_output=True, text=True, check=False)
    assert checked.returncode == 0, checked.stderr
    assert f"OK ({tag}, {len(release['files'])} files" in checked.stdout
    built = json.loads(read("settlement_calendar.json").read_bytes())
    assert (built["meta"]["version"], built["meta"]["updated"]) == (VERSION, heading[1])

    # The report names the commit, the tag object and every gate, and its hash is right.
    report = read(f"docs/{tag}-verification.md").read_bytes()
    lines = report.decode("utf-8")
    assert f"- Commit: `{commit}`" in lines
    assert f"- Tag object: `{clone.git('rev-parse', tag)}`" in lines
    assert lines.count(" | 0 |") == 8
    assert f"| `python3 tools/check_release_claims.py {VERSION}` | 0 |" in lines
    assert "| `python3 tools/gen_registry_release.py --check` | 0 |" in lines
    recorded = read(f"docs/{tag}-verification.md.sha256").read_text("utf-8")
    assert recorded == f"{hashlib.sha256(report).hexdigest()}  docs/{tag}-verification.md\n"

    assert [line for line in log(clone) if line.startswith("sleep")] == ["sleep 15"] * 2
    again = clone.release()
    assert again.returncode == 1 and f"the tag {tag} exists here" in again.stderr


def test_dry_run_changes_nothing(clone: Clone) -> None:
    before = clone.state()
    done = clone.release(DRY_RUN="1")
    assert done.returncode == 0, done.stdout + done.stderr
    assert clone.state() == before
    assert clone.git("status", "--porcelain") == ""
    assert list(clone.temporary.iterdir()) == []
    assert not (clone.root / ".git/release").exists()
    assert "gate: 8 of 8 passed" in done.stdout, "as many as in a release"
    assert "-- python3 tools/gen_registry_release.py --check\n" in done.stdout
    for name in ("VERSION", "CHANGELOG.md", "README.md", "registry_release.json"):
        assert re.search(rf"^ {re.escape(name)} +\| +\d+ ", done.stdout, flags=re.MULTILINE), name
    assert f"dry run: git commit --quiet -m Release\\ v{VERSION}\n" in done.stdout
    assert f"dry run: git push --quiet origin refs/tags/v{VERSION}\n" in done.stdout
    for number in range(1, 9):
        assert f"== {number}. " in done.stdout
    shown = "".join(f"  | {line}\n" for line in ["", *BODY.split("\n")])
    assert f"  | Release v{VERSION}\n{shown}" in done.stdout
    assert log(clone) == ["auth status"]


def test_dry_run_with_a_failing_gate_fails(clone: Clone) -> None:
    before = clone.state()
    done = clone.release(DRY_RUN="1", FAKE_GATE_EXIT="1")
    assert done.returncode == 1 and "the gate did not pass" in done.stderr
    assert clone.state() == before
    assert list(clone.temporary.iterdir()) == []


# Each of these passes today's gate, and breaks only the files of the next version.
BREAKS_THE_RELEASE: dict[str, tuple[Callable[[Clone], None], str]] = {
    "the manifest breaks its schema": (
        change("registry_release.schema.json", '"required": ["registry", "version",',
               '"required": ["registry", "commit", "version",'),
        "registry_release.json: $: 'commit' is a required property"),
    "a README table stays behind": (
        change("tools/update_facts.py", '["Newest release", current_version(root)]',
               '["Newest release", "0.0.0"]'),
        "check_version_consistency.py: failed (exit 1)"),
    "the release forgets a file": (
        change("scripts/release.sh", "  README.md\n", ""),
        "files are left unstaged or untracked:  M README.md"),
}


@pytest.mark.parametrize(("act", "message"), BREAKS_THE_RELEASE.values(), ids=BREAKS_THE_RELEASE)
def test_dry_run_finds_what_only_a_release_would_break(
    clone: Clone, act: Callable[[Clone], None], message: str
) -> None:
    act(clone)
    for tool in ("build.py --check", "update_facts.py --check", "check_version_consistency.py"):
        subprocess.run([sys.executable, *f"tools/{tool}".split()], cwd=clone.root, check=True,
                       capture_output=True)
    before = clone.state()
    done = clone.release(DRY_RUN="1")
    assert done.returncode == 1, done.stdout + done.stderr
    assert message in done.stderr
    assert clone.state() == before
    assert list(clone.temporary.iterdir()) == []


def test_dry_run_deletes_what_the_gate_leaves(clone: Clone) -> None:
    clone.edit("fake_gate.py", 'print("fake gate")', "import tempfile; tempfile.mkdtemp()")
    clone.commit("A gate that leaves a folder")
    assert clone.release(DRY_RUN="1").returncode == 0
    assert list(clone.temporary.iterdir()) == []


def test_dry_run_cannot_reach_origin(clone: Clone) -> None:
    """Even a gate that pushes finds no origin in the clone."""
    clone.edit("fake_gate.py", 'print("fake gate")',
               'sys.exit(os.system("git push --quiet origin HEAD:refs/heads/surprise") != 0)')
    clone.commit("A gate that pushes")
    before = clone.state()
    assert clone.release(DRY_RUN="1").returncode == 1
    assert clone.state() == before


def test_dry_run_then_release_give_the_same_files(clone: Clone) -> None:
    """The dry run shows the list of files that the release then commits."""
    pattern = re.compile(r"^ (\S+) +\| +\d+ ", flags=re.MULTILINE)
    shown = clone.release(DRY_RUN="1").stdout.split("release commit would hold:\n")[1]
    assert clone.release().returncode == 0
    committed = clone.git("show", "--name-only", "--format=", f"v{VERSION}^{{commit}}")
    assert pattern.findall(shown) == committed.splitlines()


# --- a release that CI stopped --------------------------------------------------------------


def stopped(clone: Clone, answer: str = "red") -> str:
    """A release that CI stopped, with its log emptied. Returns the release commit."""
    done = clone.release(FAKE_CI=answer)
    assert done.returncode == 1 and clone.git("tag", "--list") == ""
    Path(clone.environment["FAKE_LOG"]).unlink()
    return clone.git("rev-parse", "HEAD")


def test_red_ci_says_how_to_continue(clone: Clone) -> None:
    done = clone.release(FAKE_CI="red")
    assert "\n  gh run rerun 4242 --failed\nand then this command again" in done.stderr


@pytest.mark.parametrize("answer", ["red", "running"])
def test_a_stopped_release_resumes(clone: Clone, answer: str) -> None:
    commit = stopped(clone, answer)
    done = clone.release(FAKE_CI="running,green")
    assert done.returncode == 0, done.stdout + done.stderr
    tag = f"v{VERSION}"
    assert f"resuming {tag}: its release commit is on main, and nothing is tagged: {commit}\n" in (
        done.stdout)
    assert "gate: 8 of 8 passed" in done.stdout, "the whole gate runs again"
    for skipped in ("== 2. ", "== 3. ", "== 5. Commit"):
        assert skipped not in done.stdout
    assert clone.git("log", "--format=%s").splitlines() == [
        f"docs: {tag} verification", f"Release {tag}", "Start",
    ]
    assert clone.git("tag", "--list") == tag
    assert clone.git("rev-parse", f"{tag}^{{commit}}") == commit
    assert repo_tree.git(clone.origin, "rev-parse", f"{tag}^{{commit}}").strip() == commit
    assert clone.git("status", "--porcelain") == ""
    report = (clone.root / f"docs/{tag}-verification.md").read_text(encoding="utf-8")
    assert f"- Commit: `{commit}`" in report and report.count(" | 0 |") == 8


def test_a_resumed_release_can_stop_again(clone: Clone) -> None:
    stopped(clone)
    before = clone.state()
    done = clone.release(FAKE_CI="red")
    assert done.returncode == 1 and "gh run rerun 4242 --failed" in done.stderr
    assert clone.state() == before
    assert clone.release().returncode == 0


def test_a_resumed_release_has_the_date_of_its_commit(clone: Clone) -> None:
    """It can continue on another day."""
    stopped(clone)
    day = clone.git("show", "HEAD:CHANGELOG.md").split(f"## [{VERSION}] - ")[1][:10]
    script(clone.bin / "date2", "#!/bin/sh\necho 2050-01-02\n")
    (clone.bin / "date").unlink()
    (clone.bin / "date2").rename(clone.bin / "date")
    assert clone.release().returncode == 0
    report = (clone.root / f"docs/v{VERSION}-verification.md").read_text(encoding="utf-8")
    assert f"- Released: {day}\n" in report


def commit_on_top(clone: Clone) -> None:
    clone.commit("A fix on top")


def dirty(clone: Clone) -> None:
    clone.edit("README.md", "# settlement", "# changed")


DOES_NOT_RESUME: list[tuple[str, Callable[[Clone], object], str]] = [
    ("a commit on top", commit_on_top,
     f"HEAD is 'A fix on top', not 'Release v{VERSION}': a release only continues from its own"),
    ("a commit on top, here only", lambda c: c.commit("Local", push=False),
     "HEAD is not origin/main"),
    ("a tag here only", lambda c: c.git("tag", f"v{VERSION}"), f"the tag v{VERSION} exists here"),
    ("a tag on origin", tag_on_origin_only, f"the tag v{VERSION} exists on origin"),
    ("a changed file", dirty, "the working tree is not clean"),
]


@pytest.mark.parametrize(("act", "message"), [d[1:] for d in DOES_NOT_RESUME],
                         ids=[d[0] for d in DOES_NOT_RESUME])
@pytest.mark.parametrize("dry", ["", "1"], ids=["release", "dry run"])
def test_what_does_not_resume(
    clone: Clone, act: Callable[[Clone], object], message: str, dry: str
) -> None:
    stopped(clone)
    act(clone)
    before = clone.state()
    done = clone.release(DRY_RUN=dry)
    assert done.returncode == 1 and message in done.stderr, done.stderr
    assert "== 4." not in done.stdout and "resuming" not in done.stdout
    assert clone.state() == before


def test_a_failing_gate_stops_a_resumed_release(clone: Clone) -> None:
    stopped(clone)
    before = clone.state()
    done = clone.release(FAKE_GATE_EXIT="1")
    assert done.returncode == 1 and "the gate did not pass" in done.stderr
    assert clone.state() == before


def test_a_gate_that_writes_stops_a_resumed_release(clone: Clone) -> None:
    clone.edit("fake_gate.py", 'print("fake gate")',
               'open(__file__, "a").write("# x" * ("WRITE" in os.environ))')
    clone.commit("A gate that can write into a file that is not in the manifest")
    stopped(clone)
    before = clone.state()
    done = clone.release(WRITE="1")
    assert done.returncode == 1 and "the gate changed files:  M fake_gate.py" in done.stderr
    assert clone.state() == before


def test_a_dry_run_says_that_it_would_resume(clone: Clone) -> None:
    commit = stopped(clone)
    before = clone.state()
    done = clone.release(DRY_RUN="1")
    assert done.returncode == 0, done.stdout + done.stderr
    assert f"resuming v{VERSION}: its release commit is on main, and nothing is tagged: {commit}" in (
        done.stdout)
    assert "gate: 8 of 8 passed" in done.stdout
    assert "git commit --quiet -m Release" not in done.stdout
    assert f"dry run: git push --quiet origin refs/tags/v{VERSION}\n" in done.stdout
    assert clone.state() == before and list(clone.temporary.iterdir()) == []
    assert log(clone) == ["auth status"]


# --- the script itself ----------------------------------------------------------------------


def test_script_is_plain_and_strict() -> None:
    text = (ROOT / "scripts/release.sh").read_text(encoding="utf-8")
    subprocess.run(["bash", "-n", str(ROOT / "scripts/release.sh")], check=True)
    assert "\nset -euo pipefail\n" in text
    assert "<<" not in text, "no heredoc (H1)"
    assert not re.search(r"git add (-A|--all|\.)|--force|\bcontinue-on-error\b", text)

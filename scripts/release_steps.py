#!/usr/bin/env python3
"""The steps of scripts/release.sh that are more than a line of shell.

  interpreter                             the running python3 has the pinned modules
  ready <version> <subject>               VERSION, CHANGELOG.md and the claims allow this release.
                                          Prints new, or resume when HEAD, whose subject is given,
                                          is the release commit
  released <version>                      print the date of the version in CHANGELOG.md
  bump <version> <date>                   write the version sites that no generator writes
  gates <version> <log>                   run every gate, then the checks of the release itself, and
                                          record each exit code in <log>
  ci-state <commit> <runs>                print none, running, green, or red and the id of a failed run
  message <version> <file>                write the tag message
  report <version> <date> <commit> <tag object> <log>
                                          write the verification report and its hash

Exits 1 when a step finds a problem and 2 when it could not run. Meant to be run from the root
of the repository, by scripts/release.sh.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from importlib import metadata
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from common import (
    CHANGELOG,
    UNRELEASED,
    CannotRun,
    Section,
    changelog_sections,
    current_version,
    load_json,
    parse_version,
    read_text,
    sha256,
    write_file,
)

GATES = "tools/sentinel_gates.json"
META = "tools/registry_meta.json"
CLAIMS = "tools/release_claims.json"
WORKFLOW = "validate"
PLACEHOLDER = re.compile(r"\b(?:TODO|TBD|XXX)\b")


class Refused(Exception):
    """The step ran and found a problem. Exit code 1."""


def section_of(version: str) -> Section:
    _, sections = changelog_sections(ROOT)
    for section in sections:
        if section.version == version:
            return section
    raise Refused(f"{CHANGELOG} has no section for {version}")


def replace_all(name: str, pattern: str, replacement: str) -> None:
    """Replace every match in a file. No match at all is a problem."""
    text, count = re.subn(pattern, replacement, read_text(ROOT, name), flags=re.MULTILINE)
    if not count:
        raise Refused(f"{name} has no place for the version")
    write_file(ROOT / name, text.encode("utf-8"))


def interpreter() -> None:
    try:
        from packaging.requirements import Requirement
    except ImportError as error:
        raise Refused(f"{sys.executable} has no module {error.name}") from error
    problems = []
    for name in ("requirements.txt", "requirements-dev.txt", "constraints.txt"):
        for line in read_text(ROOT, name).splitlines():
            if not line.strip() or line.startswith(("#", "-")):
                continue
            wanted = Requirement(line)
            if wanted.marker is not None and not wanted.marker.evaluate():
                continue
            try:
                found = metadata.version(wanted.name)
            except metadata.PackageNotFoundError:
                found = "nothing"
            if found == "nothing" or not wanted.specifier.contains(found, prereleases=True):
                problems.append(f"{name} wants {wanted.name}{wanted.specifier}, found {found}")
    if problems:
        raise Refused(f"{sys.executable}: " + "; ".join(problems))


def ready(version: str, subject: str) -> None:
    current = current_version(ROOT)
    unreleased, sections = changelog_sections(ROOT)
    if current == version and sections and sections[0].version == version:
        if subject == f"Release v{version}":
            print("resume")
            return
        raise Refused(
            f"VERSION is {current}, and HEAD is {subject!r}, not 'Release v{version}': a release only "
            "continues from its own commit"
        )
    if (parse_version(version) or ()) <= (parse_version(current) or ()):
        raise Refused(f"VERSION is {current}, and {version} is not above it")
    if version in (section.version for section in sections):
        raise Refused(f"{CHANGELOG} already has a section for {version}")
    if not unreleased.has_text:
        raise Refused(f"{CHANGELOG}: [{UNRELEASED}] is empty")
    placeholders = PLACEHOLDER.findall(unreleased.body)
    if placeholders:
        raise Refused(f"{CHANGELOG}: [{UNRELEASED}] holds {', '.join(sorted(set(placeholders)))}")
    if not load_json(ROOT, CLAIMS).get(version):
        raise Refused(f"{CLAIMS} has no claim for {version}")
    print("new")


def released(version: str) -> None:
    print(section_of(version).state)


def bump(version: str, day: str) -> None:
    write_file(ROOT / "VERSION", f"{version}\n".encode())
    replace_all(META, r'^(  "updated": ")[^"]*(",?)$', rf"\g<1>{day}\g<2>")
    for name in ("README.md", "wrappers/python/README.md"):  # The command that installs the package.
        replace_all(name, r"@v[0-9.]+#subdirectory=", f"@v{version}#subdirectory=")
    heading = f"## [{UNRELEASED}]"
    replace_all(CHANGELOG, f"^{re.escape(heading)}$", f"{heading}\n\n## [{version}] - {day}")


def run_gate(gate: dict[str, Any]) -> dict[str, Any]:
    """Run one gate with its output on the terminal, and say how it ended."""
    command = " ".join(gate["argv"])
    print(f"-- {command}", flush=True)
    try:
        code: int | None = subprocess.run(
            gate["argv"], cwd=ROOT, timeout=gate["timeout_s"], check=False
        ).returncode
    except subprocess.TimeoutExpired:
        code, result = None, f"could not run: no answer after {gate['timeout_s']}s"
    except OSError as error:
        code, result = None, f"could not run: {error.strerror}"
    else:
        if code in gate["ok_exit_codes"]:
            result = "passed"
        else:
            result = "could not run" if code == 2 else "failed"
    return {"command": command, "exit": code, "result": result}


def gates(version: str, log: str) -> None:
    listed = load_json(ROOT, GATES)["gates"]
    if not listed:
        raise CannotRun(f"{GATES}: $.gates: is empty")
    release_only = [["python3", "tools/check_release_claims.py", version],
                    ["python3", "tools/gen_registry_release.py", "--check"]]
    done = [
        run_gate(gate)
        for gate in [
            *listed,
            *({"argv": argv, "timeout_s": 60, "ok_exit_codes": [0]} for argv in release_only),
        ]
    ]
    Path(log).write_text(json.dumps(done), encoding="utf-8")
    bad = [gate for gate in done if gate["result"] != "passed"]
    print(f"gate: {len(done) - len(bad)} of {len(done)} passed", flush=True)
    if bad:
        raise Refused("; ".join(
            f"{gate['command']}: {gate['result']} (exit {gate['exit']})" for gate in bad
        ))


def ci_state(commit: str, runs: str) -> None:
    """Only a finished, successful push run of validate.yml on this very commit is green."""
    try:
        listed = json.loads(Path(runs).read_text(encoding="utf-8"))
    except ValueError:
        listed = []
    ours = [
        run for run in listed
        if (run.get("headSha"), run.get("event"), run.get("workflowName"))
        == (commit, "push", WORKFLOW)
    ]
    if not ours:
        print("none")
    elif any(run.get("status") != "completed" for run in ours):
        print("running")
    else:
        failed = [run for run in ours if run.get("conclusion") != "success"]
        print(f"red {failed[0].get('databaseId', '<run id>')}" if failed else "green")


def message(version: str, file: str) -> None:
    Path(file).write_bytes(f"Release v{version}\n\n{section_of(version).body}\n".encode())


def report(version: str, day: str, commit: str, tag_object: str, log: str) -> None:
    done = json.loads(Path(log).read_text(encoding="utf-8"))
    rows = "".join(f"| `{gate['command']}` | {gate['exit']} |\n" for gate in done)
    text = f"""# v{version} verification

- Released: {day}
- Commit: `{commit}`
- Tag object: `{tag_object}`
- CI: the push run of `validate.yml` on that commit was green before the tag was made

## Gates

Run on the release tree before the commit, in this order. A gate that did not pass would have stopped the
release.

| Command | Exit code |
| --- | --- |
{rows}"""
    name = f"docs/v{version}-verification.md"
    content = text.encode("utf-8")
    write_file(ROOT / name, content)
    write_file(ROOT / f"{name}.sha256", f"{sha256(content)}  {name}\n".encode())


STEPS = {
    "interpreter": (interpreter, 0),
    "ready": (ready, 2),
    "released": (released, 1),
    "bump": (bump, 2),
    "gates": (gates, 2),
    "ci-state": (ci_state, 2),
    "message": (message, 2),
    "report": (report, 5),
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("step", choices=STEPS)
    parser.add_argument("arguments", nargs="*")
    args = parser.parse_args(argv)
    step, count = STEPS[args.step]
    if len(args.arguments) != count:
        parser.error(f"{args.step} takes {count} argument(s)")
    try:
        step(*args.arguments)
    except Refused as error:
        print(f"{args.step}: {error}", file=sys.stderr)
        return 1
    except CannotRun as error:
        print(f"{args.step}: could not run: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

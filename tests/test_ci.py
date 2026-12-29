"""The gate list exists once, the workflows follow it, and nothing hides an exit code."""

from __future__ import annotations

import json
import os
import re
import subprocess
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FOLDER = ROOT / ".github/workflows"
WORKFLOWS = {path.name: path.read_text(encoding="utf-8") for path in sorted(FOLDER.iterdir())}
VALIDATE = WORKFLOWS["validate.yml"]
SCHEDULED = WORKFLOWS["scheduled-checks.yml"]
WEEKLY = WORKFLOWS["property-tests.yml"]
DIVERGENCE = WORKFLOWS["divergence.yml"]
MAKEFILE = (ROOT / "Makefile").read_text(encoding="utf-8")
INSTALL = "python3 -m pip install -r requirements-dev.txt -c constraints.txt"
AUDIT = [
    "python3 -m pip install pip-audit==2.10.1",
    "python3 -m pip_audit --strict -r requirements-dev.txt -r constraints.txt",
]
AUDIT_OF_THE_LIBRARIES = "python3 -m pip_audit --strict -r constraints-divergence.txt"
# Programs in tools/ that are imported and never run.
LIBRARIES = {"built_format.py", "common.py", "predict.py", "recurrence.py"}
# It needs the libraries that `make divergence` installs apart (ADR 0010, D55).
OWN_ENVIRONMENT = {"divergence.py"}
# Programs that must not turn a push red.
SCHEDULE_ONLY = {"check_siblings_current.py", "gen_registry_release.py"}


def jobs(text: str) -> dict[str, str]:
    """The text of each job, by name."""
    body = text.split("\njobs:\n")[1]
    parts = re.split(r"^  (\w+):\n", body, flags=re.MULTILINE)
    return dict(zip(parts[1::2], parts[2::2], strict=True))


def commands(text: str) -> list[str]:
    """The commands of every job but report, whose one step is a script with its own tests."""
    text = text.split("\n  report:\n")[0]
    return re.findall(r"^\s+(?:- )?run: (.+)$", text, flags=re.MULTILINE)


def make_recipe(target: str) -> list[str]:
    block = re.search(rf"^{target}:.*\n((?:\t.+\n)+)", MAKEFILE, flags=re.MULTILINE)
    assert block is not None, f"no recipe for {target}"
    return [line.strip().replace("$(PYTHON)", "python3") for line in block[1].splitlines()]


def gate_list() -> list[str]:
    gates = json.loads((ROOT / "tools/sentinel_gates.json").read_text(encoding="utf-8"))["gates"]
    return [" ".join(gate["argv"]) for gate in gates]


def test_one_gate_list_in_three_places() -> None:
    install, *checks = commands(jobs(VALIDATE)["validate"])
    assert install == INSTALL
    assert checks == make_recipe("gate") == gate_list()


def test_every_tool_is_a_gate_a_scheduled_step_or_a_library() -> None:
    """H8. A tool outside the gate is listed here, and a scheduled workflow must run it."""
    tools = {path.name for path in (ROOT / "tools").glob("*.py")}
    called = re.findall(r"tools/(\w+\.py)", " ".join(gate_list()))
    assert sorted(called) == sorted(tools - LIBRARIES - SCHEDULE_ONLY - OWN_ENVIRONMENT)
    scheduled = {
        tool
        for text in WORKFLOWS.values() if "\n  schedule:\n" in text
        for tool in re.findall(r"tools/(\w+\.py)", " ".join(commands(text)))
    }
    assert scheduled >= SCHEDULE_ONLY
    assert gate_list()[-1] == "python3 -m pytest -q"


def test_make_divergence_builds_first_and_has_its_own_environment() -> None:
    """What is compared is the built file, so it must be the one of calendars/."""
    assert make_recipe("divergence") == [
        "python3 tools/build.py", "$(DIVERGENCE)/bin/python tools/divergence.py"]
    assert "\nDIVERGENCE = .venv-divergence\n" in MAKEFILE
    assert "\ndivergence: $(DIVERGENCE)/installed\n" in MAKEFILE
    assert "\n$(DIVERGENCE)/installed: constraints-divergence.txt\n" in MAKEFILE


def test_the_daily_job_on_sibling_registries() -> None:
    assert commands(jobs(SCHEDULED)["siblings"]) == [
        INSTALL,
        "python3 tools/vendor_snapshots.py --check",
        "python3 tools/check_siblings_current.py",
        "python3 tools/gen_registry_release.py --check-newest-tag",
    ]
    # Without the tags, a repository with releases would look like one without.
    assert "          fetch-depth: 0\n" in jobs(SCHEDULED)["siblings"]


@pytest.mark.parametrize(("job", "count"), [("dates", 3), ("siblings", 3), ("audit", 1)])
def test_later_checks_run_after_a_failure(job: str, count: int) -> None:
    assert jobs(SCHEDULED)[job].count("        if: ${{ !cancelled() }}\n") == count


def test_the_audit_on_a_push_and_every_day() -> None:
    """H9. Every day it also reads the lock of the reference libraries (ADR 0011, D63)."""
    assert set(jobs(VALIDATE)) == {"validate", "audit"}
    assert set(jobs(SCHEDULED)) == {"dates", "siblings", "audit", "report"}
    assert commands(jobs(VALIDATE)["audit"]) == AUDIT
    assert commands(jobs(SCHEDULED)["audit"]) == [*AUDIT, AUDIT_OF_THE_LIBRARIES]


def test_no_push_depends_on_the_reference_libraries() -> None:
    """Not by the workflow, and not by the gate that the release and the maintainer run."""
    pushed = {name for name, text in WORKFLOWS.items()
              if re.search(r"^  (push|pull_request):", text, flags=re.MULTILINE)}
    scheduled = {name for name, text in WORKFLOWS.items() if "\n  schedule:\n" in text}
    reads = {lock: {name for name, text in WORKFLOWS.items() if f"-r {lock}" in text}
             for lock in ("constraints.txt", "constraints-divergence.txt")}
    assert pushed == {"validate.yml"}
    assert all("constraints-divergence.txt" not in WORKFLOWS[name] for name in pushed)
    assert reads["constraints-divergence.txt"] == {"scheduled-checks.yml"} <= scheduled
    assert reads["constraints.txt"] == {"validate.yml", "scheduled-checks.yml"}
    assert not any("make divergence" in command for command in commands(VALIDATE))


def test_the_schedule_runs_every_date_driven_check() -> None:
    """A tool is date-driven when it takes --today."""
    driven = {
        f"python3 tools/{path.name}"
        for path in (ROOT / "tools").glob("*.py")
        if path.name not in LIBRARIES and "dated_check_parser(" in path.read_text("utf-8")
    }
    assert "python3 tools/check_verification.py" in driven
    driven -= {"python3 tools/check_verification.py"}  # It asks only that no day is after today.
    assert len(driven) == 4
    assert set(commands(jobs(SCHEDULED)["dates"])) == driven
    assert '  schedule:\n    - cron: "17 4 * * *"\n  workflow_dispatch:\n' in SCHEDULED


def test_the_weekly_workflow_runs_the_property_tests() -> None:
    assert set(jobs(WEEKLY)) == {"properties", "report"}
    assert commands(jobs(WEEKLY)["properties"]) == [
        INSTALL, "python3 -m pytest -q tests/test_properties.py tests/test_predict.py "
        "tests/test_built_format.py",
    ]
    assert "\n          HYPOTHESIS_PROFILE: weekly\n" in WEEKLY
    assert all("HYPOTHESIS_PROFILE" not in text for text in (VALIDATE, SCHEDULED, MAKEFILE))
    assert '\non:\n  schedule:\n    - cron: "41 4 * * 2"\n  workflow_dispatch:\n\n' in WEEKLY


def test_the_weekly_comparison_writes_nothing() -> None:
    """D59. The first job repeats the committed comparison, and the second tries the newest versions."""
    assert set(jobs(DIVERGENCE)) == {"pinned", "newest", "report"}
    assert commands(jobs(DIVERGENCE)["pinned"]) == ["make divergence", "git diff --exit-code"]
    assert commands(jobs(DIVERGENCE)["newest"]) == [
        "python3 -m pip install --upgrade QuantLib holidays", "python3 tools/divergence.py --newest"]
    assert '\non:\n  schedule:\n    - cron: "29 4 * * 1"\n  workflow_dispatch:\n\n' in DIVERGENCE
    assert "pull" not in DIVERGENCE and "git push" not in DIVERGENCE
    assert all("tools/divergence.py" not in text for text in (VALIDATE, SCHEDULED, WEEKLY))


def test_only_validate_runs_on_a_push() -> None:
    """scripts/release.sh polls validate.yml alone (E6)."""
    on_push = [name for name, text in WORKFLOWS.items()
               if re.search(r"^  push:|^on: .*push", text, flags=re.MULTILINE)]
    assert on_push == ["validate.yml"]
    assert "\non:\n  push:\n  pull_request:\n\n" in VALIDATE
    assert VALIDATE.startswith("name: validate\n")


def test_every_make_target_is_phony_and_points_to_existing_files() -> None:
    targets = re.findall(r"^(\w+):", MAKEFILE, flags=re.MULTILINE)
    phony = re.search(r"^\.PHONY: (.+)$", MAKEFILE, flags=re.MULTILINE)
    assert phony is not None and sorted(phony[1].split()) == sorted(targets)
    for path in re.findall(r"tools/\w+\.py", MAKEFILE):
        assert (ROOT / path).is_file(), path


@pytest.mark.parametrize("name", WORKFLOWS)
def test_workflow_is_named_pinned_and_read_only(name: str) -> None:
    text = WORKFLOWS[name]
    assert "\npermissions:\n  contents: read\n\njobs:\n" in text
    text = text.split("\n  report:\n")[0]  # the report job has its own tests
    steps = re.findall(r"^      - (.+)$", text, flags=re.MULTILINE)
    assert steps and all(step.startswith("name: ") for step in steps)
    uses = re.findall(r"uses: (.+)$", text, flags=re.MULTILINE)
    assert len(steps) == len(uses) + len(commands(text))
    for action in uses:
        assert re.fullmatch(r"[\w./-]+@[0-9a-f]{40} # v\d+\.\d+\.\d+", action), action
    assert set(uses) == set(re.findall(r"uses: (.+)$", VALIDATE, flags=re.MULTILINE))
    assert text.count("permissions:") == 1
    for job in jobs(text).values():
        for setting in ("runs-on: ubuntu-24.04", "timeout-minutes: 15",
                        "persist-credentials: false", 'python-version: "3.12"'):
            assert setting in job, setting


def test_nothing_hides_an_exit_code() -> None:
    found = make_recipe("gate")
    for name, text in WORKFLOWS.items():
        assert "continue-on-error" not in text, name
        # A later step may still run after a failure. The job stays red.
        checks = text.split("\n  report:\n")[0]
        conditions = set(re.findall(r"^\s+if: (.+)$", checks, flags=re.MULTILINE))
        assert conditions <= {"${{ !cancelled() }}"}, name
        found += commands(text)
    for command in found:
        assert not re.search(r"[|;&]", command), command
        assert not command.startswith("-"), command


# --- the report job -------------------------------------------------------------------------

REPORTS = {
    "scheduled-checks.yml": ("Scheduled checks failing", "The daily checks"),
    "property-tests.yml": ("Property tests failing", "The weekly property tests"),
    "divergence.yml": ("Divergence checks failing", "The weekly comparison with reference libraries"),
}
RUN_URL = "https://example.org/run/1"
FAKE_GH = """#!/usr/bin/env bash
printf '%s\\n' "$*" >> "$LOG"
if [ "$2" = list ]; then
  printf '%b' "$ISSUES"
  exit "$LIST_EXIT"
fi
"""


def test_every_scheduled_workflow_reports() -> None:
    scheduled = {name for name, text in WORKFLOWS.items() if "\n  schedule:\n" in text}
    assert scheduled == set(REPORTS)
    assert "report" not in jobs(VALIDATE)


@pytest.mark.parametrize("name", REPORTS)
def test_report_runs_after_a_scheduled_failure_and_writes_issues_only(name: str) -> None:
    parts = jobs(WORKFLOWS[name])
    report = parts.pop("report")
    assert report.startswith(
        f"    needs: [{', '.join(parts)}]\n"
        "    if: ${{ failure() && github.event_name == 'schedule' }}\n"
        "    runs-on: ubuntu-24.04\n    timeout-minutes: 15\n"
        "    permissions:\n      issues: write\n    steps:\n"
    )
    assert re.findall(r"[\w-]+: write", WORKFLOWS[name]) == ["issues: write"]
    assert "uses:" not in report and report.count("      - name: ") == 1
    assert "        shell: bash\n" in report
    title, subject = REPORTS[name]
    assert f"          TITLE: {title}\n          SUBJECT: {subject}\n" in report


def test_the_report_jobs_differ_only_in_their_words() -> None:
    texts = set()
    for name, words in REPORTS.items():
        text = jobs(WORKFLOWS[name])["report"].split("\n", 1)[1]
        for number, word in enumerate(words):
            text = text.replace(word, f"<{number}>")
        texts.add(text)
    assert len(texts) == 1


def run_report(folder: Path, name: str, issues: str, list_exit: int = 0) -> tuple[int, list[str]]:
    """Run the script of the workflow with a fake gh. Return its exit code and the calls of gh."""
    script = textwrap.dedent(jobs(WORKFLOWS[name])["report"].split("        run: |\n")[1])
    fake = folder / "gh"
    fake.write_text(FAKE_GH, encoding="utf-8")
    fake.chmod(0o755)
    title, subject = REPORTS[name]
    environment = {
        "PATH": f"{folder}{os.pathsep}{os.environ['PATH']}", "RUNNER_TEMP": str(folder),
        "LOG": str(folder / "calls"), "ISSUES": issues, "LIST_EXIT": str(list_exit),
        "TITLE": title, "SUBJECT": subject, "RUN_URL": RUN_URL,
    }
    # The options GitHub uses for `shell: bash`.
    command = ["bash", "--noprofile", "--norc", "-e", "-o", "pipefail", "-c", script]
    done = subprocess.run(command, env=environment, capture_output=True, check=False)
    calls = (folder / "calls").read_text(encoding="utf-8").splitlines()
    assert calls[0].startswith("issue list --state open --limit 1000 --json number,title --jq ")
    return done.returncode, calls[1:]


@pytest.mark.parametrize("name", REPORTS)
def test_report_opens_an_issue(tmp_path: Path, name: str) -> None:
    title, subject = REPORTS[name]
    created = [f"issue create --title {title} --body {subject} failed: {RUN_URL}"]
    assert run_report(tmp_path, name, "") == (0, created)


@pytest.mark.parametrize("name", REPORTS)
def test_report_does_not_take_a_similar_title(tmp_path: Path, name: str) -> None:
    title, subject = REPORTS[name]
    similar = f"9\\t{title} again\\n8\\tRe: {title}\\n7\\t{title.lower()}\\n6\\t{title[:-1]}\\n"
    created = [f"issue create --title {title} --body {subject} failed: {RUN_URL}"]
    assert run_report(tmp_path, name, similar) == (0, created)


@pytest.mark.parametrize("name", REPORTS)
def test_report_comments_on_the_open_issue(tmp_path: Path, name: str) -> None:
    title, subject = REPORTS[name]
    issues = f"9\\t{title} again\\n7\\t{title}\\n5\\tAnother one\\n"
    comment = [f"issue comment 7 --body {subject} failed again: {RUN_URL}"]
    assert run_report(tmp_path, name, issues) == (0, comment)


@pytest.mark.parametrize("name", REPORTS)
def test_report_fails_when_the_issues_cannot_be_listed(tmp_path: Path, name: str) -> None:
    assert run_report(tmp_path, name, "", list_exit=4) == (4, [])

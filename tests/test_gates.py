"""Every gate has a test that makes it fail and a test that stops it from running (H10)."""

from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODES = "test_check_codes.py"
DATES = "test_date_checks.py"
TEXTS = "test_text_checks.py"
CONTRACT = "test_sentinel_contract.py"

# Gate id: (the test that makes it exit 1, the test that makes it exit 2).
PROOFS: dict[str, tuple[str, str]] = {
    "derive_verification": (
        "test_derive_verification.py::test_a_class_typed_by_hand_exits_1",
        "test_derive_verification.py::test_an_unusable_input_cannot_run"),
    "check_verification": (
        "test_check_verification.py::test_a_fault_for_each_rule",
        "test_check_verification.py::test_an_unusable_input_cannot_run"),
    "check_divergence": (
        "test_check_divergence.py::test_a_fault_for_each_line",
        "test_check_divergence.py::test_an_unusable_input_cannot_run"),
    "build": ("test_build.py::test_build_then_check",
              "test_build.py::test_missing_file_cannot_run"),
    "validate": ("test_validate.py::test_broken_rule",
                 "test_validate.py::test_missing_file_cannot_run"),
    "sync_wrappers": ("test_sync_wrappers.py::test_a_copy_that_is_wrong_exits_1",
                      "test_sync_wrappers.py::test_a_missing_original_cannot_run"),
    "vendor_snapshots": ("test_vendor_snapshots.py::test_check_reports_every_changed_file",
                         "test_vendor_snapshots.py::test_network_failure_cannot_run"),
    "vendor_fpml": ("test_vendor_fpml.py::test_check_finds_a_changed_file",
                    "test_vendor_fpml.py::test_check_with_bad_json_exits_2"),
    "check_snapshot_freshness": (
        "test_check_snapshot_freshness.py::test_fails_only_after_review_by",
        "test_check_snapshot_freshness.py::test_nothing_to_check_cannot_run"),
    "check_currency_codes": (f"{CODES}::test_bad_code_exits_1",
                             f"{CODES}::test_unusable_snapshot_exits_2"),
    "check_country_codes": (f"{CODES}::test_bad_code_exits_1",
                            f"{CODES}::test_unusable_snapshot_exits_2"),
    "check_mic_codes": (f"{CODES}::test_bad_code_exits_1",
                        f"{CODES}::test_unusable_snapshot_exits_2"),
    "check_business_centers": (f"{CODES}::test_bad_code_exits_1",
                               f"{CODES}::test_unusable_snapshot_exits_2"),
    "check_recheck_dates": (f"{DATES}::test_before_on_and_after_the_day",
                            f"{DATES}::test_unreadable_calendar_cannot_run"),
    "check_expiring_sources": (f"{DATES}::test_before_on_and_after_the_day",
                               f"{DATES}::test_unreadable_calendar_cannot_run"),
    "check_stale_verifications": (f"{DATES}::test_before_on_and_after_the_day",
                                  f"{DATES}::test_unreadable_calendar_cannot_run"),
    "update_facts": (f"{TEXTS}::test_stale_facts_exit_1", f"{TEXTS}::test_facts_cannot_run"),
    "check_doc_facts": (f"{TEXTS}::test_wrong_and_unknown_numbers_exit_1",
                        f"{TEXTS}::test_no_claim_at_all_cannot_run"),
    "check_mojibake": (f"{TEXTS}::test_mojibake_exits_1",
                       f"{TEXTS}::test_outside_git_or_without_files_cannot_run"),
    "check_author_name": (f"{TEXTS}::test_old_author_name_exits_1",
                          f"{TEXTS}::test_outside_git_or_without_files_cannot_run"),
    "check_doc_links": (f"{TEXTS}::test_broken_links_exit_1",
                        f"{TEXTS}::test_outside_git_or_without_files_cannot_run"),
    "check_changelog_order": (f"{TEXTS}::test_changelog_out_of_order_exits_1",
                              f"{TEXTS}::test_changelog_without_heading_cannot_run"),
    "check_release_claims": (f"{TEXTS}::test_false_release_claims_exit_1",
                             f"{TEXTS}::test_release_claims_cannot_run"),
    "check_rules_refs": (f"{TEXTS}::test_unresolved_citations_exit_1",
                         f"{TEXTS}::test_rules_index_missing_or_empty_cannot_run"),
    "gen_sentinel_sources": (f"{CONTRACT}::test_stale_sources_exit_1",
                             f"{CONTRACT}::test_sources_cannot_run"),
    "check_version_consistency": (
        "test_check_version_consistency.py::test_disagreement_exits_1",
        "test_check_version_consistency.py::test_missing_file_cannot_run"),
    "tests": ("test_gates.py::test_a_failing_test_exits_1",
              "test_gates.py::test_a_test_file_that_cannot_load_exits_2"),
}


def problems(gates: list[str], proofs: dict[str, tuple[str, str]]) -> list[str]:
    found = [f"{gate} has no row" for gate in gates if gate not in proofs]
    found += [f"{gate} is not a gate" for gate in proofs if gate not in gates]
    for gate, tests in proofs.items():
        for test in tests:
            file, _, name = test.partition("::")
            path = ROOT / "tests" / file
            tree = ast.parse(path.read_text(encoding="utf-8") if path.is_file() else "")
            names = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
            if name not in names:
                found.append(f"{gate}: {test} does not exist")
    return found


def gate_ids() -> list[str]:
    gates = json.loads((ROOT / "tools/sentinel_gates.json").read_text(encoding="utf-8"))["gates"]
    return [gate["id"] for gate in gates]


def test_every_gate_has_its_two_proofs() -> None:
    assert problems(gate_ids(), PROOFS) == []


def test_a_missing_proof_is_noticed() -> None:
    ids = gate_ids()
    good = "test_gates.py::test_a_failing_test_exits_1"
    assert problems([*ids, "new"], PROOFS) == ["new has no row"]
    assert problems(["a"], {"a": (good, "test_gates.py::test_gone")}) == [
        "a: test_gates.py::test_gone does not exist"
    ]
    assert problems(["a"], {"a": (good, "gone.py::test_a")}) == ["a: gone.py::test_a does not exist"]
    assert problems([], {"a": (good, good)}) == ["a is not a gate"]


def run_pytest(folder: Path, text: str) -> int:
    (folder / "test_sample.py").write_text(text, encoding="utf-8")
    command = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(folder)]
    return subprocess.run(command, cwd=folder, capture_output=True, check=False).returncode


def test_a_failing_test_exits_1(tmp_path: Path) -> None:
    assert run_pytest(tmp_path, "def test_a():\n    assert True\n") == 0
    assert run_pytest(tmp_path, "def test_a_longer_one():\n    assert False\n") == 1


def test_a_test_file_that_cannot_load_exits_2(tmp_path: Path) -> None:
    assert run_pytest(tmp_path, "import a_module_that_does_not_exist\n") == 2

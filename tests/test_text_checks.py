"""The checks on documents: facts, numbers, encoding, links, changelog, claims and rules."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import build
import check_author_name
import check_changelog_order
import check_doc_facts
import check_doc_links
import check_mojibake
import check_release_claims
import check_rules_refs
import pytest
import repo_tree
import update_facts
from common import BLOCK_END, BLOCK_START, changelog_sections, parse_version
from repo_tree import COMPLETE, MINIMAL, read, write, write_texts

ROOT = Path(__file__).resolve().parent.parent
Main = Callable[[list[str]], int]
Capture = pytest.CaptureFixture[str]


def run(main: Main, root: Path, *args: str) -> int:
    return main(["--root", str(root), *args])


def errors(capsys: Capture) -> list[str]:
    return capsys.readouterr().err.splitlines()


# --- update_facts.py and check_doc_facts.py -------------------------------------------------


@pytest.fixture
def facts_tree(tmp_path: Path) -> Path:
    root = repo_tree.build(tmp_path / "repo")
    assert run(build.main, root) == 0
    document(root, "There are 2 calendars.")
    assert run(update_facts.main, root) == 0
    (root / "CONTRIBUTING.md").write_text("# Contributing\n", encoding="utf-8")
    return root


def document(root: Path, text: str) -> None:
    """A README with this prose. The numbers between the markers are not read."""
    block = f"\n{BLOCK_START}\n\n| 99 things | 98 |\n\n{BLOCK_END}\n"
    (root / "README.md").write_text(f"{text}\n{block}", encoding="utf-8")


def test_facts_are_counted(facts_tree: Path) -> None:
    facts = read(facts_tree / "docs/facts.json")
    complete = read(facts_tree / COMPLETE)
    assert facts["calendars"] == 2
    assert facts["registry_snapshots"] == 3
    assert facts["fpml_codes"] == 2
    assert facts["validation_rules"] == 17
    assert facts["verification"] == {
        "reference_compared": 0, "source_verified": 0, "single_source": 2, "ci_unreachable": 0}
    assert facts["entries"]["weekend"] == len(complete["weekend"]) + 1
    assert facts["entries"]["special_openings"] == 2
    assert facts["evidence"]["tentative"] == 1
    assert facts["evidence"]["rule_derived"] == 1 + 4, "one typed, and four from the rules"
    dated = ("closures", "ad_hoc_closures", "special_openings", "early_closes")
    assert sum(facts["evidence"].values()) == sum(facts["entries"][name] for name in dated)


def test_stale_facts_exit_1(facts_tree: Path) -> None:
    assert run(update_facts.main, facts_tree, "--check") == 0
    before = (facts_tree / "docs/facts.json").read_bytes()
    (facts_tree / MINIMAL).unlink()
    assert run(build.main, facts_tree) == 0
    assert run(update_facts.main, facts_tree, "--check") == 1
    assert (facts_tree / "docs/facts.json").read_bytes() == before


def test_readme_tables(facts_tree: Path) -> None:
    text = (facts_tree / "README.md").read_text(encoding="utf-8")
    assert text.startswith("There are 2 calendars.\n\n<!-- facts:start -->\n\n| Fact | Value |\n")
    closures = read(facts_tree / "docs/facts.json")["entries"]["closures"]
    for row in (
        "| Newest release | 0.0.0 |", "| Schema version | 1.1.0 |",
        "| Format of the built file | 2.0.0 |", "| Calendars | 2 |",
        "| [Verification](docs/VERIFICATION_CONTRACT.md) | `reference_compared` 0, `source_verified` 0, "
        "`single_source` 2, `ci_unreachable` 0 |",
        f"| Closures | {closures} |", "| Gates | 2 |", "| Vendored sources | iso4217 1.0.0 |",
        "| [`ZZAA`](calendars/ZZAA.json) | Invented city | Invented Authority |"
        " 2050-01-01 | 2050-12-31 | 2050-12-31 |",
    ):
        assert f"\n{row}\n" in text, row
    (row,) = [line for line in text.splitlines() if f"]({COMPLETE})" in line]
    assert row.endswith("| 2050-01-01 | 2050-12-31 | 2050-03-31 |"), "the last published span"
    assert run(check_doc_facts.main, facts_tree) == 0


def test_a_calendar_with_nothing_listed(facts_tree: Path) -> None:
    calendar = read(facts_tree / MINIMAL)
    for span in calendar["verification"]["coverage"]["sources"]:
        span["evidence"] = "unpublished"
    assert update_facts.last_listed_day(calendar) == "nothing listed"


def test_stale_readme_exits_1(facts_tree: Path, capsys: Capture) -> None:
    (facts_tree / "VERSION").write_text("0.1.0\n", encoding="utf-8")
    before = (facts_tree / "README.md").read_bytes()
    assert run(update_facts.main, facts_tree, "--check") == 1
    assert errors(capsys) == [
        "README.md: $: is not current; run python3 tools/update_facts.py"
    ]
    assert (facts_tree / "README.md").read_bytes() == before
    assert run(update_facts.main, facts_tree) == 0
    assert run(update_facts.main, facts_tree, "--check") == 0


@pytest.mark.parametrize(
    ("markers", "message"),
    [
        ([BLOCK_START], f"needs the line {BLOCK_END} exactly once"),
        ([BLOCK_END], f"needs the line {BLOCK_START} exactly once"),
        ([BLOCK_START, BLOCK_START, BLOCK_END], f"needs the line {BLOCK_START} exactly once"),
        ([BLOCK_START, BLOCK_END, BLOCK_END], f"needs the line {BLOCK_END} exactly once"),
        ([f"text {BLOCK_START}", BLOCK_END], f"needs the line {BLOCK_START} exactly once"),
        ([BLOCK_END, BLOCK_START], f"has {BLOCK_END} before {BLOCK_START}"),
    ],
    ids=["no end", "no start", "two starts", "two ends", "inside a line", "reversed"],
)
def test_broken_markers_exit_1(
    facts_tree: Path, capsys: Capture, markers: list[str], message: str
) -> None:
    text = "\n".join(["2 calendars.", *markers, ""])
    (facts_tree / "README.md").write_text(text, encoding="utf-8")
    for main, args in ((update_facts.main, []), (update_facts.main, ["--check"]),
                       (check_doc_facts.main, [])):
        assert run(main, facts_tree, *args) == 1
        assert errors(capsys) == [f"README.md: $: {message}"]
    assert (facts_tree / "README.md").read_text(encoding="utf-8") == text


@pytest.mark.parametrize("name", ["README.md", "VERSION", "tools/sentinel_gates.json"])
def test_readme_tables_cannot_run(facts_tree: Path, name: str) -> None:
    (facts_tree / name).unlink()
    assert run(update_facts.main, facts_tree, "--check") == 2


def test_facts_cannot_run(facts_tree: Path) -> None:
    (facts_tree / "docs/facts.json").unlink()
    assert run(update_facts.main, facts_tree, "--check") == 2
    write(facts_tree / build.OUTPUT, {"calendars": [{}]})
    assert run(update_facts.main, facts_tree) == 2
    write(facts_tree / build.OUTPUT, {"calendars": [{"calendar_id": "ZZAA"}]})
    assert run(update_facts.main, facts_tree) == 2


@pytest.mark.parametrize(
    "text",
    [
        "It has schema 1.1.0 and rules V1 to V17.",
        "2 calendars, 2 FpML business-centre codes and 3 registry snapshots.",
        "2 special openings and 3 weekend entries.",
        "2 calendars since 2026-12-23, for ISO 4217 and ISO 3166-1, under Apache 2.0, in Python 3.12.",
        "1. First, 2 calendars.\n2. Then ADR 0001, an alpha-2 code and a SHA-256. Schema 1.1.0.",
        "2 calendars. Exit code `7`, session S1a, [a link](docs/9.md), https://example.org/8\n"
        "```\n5 calendars\n```",
    ],
)
def test_true_claims_pass(facts_tree: Path, capsys: Capture, text: str) -> None:
    document(facts_tree, text)
    assert run(check_doc_facts.main, facts_tree) == 0, errors(capsys)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("There are 3 calendars.", "says '3 calendars', not 2"),
        ("2 calendars as of v0.0.0.", "v0.0.0 is not a claim this check knows"),
        ("Rules V1 to V14.", "says 'V1 to V14', not 17"),
        ("It has schema 1.0.0.", "says 'schema 1.0.0', not 1.1.0"),
        ("2 calendars in 5 countries.", "5 is not a claim this check knows"),
    ],
)
def test_wrong_and_unknown_numbers_exit_1(
    facts_tree: Path, capsys: Capture, text: str, message: str
) -> None:
    document(facts_tree, text)
    assert run(check_doc_facts.main, facts_tree) == 1
    assert errors(capsys) == [f"README.md: line 1: {message}"]


def test_no_claim_at_all_cannot_run(facts_tree: Path) -> None:
    document(facts_tree, "Nothing to count here.")
    assert run(check_doc_facts.main, facts_tree) == 2


def test_a_number_after_the_tables_is_read_on_its_own_line(
    facts_tree: Path, capsys: Capture
) -> None:
    text = f"2 calendars.\n\n{BLOCK_START}\n\n| 99 | 98 |\n\n{BLOCK_END}\n\n5 countries.\n"
    (facts_tree / "README.md").write_text(text, encoding="utf-8")
    assert run(check_doc_facts.main, facts_tree) == 1
    assert errors(capsys) == ["README.md: line 9: 5 is not a claim this check knows"]


@pytest.mark.parametrize("name", ["README.md", "CONTRIBUTING.md", "docs/facts.json"])
def test_doc_facts_missing_file_cannot_run(facts_tree: Path, name: str) -> None:
    (facts_tree / name).unlink()
    assert run(check_doc_facts.main, facts_tree) == 2


# --- check_mojibake.py ----------------------------------------------------------------------

GOOD = "Sao Paulo is written S\u00e3o Paulo, and a dash is \u2014. The euro sign is \u20ac.\n"


@pytest.mark.parametrize(
    "bad",
    [
        "S\u00e3o".encode().decode("latin-1"),
        "\u2014".encode().decode("latin-1"),
        "\u2014".encode().decode("cp1252"),
        "\u221e".encode().decode("latin-1"),
        "\u20ac".encode().decode("cp1252"),
        "\ufffd",
    ],
    ids=["accent", "dash latin-1", "dash cp1252", "infinity", "euro", "replacement"],
)
def test_mojibake_exits_1(tmp_path: Path, capsys: Capture, bad: str) -> None:
    write_texts(tmp_path, {"good.md": GOOD, "docs/bad.md": f"one\n{bad}\n"})
    assert run(check_mojibake.main, tmp_path) == 1
    assert all(line.startswith("docs/bad.md: line 2: holds") for line in errors(capsys))


def test_clean_text_passes(tmp_path: Path) -> None:
    assert run(check_mojibake.main, write_texts(tmp_path, {"good.md": GOOD})) == 0


def test_open_code_block_and_other_encoding_exit_1(tmp_path: Path, capsys: Capture) -> None:
    write_texts(tmp_path, {"a.md": "```\ncode\n"})
    (tmp_path / "b.txt").write_bytes(b"S\xe3o\n")
    assert run(check_mojibake.main, tmp_path) == 1
    assert errors(capsys) == [
        "a.md: $: has 1 code fences: one is never closed",
        "b.txt: byte 1: is not UTF-8",
    ]


@pytest.mark.parametrize(
    "main", [check_mojibake.main, check_author_name.main, check_doc_links.main]
)
def test_outside_git_or_without_files_cannot_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, main: Main
) -> None:
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    assert run(main, tmp_path) == 2
    write_texts(tmp_path, {})
    assert run(main, tmp_path) == 2


# --- check_author_name.py -------------------------------------------------------------------

OLD = check_author_name.OLD_NAME


def test_old_author_name_exits_1(tmp_path: Path, capsys: Capture) -> None:
    write_texts(tmp_path, {
        "a.md": f"one\nOwner: {OLD}\n",
        "docs/b.md": f"@{OLD}\n({OLD}, 2050-01-02)\n",
        "c.py": f'OWNER = "{OLD}"\n',
    })
    assert run(check_author_name.main, tmp_path) == 1
    assert errors(capsys) == [
        "a.md: line 2: holds the author's old name",
        "c.py: line 1: holds the author's old name",
        "docs/b.md: line 1: holds the author's old name",
        "docs/b.md: line 2: holds the author's old name",
    ]


def test_other_words_are_not_the_old_name(tmp_path: Path) -> None:
    text = f"Le P'tit, c{OLD}, {OLD}O, {OLD}_x, {OLD.lower()} and {OLD.title()}\n"
    assert run(check_author_name.main, write_texts(tmp_path, {"a.md": text})) == 0


def test_allowed_file_and_stale_entry(
    tmp_path: Path, capsys: Capture, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert check_author_name.ALLOWED == ()
    write_texts(tmp_path, {"a.md": f"{OLD}\n", "b.md": "none\n"})
    monkeypatch.setattr(check_author_name, "ALLOWED", (("a.md", "Invented reason."),))
    assert run(check_author_name.main, tmp_path) == 0
    entries = (("a.md", "Invented reason."), ("b.md", "Invented reason."))
    monkeypatch.setattr(check_author_name, "ALLOWED", entries)
    assert run(check_author_name.main, tmp_path) == 1
    assert errors(capsys) == ["b.md: $: is in ALLOWED, but does not hold the old name"]


# --- check_doc_links.py ---------------------------------------------------------------------

TARGET = "# The title\n\n## Rule `E1`: a check, run!\n\n## Twice\n\n## Twice\n\n```\n# code\n```\n"


@pytest.mark.parametrize(
    "link",
    [
        "[a](docs/b.md)",
        "[a](docs/b.md#the-title)",
        "[a](docs/b.md#rule-e1-a-check-run)",
        "[a](docs/b.md#twice-1)",
        "[a](docs)",
        "[a](#here)",
        "[a](https://example.org/none#x) and `[a](none.md)`",
        "[ref]: docs/b.md",
    ],
)
def test_good_links_pass(tmp_path: Path, capsys: Capture, link: str) -> None:
    write_texts(tmp_path, {"a.md": f"# Here\n\n{link}\n", "docs/b.md": TARGET})
    assert run(check_doc_links.main, tmp_path) == 0, errors(capsys)


@pytest.mark.parametrize(
    ("link", "message"),
    [
        ("[a](docs/c.md)", "docs/c.md does not exist"),
        ("[a](docs/b.md#code)", "docs/b.md has no heading for #code"),
        ("[a](docs/b.md#twice-2)", "docs/b.md has no heading for #twice-2"),
        ("[a](#there)", "a.md has no heading for #there"),
        ("[a](../outside.md)", "../outside.md leaves the repository"),
        ("[ref]: none.md", "none.md does not exist"),
    ],
)
def test_broken_links_exit_1(tmp_path: Path, capsys: Capture, link: str, message: str) -> None:
    write_texts(tmp_path, {"a.md": f"# Here\n\n{link}\n", "docs/b.md": TARGET})
    assert run(check_doc_links.main, tmp_path) == 1
    assert errors(capsys) == [f"a.md: line 3: {message}"]


# --- check_changelog_order.py ---------------------------------------------------------------


WAITING = "[Unreleased]"


def changelog(root: Path, *headings: str, waiting: str = "- Text.") -> Path:
    """Every heading has a line of text; waiting is the text under Unreleased."""
    text = "# Changelog\n"
    for heading in headings:
        text += f"\n## {heading}\n\n{waiting if heading == WAITING else '- Text.'}\n"
    (root / "CHANGELOG.md").write_text(text, encoding="utf-8")
    return root


@pytest.mark.parametrize(
    "headings",
    [
        [WAITING],
        [WAITING, "[0.10.0] - 2050-01-03", "[0.9.0] - 2050-01-02", "[0.2.0] - 2050-01-02"],
        [WAITING, "[1.0.0] - 2050-01-02"],
    ],
)
def test_changelog_in_order_passes(tmp_path: Path, headings: list[str]) -> None:
    assert run(check_changelog_order.main, changelog(tmp_path, *headings)) == 0
    assert run(check_changelog_order.main, changelog(tmp_path, *headings, waiting="")) == 0


@pytest.mark.parametrize(
    ("headings", "message"),
    [
        (["[0.1.0] - 2050-01-02"], "has 0 '## [Unreleased]' headings, not one"),
        ([WAITING, "[0.1.0] - 2050-01-02", WAITING], "has 2 '## [Unreleased]' headings"),
        (["[0.1.0] - 2050-01-02", WAITING], "line 7: '## [Unreleased]' is not the first section"),
        ([WAITING, "[0.1.0] - 2050-01-02", "[0.2.0] - 2050-01-01"], "0.2.0 is not lower than 0.1.0"),
        ([WAITING, "[0.1.0] - 2050-01-02", "[0.1.0] - 2050-01-01"], "0.1.0 is not lower than 0.1.0"),
        ([WAITING, "[0.2.0] - 2050-01-02", "[0.1.0] - 2050-01-03"], "2050-01-03 is later than"),
        ([WAITING, "[0.1.0] - 2050-13-01"], "2050-13-01 is not a YYYY-MM-DD date"),
        ([WAITING, "[0.1.0] - unreleased"], "unreleased is not a YYYY-MM-DD date"),
        ([WAITING, "[unreleased]"], "is not '## [Unreleased]' or '## [X.Y.Z] - YYYY-MM-DD'"),
    ],
)
def test_changelog_out_of_order_exits_1(
    tmp_path: Path, capsys: Capture, headings: list[str], message: str
) -> None:
    assert run(check_changelog_order.main, changelog(tmp_path, *headings)) == 1
    assert message in capsys.readouterr().err


def test_changelog_without_heading_cannot_run(tmp_path: Path) -> None:
    assert run(check_changelog_order.main, tmp_path) == 2
    assert run(check_changelog_order.main, changelog(tmp_path)) == 2


@pytest.mark.parametrize(
    ("text", "expected"),
    [("", False), ("### Added\n\n### Fixed", False), ("### Added\n\n- A.", True), ("#5 is", True)],
)
def test_headings_alone_say_nothing(tmp_path: Path, text: str, expected: bool) -> None:
    unreleased, released = changelog_sections(changelog(tmp_path, WAITING, waiting=text))
    assert unreleased.has_text is expected
    assert released == []


# --- check_release_claims.py ----------------------------------------------------------------

TRUE = {"file": "a.txt", "contains": "some"}
FALSE = {"file": "a.txt", "contains": "none"}


def claims(root: Path, *items: object, current: object = TRUE, waiting: str = "- Text.") -> Path:
    """Version 0.1.0 is released, and items are the claims of the pending 0.2.0."""
    changelog(root, WAITING, "[0.1.0] - 2050-01-02", waiting=waiting)
    (root / "VERSION").write_text("0.1.0\n", encoding="utf-8")
    (root / "a.txt").write_text("some text\n", encoding="utf-8")
    write(root / "tools/release_claims.json",
          {"0.2.0": list(items), "0.1.0": [current], "0.0.9": [{"file": "gone"}]})
    return root


def test_true_release_claims_pass(tmp_path: Path, capsys: Capture) -> None:
    claims(tmp_path, {"file": "a.txt"}, TRUE, {"file": "a.txt", "absent": "none"})
    assert run(check_release_claims.main, tmp_path) == 0
    assert capsys.readouterr().out == (
        "check_release_claims: OK (0.2.0: 3 claims compared with the files; "
        "0.1.0: 1 claims checked for form only)\n"
    )
    assert run(check_release_claims.main, tmp_path, "0.2.0") == 0
    assert run(check_release_claims.main, tmp_path, "0.0.9") == 1


@pytest.mark.parametrize(
    ("claim", "message"),
    [
        ({"file": "b.txt"}, "b.txt does not exist"),
        ({"file": "b.txt", "absent": "x"}, "b.txt does not exist"),
        ({"file": "a.txt", "contains": "none"}, "a.txt does not contain 'none'"),
        ({"file": "a.txt", "absent": "some"}, "a.txt contains 'some'"),
        ({"file": "a.txt", "contain": "some"}, "is not {file}, {file, contains} or"),
        ({"file": "a.txt", "contains": ""}, "holds a value that is not a non-empty string"),
        ("a.txt", "is not {file}, {file, contains} or"),
    ],
)
@pytest.mark.parametrize("waiting", ["- Text.", ""], ids=["changes wait", "nothing waits"])
def test_false_release_claims_exit_1(
    tmp_path: Path, capsys: Capture, claim: object, message: str, waiting: str
) -> None:
    """The claims of a pending version are always compared with the files."""
    assert run(check_release_claims.main, claims(tmp_path, claim, waiting=waiting)) == 1
    assert f"$['0.2.0'][0]: {message}" in capsys.readouterr().err


def test_claims_of_the_current_version_are_compared_only_while_nothing_waits(
    tmp_path: Path, capsys: Capture
) -> None:
    claims(tmp_path, TRUE, current=FALSE)
    assert run(check_release_claims.main, tmp_path) == 0
    claims(tmp_path, TRUE, current=FALSE, waiting="### Added")
    assert run(check_release_claims.main, tmp_path) == 1
    assert errors(capsys) == [
        "tools/release_claims.json: $['0.1.0'][0]: a.txt does not contain 'none'"
    ]
    claims(tmp_path, TRUE, current="a.txt")
    assert run(check_release_claims.main, tmp_path) == 1, "the form is always checked"


def test_version_without_claims_exits_1(tmp_path: Path, capsys: Capture) -> None:
    assert run(check_release_claims.main, claims(tmp_path)) == 1
    assert run(check_release_claims.main, claims(tmp_path, TRUE), "9.9.9") == 1
    capsys.readouterr()
    write(tmp_path / "tools/release_claims.json", {"0.2.0": [TRUE], "next": [TRUE]})
    assert run(check_release_claims.main, tmp_path) == 1
    assert errors(capsys) == [
        "tools/release_claims.json: $: the key 'next' is not X.Y.Z",
        "tools/release_claims.json: $['0.1.0']: holds no claim",
    ]
    (tmp_path / "VERSION").write_text("0.0.0\n", encoding="utf-8")
    write(tmp_path / "tools/release_claims.json", {})
    assert run(check_release_claims.main, tmp_path) == 1


def test_release_claims_cannot_run(tmp_path: Path) -> None:
    claims(tmp_path, TRUE)
    (tmp_path / "CHANGELOG.md").unlink()
    assert run(check_release_claims.main, tmp_path) == 2
    (tmp_path / "tools/release_claims.json").write_text("[]", encoding="utf-8")
    assert run(check_release_claims.main, tmp_path) == 2
    claims(tmp_path, TRUE)
    (tmp_path / "VERSION").write_text("one\n", encoding="utf-8")
    assert run(check_release_claims.main, tmp_path) == 2


# --- check_rules_refs.py --------------------------------------------------------------------

INDEX = "| Rule | Meaning |\n| --- | --- |\n| [E1](a.md#x) | One |\n| H6b | Two |\n"


@pytest.mark.parametrize(
    "text", ["E1, H6b and sc/E1", "4217/H7, fc/H99 and ec/H7", "HE1, E1x and SHA-E9 are not rules"]
)
def test_resolved_citations_pass(tmp_path: Path, capsys: Capture, text: str) -> None:
    write_texts(tmp_path, {"docs/rules.md": INDEX, "docs/a.md": text, "README.md": "E9"})
    assert run(check_rules_refs.main, tmp_path) == 0, errors(capsys)


@pytest.mark.parametrize(
    ("name", "text", "message"),
    [
        ("docs/a.md", "see E2", "E2 is not in docs/rules.md"),
        ("CONTRIBUTING.md", "see sc/H7", "sc/H7 is not in docs/rules.md"),
        ("scripts/a.sh", "# H6c", "H6c is not in docs/rules.md"),
        ("docs/a.md", "see zz/E1", "zz/E1: unknown repository"),
    ],
)
def test_unresolved_citations_exit_1(
    tmp_path: Path, capsys: Capture, name: str, text: str, message: str
) -> None:
    write_texts(tmp_path, {"docs/rules.md": INDEX, name: f"{text}\n"})
    assert run(check_rules_refs.main, tmp_path) == 1
    assert errors(capsys) == [f"{name}: line 1: {message}"]


def test_a_rule_with_two_rows_exits_1(tmp_path: Path) -> None:
    write_texts(tmp_path, {"docs/rules.md": INDEX + "| E1 | Again |\n"})
    assert run(check_rules_refs.main, tmp_path) == 1


def test_rules_index_missing_or_empty_cannot_run(tmp_path: Path) -> None:
    write_texts(tmp_path, {"docs/a.md": "E1"})
    assert run(check_rules_refs.main, tmp_path) == 2
    (tmp_path / "docs/rules.md").write_text("# Rules\n", encoding="utf-8")
    assert run(check_rules_refs.main, tmp_path) == 2


# --- this repository ------------------------------------------------------------------------


@pytest.mark.parametrize(
    "main",
    [check_doc_facts.main, check_mojibake.main, check_author_name.main, check_doc_links.main,
     check_changelog_order.main, check_release_claims.main, check_rules_refs.main],
)
def test_repository_passes(main: Main) -> None:
    assert main([]) == 0
    assert update_facts.main(["--check"]) == 0


def test_every_released_version_has_claims() -> None:
    _, sections = changelog_sections(ROOT)
    released = [section.version for section in sections]
    others = set(read(ROOT / "tools/release_claims.json")) - set(released)
    assert set(released) <= set(read(ROOT / "tools/release_claims.json"))
    assert all((parse_version(v) or ()) > sections[0].key for v in others), "a pending version"

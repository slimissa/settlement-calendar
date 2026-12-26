"""JP-BOJNET: the days on which the Bank of Japan's payment and bond system does not run."""

from __future__ import annotations

import pytest
from reference import ROOT, OutOfRange, ask, built_calendars, is_business_day

CALENDAR = built_calendars()["JP-BOJNET"]


@pytest.mark.parametrize("day", ["2026-01-02", "2026-05-06", "2026-09-22", "2027-03-22"])
def test_closed_days(day: str) -> None:
    assert ask(CALENDAR, day) == (False, False, "published")


def test_every_date_cites_the_bank_of_japan() -> None:
    assert {c["source_url"] for c in CALENDAR["closures"]} == {
        "https://www.boj.or.jp/en/about/outline/holi.htm"
    }


def test_every_span_cites_the_rules_that_name_its_days() -> None:
    """One sentence of the rules covers funds and bonds (ADR 0008, D48)."""
    for span in CALENDAR["verification"]["coverage"]["sources"]:
        urls = {document["source_url"] for document in span["documents"]}
        assert "https://www5.boj.or.jp/bojnet/saisoku/01/1index.htm" in urls
    notes = (ROOT / "docs/source-notes.md").read_text(encoding="utf-8")
    assert "日銀ネットは、日本銀行の営業日に運行します。" in notes


def test_range() -> None:
    assert CALENDAR["generation_range"] == ["2026-01-01", "2099-12-31"]
    assert is_business_day(CALENDAR, "2026-01-05")
    with pytest.raises(OutOfRange):
        ask(CALENDAR, "2025-12-31")

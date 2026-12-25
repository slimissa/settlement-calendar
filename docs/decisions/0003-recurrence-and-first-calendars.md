# ADR 0003: recurrence, and the first calendars

- **Status:** Accepted
- **Date:** 2026-12-24
- **Decided by:** Le P'tit

## Context

Session S1a adds the first six calendars: `EUTA`, `NYFD`, `US-FEDWIRE-FUNDS`, `US-FEDWIRE-SECURITIES`, `USGS`
and `US-SIFMA-SETTLEMENT`. Their authorities publish a few years at a time, and bonds run for thirty. This
record says how standing rules fill the years that are not listed, how far each calendar reaches, and what to
do where an authority's text does not settle a question.

It completes ADR 0001 and ADR 0002, and replaces none of their decisions. Schema 1.0.0 does not change.

## Decisions

### D15: rules fill unlisted years, and check listed ones

`calendars/<id>.json` holds the rules and the dates read in the authority's documents. `tools/build.py` adds
the generated dates to `settlement_calendar.json`.

- In a `rule_derived` span, each generated date becomes an entry with `evidence: rule_derived`,
  `predicted: true` and the citation of the rule.
- In a `published` span, the rules check the list. A generated date missing from the list, or a listed closure
  that no rule generates, fails the build. The check applies only to calendars that have rules.
- In a `predicted` or `unpublished` span, nothing is generated. **Amended by D27 in
  [ADR 0005](0005-city-calendars-and-predictions.md)** for `predicted` spans.

[Recurrence rules](../recurrence_rules.md) describes the engine.

**Why:** a rule and a list that disagree mean that the authority changed something or that somebody misread
it. Letting one of the two win in silence would hide that.

### D16: `US-FEDWIRE-FUNDS` ends on 2027-12-31

The Federal Reserve plans to open the Fedwire Funds Service on Sundays and on weekday holidays in 2028 or 2029
([Board, 9 October 2025](https://www.federalreserve.gov/newsevents/pressreleases/files/other20251009a1.pdf)).
It has not published the date ([source notes](../source-notes.md#fedwire-funds-after-2027)). The last coverage span carries `recheck_date: 2027-06-30`. When the Reserve
Banks publish the date, a second dated `weekend` entry is added and the range is extended. No date is invented
before that.

**Why:** after 2027 the calendar would answer "closed" on days that may be open. Past the end of the range it
raises instead (D4).

### D17: SIFMA has two calendars

`USGS` is what the FpML code means: a day is closed when SIFMA recommends a full close for **trading**.
`US-SIFMA-SETTLEMENT` is about **settlement**. The id was accepted by control on 2026-12-24.

A full trading close does not prove that nothing settles. The closures of `US-SIFMA-SETTLEMENT` therefore come
in three groups:

| Group | What the documents say | `evidence` | Cited to |
| --- | --- | --- | --- |
| 1 | SIFMA says that the day is not a good settlement day | `published` | SIFMA |
| 2 | The Reserve Banks are closed, so Fedwire Securities does not open | `published` | the Reserve Banks |
| 3 | SIFMA recommends a full close, the Reserve Banks are open, and no document speaks about settlement | `unconfirmed`, with a `recheck_date` | SIFMA |

SIFMA's early closes are not recorded here, because SIFMA says that they do not move the closing time for
settlements.

What each document says is in the source notes, for
[Good Friday 2026](../source-notes.md#good-friday-2026-trading-and-settlement-differ) and for
[the days of group 3](../source-notes.md#full-closes-on-days-when-the-reserve-banks-are-open).

**Why:** on 2026-04-03 SIFMA recommended an early close for trading and no settlement. One calendar cannot hold
both answers, because rule V7 refuses an early close on a closed day. Group 3 counts as closed, with a flag
(D6), until a document settles it.

### D18: a closing day on a weekend

A closing day that the authority lists on a weekend is recorded on that date when the authority says that the
system is closed **that day**, as the European Central Bank does for TARGET. When the authority says that a
Saturday holiday is not observed, as the Reserve Banks do, there is no entry, and the calendar's `note` says
so. [Two dates of 2028](../source-notes.md#a-holiday-on-a-saturday) show the difference.

**Why:** the record follows the authority's own words. The answer to `is_business_day` is the same either way.

### D19: calendars with a standing rule run to 2060-12-31

**The date is replaced by D25 in [ADR 0005](0005-city-calendars-and-predictions.md):** the range now ends on 2099-12-31.

This covers `EUTA`, `NYFD` and `US-FEDWIRE-SECURITIES`. The years after the authority's list are
`rule_derived`. The end is one value in each calendar file, and no code depends on it.

- A rule cannot know a holiday created later. Every answer therefore carries the evidence of its span, for
  open days too ([query semantics](../query_semantics.md)).
- Every `published` span that reaches the end of its list carries `recheck_date: 2027-12-15`, so the list is
  read again each year.

**Why:** a 30-year bond needs dates that far, and D4 would raise without them. A long range must not hide an
old list, so the list has its own recheck date.

### D20: tentative means what the authority wrote

A date that the authority marks as tentative is recorded as `tentative`, even when the reason it gives looks
like a mistake. The case is `USGS` on 2028-02-21: SIFMA's U.S. list makes it subject to confirmation by the
Bank of Japan. The calendar's `note` says that the Reserve Banks list the same day as a holiday
([source notes](../source-notes.md#presidents-day-2028-a-mark-that-names-another-country)).

**Why:** the registry records what the authority says, and leaves the doubt visible. Correcting an authority
is guessing.

## Consequences

- The built file holds more dates than the files in `calendars/`. `tools/validate.py` checks both, and
  `docs/facts.json` counts the built file.
- A change in an authority's list turns the build red until the rules, or the range they cover, are corrected.
- `US-FEDWIRE-FUNDS`, `USGS` and `US-SIFMA-SETTLEMENT` cannot serve a long bond schedule. They raise at the end
  of their range.

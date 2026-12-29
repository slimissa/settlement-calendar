# ADR 0011: currencies, the audit of the reference libraries, and announcements

- **Status:** Accepted
- **Date:** 2026-12-29
- **Decided by:** Le P'tit

## Context

Three things around this registry moved at the end of 2026:

- **iso4217 2.0 changed what "active" means.** In 1.9.7, `XXX` (no currency), `XTS` (testing) and gold were outside the
  active list, so the check of currencies refused them. In 2.0 they are active, as they are in the standard. The check
  would then accept a calendar that settles in no currency, and nothing would turn red.
- **The reference libraries came with a lock of their own** (D55, in [ADR 0010](0010-divergence.md)). It was audited on
  every push, like the lock of the gate. A vulnerability in a library that no user installs could then stop a release.
- **Another registry vendors this one.** fin-conventions has a copy of `settlement_calendar.json` since its v0.4.0, and its
  gate depends on the dates.

## Decisions

### D62: a calendar settles money that circulates

`tools/check_currency_codes.py` asks for `status` `active` and `classification` `circulating` in the snapshot of iso4217. A
code with another classification, such as a fund, a metal or a code for tests, is an error that names the classification.

**Why:** a payment system settles a currency that people hold. The status alone does not say that any more, and a check that
gets looser when a pin moves gives no sign of it. The tests read the bad codes from the real snapshot, so each new pin
tries them again.

### D63: the reference libraries are audited every day, and not on a push

`constraints-divergence.txt` is audited in `scheduled-checks.yml` and not in `validate.yml`. A vulnerability opens an issue
and blocks nothing. `constraints.txt` is audited in both, and blocks. H9, in
[the release pattern](../RELEASE_PATTERN.md#h9-every-lockfile-is-audited-on-every-push), says so.

**Why:** no user installs these libraries, and the gate does not run them. Stopping a correction of a date for them would
protect nobody.

### D64: a change of dates is announced before it is released

Before a release that changes a date or an evidence in any calendar, the maintainer tells the registries of
`tools/consumers.json`: which calendars, which dates, and on which day the release comes.
[The verification contract](../VERIFICATION_CONTRACT.md) says how. It holds for a
feast, for SIFMA and for Japan alike. No tool checks it.

**Why:** a registry that vendors this data has gates that depend on it. A date that changes without a word turns them red on a
day that nobody chose.

### D65: phase S4 is several sessions

| Session | Delivers | Release |
| --- | --- | --- |
| X-sc | true statements, current pins, the audit | none |
| S4a | a yes or no and the steps in Python; the JavaScript wrapper | none |
| S4b | the Go and Rust wrappers, `rust-verify.yml`, the strict comparison of the four | 0.6.0 |
| S4c | exports, `setcal`, the confidence export, the schema audit | none |
| S4d and after | the calendars of Tier 2, a few currencies in each session | 1.0.0 after the last one |

The exit gate of S4 does not change. The items that qlf-sentinel adds to its client contract are declared during S4, once
it has their wording.

**Why:** one session could not deliver three wrappers, the exports and nine currencies, and be checked.

## Consequences

- A currency that stops circulating upstream turns the gate red when the pin moves, and not before.
- The daily workflow is the only place where a vulnerability of the reference libraries shows.
- A release that changes a date needs a message first. The person who releases must remember it.

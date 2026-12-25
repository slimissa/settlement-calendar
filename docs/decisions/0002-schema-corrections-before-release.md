# ADR 0002: schema corrections before the first release

- **Status:** Accepted
- **Date:** 2026-12-23
- **Decided by:** Le P'tit

## Context

Session S0a wrote schema 1.0.0 and left open questions. Nothing is released yet, so the schema can
still change under the number 1.0.0. After release 0.1.0 it cannot.

This record completes ADR 0001 and replaces none of its decisions:

| Decision here | Completes, in ADR 0001 |
| --- | --- |
| D11 | D3 and D8, for `authority.mic` |
| D12 | D6 and D7, and the "Names shared with exchange-calendar" table |
| D13 | D9, for item CC-1 of the client contract |
| D14 | D7, which carries `covers_to` |

## Decisions

### D11: a MIC is live when it is `ACTIVE` or `UPDATED` (control directive DIR-003)

`tools/check_mic_codes.py` accepts both and refuses `EXPIRED`. A `last_update_date` in the future is not
an error.

**Why:** ISO 10383 marks a MIC `UPDATED` when its record changed since the last publication. The market
is still there. Refusing the status would turn the build red whenever a record is edited.

### D12: `scope` on ad hoc entries, and `special_openings`

- An `ad_hoc_closures` entry with `status` `early_close` or `delayed_open` has a `scope`, `trading` or
  `settlement`. A `closed` entry has none, because a closed day is closed for both.
- A new required list, `special_openings`, holds the weekend days on which the calendar operates by
  exception. It may be empty.
- A special opening whose `evidence` is `predicted`, `tentative` or `unconfirmed` does not open the day:
  the answer stays closed, with a flag. `published` and `rule_derived` openings do open it.
- `can_settle_at` takes an optional `kind`, and never picks one for the caller.
- `tools/validate.py` gains three rules. V15: an ad hoc early close does not repeat one planned
  in `early_closes`. V16: operating hours have a length. V17: a special opening falls on a weekend day.
  V5, V6 and V7 cover the new list, and V7 now lets no other entry share a date that `closures` or
  `ad_hoc_closures` closes in full.
- `meta.project` is an https URL, as in iso4217 and fin-conventions.

**Why:** without a scope, an ad hoc early close says nothing about settlement, so every settlement query
on that day would have to fail. Some systems that close at weekends have working Saturdays. Adding the
list after release 0.2.0 would change what `is_business_day` answers for data already in use. A doubtful
opening follows the reason of D6: a payment planned for a closed day fails, and one planned a day early does
not.

### D13: the release manifest carries the checksums

`registry_release.json` lists the SHA-256 and the size of every shipped file. There is no
`checksums.json`.

**Amended by D21 and D22 in [ADR 0004](0004-shared-structure.md):** the format, and who writes it.

**Why:** a second list of the same hashes could disagree with the first, and a reader could not tell
which one is right.

### D14: no check for old years in URLs before S5

There is no `check_stale_year_urls.py`. `tools/check_expiring_sources.py` checks `covers_to` instead.

**Why:** a standing decision keeps its URL. The European Central Bank's decision of 2000 on the TARGET
calendar has an old year in its address and is still in force, so the check would fail on correct data.
`covers_to` answers the real question, which is how far a document reaches.

## New names

| Here | exchange-calendar at `v2.44.0` |
| --- | --- |
| `scope`, in `ad_hoc_closures` | no equivalent |
| `special_openings` | no equivalent list. Its `special_session` status (line 211) marks a session outside the usual days, inside its list of holidays. Here an opening is never stored among closures |
| `status` of a special opening, always `open` | no equivalent value |

## Consequences

- A calendar file written for S0a's schema needs `special_openings`, and a `scope` on its ad hoc early
  closes and delayed opens. No such file exists.
- After release 0.1.0, a new required field needs a new schema version.

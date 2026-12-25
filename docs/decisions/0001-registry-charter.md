# ADR 0001: registry charter

- **Status:** Accepted
- **Date:** 2026-12-23
- **Decided by:** Le P'tit

## Context

settlement-calendar records when money and securities can move: the dated operating calendars of
payment systems, securities settlement systems and market associations. This record sets the choices
that every later session builds on, and says where schema 1.0.0 departs from `docs/DESIGN.md`.

Labels such as DIR-002-1 name the maintainer's control directives. Their content is written out here.

## Decisions

### D1: a separate registry, sibling of exchange-calendar

It copies exchange-calendar's tooling and never shares code with it.

**Why:** a trading day is not a settlement day, and the two come from different authorities. Shared code
would tie the releases of two registries together.

### D2: four wrappers, one fixture, and joint calendars computed

Python, JavaScript, Go and Rust, compared by one cross-language fixture. A joint calendar is computed
from its members and never stored.

**Why:** one fixture proves that the four agree. A stored joint calendar could drift from its members.

### D3: calendar ids (DIR-002-1, DIR-003-1, DIR-003-2)

- `calendar_id` is the FpML business-centre code where the calendar is **exactly** what that code means.
  `fpml_business_center` then repeats it.
- Any other calendar gets a registry id, `<scope>-<system>`, and `fpml_business_center: null`.
- `scope` is an ISO 3166-1 alpha-2 code; `EU` for Eurosystem infrastructures, such as `EU-T2S`; or
  `INTL` for global infrastructures, such as `INTL-CLS-JPY`.
- A suffix on an FpML code is never used, because it implies a mapping that does not exist.
- **A released id is never renamed.**

The ids for the United States:

| `calendar_id` | `fpml_business_center` | Calendar |
| --- | --- | --- |
| `NYFD` | `NYFD` | Federal Reserve Banks holiday schedule |
| `US-FEDWIRE-FUNDS` | null | Fedwire Funds operating days |
| `US-FEDWIRE-SECURITIES` | null | Fedwire Securities operating days |
| `USGS` | `USGS` | SIFMA US recommendations |

`USNY` is not created. Which authority publishes New York bank holidays is a research item.

**City and system calendars are different records.** `GBLO` and `JPTO` are FpML's cities, London and
Tokyo. They are not CHAPS or BOJ-NET, which become `GB-CHAPS` and `JP-BOJNET`. A city code exists only
when an authority publishes that city's bank-holiday calendar, and it is researched before the system
calendar. The sourcing rule for city calendars gets its own ADR before session S1b.

**Why:** an id is a promise about meaning. Consumers join on it, so a wrong mapping or a rename breaks
them silently. Rules V13 and V14 in `tools/validate.py` enforce the shape.

### D4: a date outside `generation_range` raises an error

**Why:** answering "business day" for a date nobody has checked is the worst silent error a calendar can
make.

### D5: rules generate dates at build time

Consumers read dates and never run rules.

**Why:** four implementations of Easter or of weekend observance could disagree. One build cannot.

### D6: doubtful closures count as closed, with a flag

This covers `evidence` `predicted`, `tentative` and `unconfirmed`.

**Extended by D38 in [ADR 0007](0007-answers-and-python-wrapper.md):** open days have the flag too.

**Why:** a payment planned for a closed day fails, and one planned a day early does not. The flag leaves
the choice to the caller.

### D7: exchange-calendar's late changes are here from schema 1.0.0

- `is_business_day` (a date) and `can_settle_at` (a datetime) are separate functions
- `covers_to` for each source document
- dated weekends, operating hours and cut-offs
- the prediction fields `predicted_reason`, `predicted_as_of` and `prediction_confidence`
- `verification.hours`

**Why:** each was added to exchange-calendar after release, at the cost of a migration.

### D8: traceability to real-world texts decides (Le P'tit, 2026-12-22)

A data decision is accepted only if it keeps traceability to real-world texts as high as possible and
preserves trust in them.

**Why:** a value nobody can trace to its source cannot be checked, however plausible it is.

### D9: qlf-sentinel's client contract, and no `health.json` (DIR-001-A)

The registry meets the contract in qlf-sentinel's `docs/client-contract.md`. Item CC-2, the vendoring
metadata, is met in session S0a: each `tools/<sibling>_snapshot.meta.json` has a `meta` object with
`source`, `source_version`, `vendored_at`, `review_by` and `refresh_cadence`. The other items come in
S0b. There is no `health.json`, and a QLF manifest only once a written spec exists.

**Why:** the contract is written down and qlf-sentinel detects it, so meeting it can be checked.
`health.json` had no such definition.

### D10: Rust dependencies, from session S4c

The Rust wrapper commits its `Cargo.lock`, and a daily scheduled job runs `cargo audit`.

**Why:** an advisory can appear on a day when nobody pushes. The lock file makes the audited versions
the ones that were tested.

## Where the planning documents disagreed

The design, the roadmap and the first session brief disagreed on the points below. Schema 1.0.0
follows the decision column.

| # | The documents said | Decision for schema 1.0.0 | Reason |
| --- | --- | --- | --- |
| C1 | Closure `status` has 4 values in the design and 5 in the roadmap, which adds `predicted` | 5 values, in the field `evidence` (C2) | D7 |
| C2 | `status` means evidence on a closure, but `closed` or `early_close` on an ad hoc closure | `status` and `predicted` are exchange-calendar's fields, with its meanings. A new field, `evidence`, says how the date is known (DIR-002-4) | In exchange-calendar 2.44.0 `status` is `closed`, `early_close`, `delayed_open` or `special_session`. Adding evidence values to it would make "an early close, unconfirmed" impossible to record |
| C3 | `recheck_date` is required only for `unconfirmed` and `tentative` | Also required for `predicted` | Phase S7 must be able to check that no predicted date is older than its recheck date |
| C4 | Every `effective_from` list is strictly increasing | True for `weekend`, for `operating_hours`, and for `cutoffs` within one `kind` and `day_type`. Not for `rules` | Many rules start on one date: TARGET's closing days share theirs |
| C5 | Weekend `days: ["SAT","SUN"]` | `weekend_days`, integers from 0 = Monday to 6 = Sunday, 0 to 7 items | exchange-calendar's name and numbering. Its "exactly 2" would block a seven-day system |
| C6 | `generation_range` with `.from` and `.to` | An array, `[start, end]` | exchange-calendar's shape |
| C7 | `country`, `currency` | `country_code`, alpha-2 or null, and `currencies`, an array that may be empty | T2S settles more than one currency. Changing the type after 0.2.0 would break fin-conventions |
| C8 | No way to cross midnight | `open_day_offset`, `close_day_offset` and `day_offset` | Fedwire's day opens at 9:00 pm ET the evening before. exchange-calendar's schema backlog lists the same kind of gap |
| C9 | `source` | `source_title`, `source_url` and `checked_on` | exchange-calendar's names in `verification.hours` |
| C10 | `health.json` in S0 and S10; phases S0 to S6 in the design | Dropped (D9). The phases are the roadmap's, S0 to S11 | One contract and one phase list |
| C11 | Vendor iso4217 and iso3166 only, with the meta keys `source_repo` and `source_tag` | Also iso10383, and the CC-2 `meta` object | `authority.mic` needs iso10383, and qlf-sentinel reads CC-2 |
| C12 | exchange-calendar's `verification.basis` has the value `BLOCKED.md` | `curated` instead | `BLOCKED.md` does not exist here before S5 |
| C13 | `all_open` and `any_open` | `is_business_day(ids, date, mode)` | One function with a mode, separate from `can_settle_at` (D7) |
| C14 | Ids `USNY-FEDWIRE-FUNDS` and `USNY-FEDWIRE-SEC` | The table in D3 | DIR-002-1: `USNY` is the city of New York, not a payment system |
| C15 | exchange-calendar marks a prediction with a " (predicted)" suffix on `name` | No suffix, only the field | exchange-calendar retires the suffix in its version 3 (its ADR 0016, R7) |

## `predicted` and `evidence`

`predicted: true` means that the date was derived from a rule or a precedent, and that no notice for
that year has been read. This is exchange-calendar's meaning (its ADR 0016, R1). `evidence` adds what
that flag cannot say. The schema enforces the last column.

| `evidence` | Meaning | `predicted` must be |
| --- | --- | --- |
| `published` | The authority's own list names the date | `false` |
| `rule_derived` | The authority's own standing rule, applied to a year it has not listed | `true` |
| `predicted` | Computed or taken from a precedent, with no such rule | `true` |
| `tentative` | The authority published it and calls it provisional | `false` |
| `unconfirmed` | The authority's document has not been read, or does not settle the point | either |

## Names shared with exchange-calendar

Line numbers are those of `schema.json` in exchange-calendar at `v2.44.0`.

| Here | Line there | Difference |
| --- | --- | --- |
| `generation_range` | 130 | none |
| `country_code` | 74 | may be null here |
| `timezone` | 601 | checked against the system's IANA list, not by a pattern |
| `weekend_days` | 606 | 0 to 7 items, inside a dated list |
| `fetcher_status` | 120 | none |
| `ad_hoc_closures` | 7 | adds `delayed_open`, evidence and a full citation |
| `name`, in a dated entry | 198 | no " (predicted)" suffix (C15) |
| `status`, in a dated entry | 211 | no `special_session` |
| `predicted` | 202 | always required |
| `early_close_time` | 193 | none |
| `delayed_open_time` | 188 | none |
| `rule` | 399 | same seven values |
| `month`, `day`, `weekday`, `n`, `offset_days` | 380, 366, 422, 385, 395 | refused on a rule that does not use them; `n: 5` is the fifth occurrence only |
| `effective_from`, in a rule | 375 | always required, as there |
| `open`, `close`, in `operating_hours` | 538, 543 | with day offsets (C8) |
| `source_title`, `source_url`, `checked_on` | 830, 834, 790 | https only, and used on every value |
| `verification` | 659 | `coverage` and `hours` are required |
| `class` | 671 | same four values |
| `basis` | 663 | `curated` replaces `BLOCKED.md` (C12) |
| `last_checked`, `reference_note` | 867, 871 | none |
| `coverage`, with `from`, `to` and `sources` | 679, 682, 717, 692 | closed: no free-form keys |
| `from`, `to` and `source`, in a span | 695, 703, 699 | none |
| `unconfirmed`, `contradicted_by`, `recheck_date`, in a span | 680 | named only in a description there; typed here |
| `hours` | 728 | covers `operating_hours` and `cutoffs`, through `applies_to`; may be empty |
| `effective_from`, `status`, `verified_from`, `recheck_date`, in `hours` | 805, 838, 845, 822 | no `schema_limited` |
| `note`, in `hours` and on the calendar | 814, 653 | always present, may be null |

`evidence` and `currencies` have no exchange-calendar equivalent. Neither do `calendar_id`,
`fpml_business_center`, `kind`, `authority`, `rules.effective_to`, `scope`, `cutoffs`, `documents`,
`covers_to`, the day offsets and the three prediction fields.

## What this supersedes in the design

`docs/DESIGN.md` is the design of 21 November 2026 with its ids amended. It is kept as written. These
parts no longer apply:

| Section of the design | Replaced by |
| --- | --- |
| Three findings, item 3: tentative data maps onto `unconfirmed` | `evidence: tentative` is its own value (C1, C2) |
| Scope: joint calendars, and cut-offs "revisit in S5" | `is_business_day` (C13); hours and cut-offs come in S6 |
| Data model: `currency`, `country`, `weekend` days, `cutoffs` per day type only | C5, C7 and C8; `cutoffs` also have a `kind` |
| Rules and closures: `status` with four values | `status` and `evidence` (C1, C2) |
| Joint calendars: `all_open`, `any_open` | `is_business_day(ids, date, mode)` (C13) |
| Place in the ecosystem: vendors iso4217, iso3166 and FpML; used by fin-conventions F2 | iso10383 too (C11); fin-conventions uses it from its phase F3 |
| API: `cutoff`, `early_close` and the other functions | `docs/query_semantics.md` for the functions it lists |
| Initial coverage: `GBLO` and `JPTO` as payment calendars, and the phase numbers | D3; phases S0 to S11 (C10) |
| Phases: S0 to S6 | Phases S0 to S11 (C10) |
| Decisions for you, items 2, 3 and 5 | D3, D4 and D9 |

## Consequences

- The schema refuses unknown fields, so a new field needs a new schema version.
- After release 0.2.0, a change to an id, a field name or a query meaning breaks fin-conventions. It is
  reported before it is planned.
- A session that cannot trace a value records it as `unconfirmed` with a recheck date. It does not guess.
- A change to any decision above needs a new ADR that names the one it replaces.

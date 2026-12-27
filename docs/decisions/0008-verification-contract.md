# ADR 0008: what a calendar says about its own verification

- **Status:** Accepted
- **Date:** 2026-12-26
- **Decided by:** Le P'tit

## Context

Every calendar carries a `verification` object. Until this record its class, its basis, its day and its note were typed
by hand, and were the same in all eleven calendars. Nothing would have noticed if one of them became false. The next
phases will change them: a comparison with a reference library in S3, and fetchers in S5.

A field that says how sure we are must itself be checked. This record says which part of `verification` is computed,
which part a person writes, and what proves both.

After it, the eleven calendars still have the class `single_source`. That is the truth until they are compared with a
reference library.

It replaces no other decision. It answers a limitation of `JP-BOJNET` with a better source (D48).

## Decisions

### D44: the class is derived, never typed

`tools/derive_verification.py` writes `class`, `basis`, `last_checked` and `reference_note` in every file of
`calendars/`. `coverage` and `hours` are the work of a person, and the tool never changes them. The first row that fits
decides:

| `fetcher_status` | Compared with a reference | `class` | `basis` |
| --- | --- | --- | --- |
| `ci_unreachable` | yes or no | `ci_unreachable` | `ci_network` |
| any other | yes | `reference_compared` | `divergence_report` |
| `implemented` | no | `source_verified` | `fetcher:implemented` |
| `blocked` or `none` | no | `single_source` | `curated` |

- These are the rules of exchange-calendar. The classes are kinds of evidence, not a ranking.
- `reference_note` is a sentence that the tool writes. For `single_source` it names the years that have a ground truth
  typed by hand, read from the names of the files in `tests/ground_truth/`.
- `last_checked` is the day the classes were derived, one day for all files. It is not the day a source was read:
  `checked_on` says that.
- There is no clock in the tool, so it needs `--date` to write. When no class, basis or note changed it writes nothing,
  unless `--all` is given. When one changed it writes every file, so that there is still one day.

**Why:** a field that is typed stays the same when the facts change. A field that is computed cannot.

### D45: where a comparison is recorded

`tools/reference_comparisons.json` lists the calendars that are compared, each with the library and its version. It is
empty today. The divergence tool of phase S3 will fill it. A missing file is an error, and so is an id that is not a
calendar.

Since [ADR 0010](0010-divergence.md), `make divergence` writes it, and it has all twelve calendars.

**Why:** "nobody compared this calendar" and "the list was lost" must not look the same.

### D46: what `check_verification.py` proves

It computes class and basis from a table of its own, which it does not import from the other tool. Then it checks every
calendar, in `calendars/` and in the full form of the built file:

| Rule | It fails when |
| --- | --- |
| K1 | `class` or `basis` is not that of the table |
| K2 | `last_checked` differs between files, or is after today |
| K3 | a document that a dated entry, a rule or the weekend cites is not among the documents of the coverage |
| K4 | a `published` entry cites a document that is not in its own span, or whose `covers_to` is before the entry's date |
| K5 | a `published` span ends after the latest `covers_to` of its documents |
| K6 | the dates of a span's `unconfirmed` are not exactly those of its `unconfirmed` entries |
| K7 | one URL has two titles or two `checked_on` in the registry |
| K8 | a `recheck_date` is more than 549 days after the `checked_on` of the newest document behind it |

**Why:** with one table, one mistake would write a wrong class and then approve it. K3 to K7 compare what a person wrote
in `coverage` with the dates themselves. K8 stops a doubt from being parked far away.

D54, in [ADR 0009](0009-tunisia.md), widens K4 to every dated entry, and K8 to spans for which nothing is published.

### D47: a source is read again within 18 months

`tools/check_stale_verifications.py` fails when a document that still speaks for the future was last read more than 549
days ago, and warns 60 days before. A document whose `covers_to` has passed is history, and is skipped. The check runs in
the gate and every day.

**Why:** an authority can change a page without a word. exchange-calendar uses the same number of days.

### D48: BOJ-NET is one calendar, with one source for its days

The Bank of Japan's rules for the users of BOJ-NET say in one sentence that the system runs on the business days of the
Bank. `JP-BOJNET` keeps its id and holds one set of days, for funds and for government bonds.

- The Bank may still close or open its bond services alone on a given day (its regulations on the book-entry system,
  Article 4, paragraph 2). That would be an ad hoc entry, not a second calendar.
- The hours of the services differ on some days. They belong to session S6.

**Why:** the sentence is about the whole system. Two calendars with the same days could only grow apart by mistake.

### D49: the wrapper shows it

`registry.calendar(id)` has one more field, `verification`, with `verification_class`, `basis`, `last_checked` and
`note`. An unknown class or basis raises `InvalidData` when the file is loaded.

**Why:** the class is about a calendar, and `evidence` in an answer is about a date. A reader who sees both can tell
them apart. `class` is a word that Python keeps for itself, so the field has a longer name.

## Consequences

- A new calendar is written without the four fields of D44. The tool adds them.
- A change of `fetcher_status`, a comparison or a new ground truth changes a class or a note, and the gate asks for the
  tool to be run again.
- [The verification contract](../VERIFICATION_CONTRACT.md) says all this to a reader, and how to read a source again when its time has come.

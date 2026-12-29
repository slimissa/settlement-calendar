# Verification contract

Every calendar has a `verification` object that says how it is verified. This page says what it means, and what to do
when a source must be read again. [ADR 0008](decisions/0008-verification-contract.md) has the decisions and their
reasons.

**`last_checked` is not the day a source was read.** It is the day the classes were derived, and it is the same in every
calendar. The day a document was read is `checked_on`, beside each citation.

## The four classes

`tools/derive_verification.py` computes the class. Nobody types it.

| `class` | What it says |
| --- | --- |
| `single_source` | A person read the authority's documents, and nothing else is compared with the dates |
| `source_verified` | A program reads the authority's own page and compares the dates with it |
| `reference_compared` | The dates are compared with those of a reference library |
| `ci_unreachable` | A program that reads the authority's page exists, and the checks of this repository cannot reach that page |

What they do not say:

- They are kinds of evidence, not a ranking.
- `single_source` does not mean that a calendar has one document. It can cite several, all read by a person.
- `reference_compared` says that somebody looked, not that the two agree. A library can be wrong too. When they agree on a
  year that no authority has published, both apply the same rule, and that proves nothing. [DIVERGENCE.md](DIVERGENCE.md)
  has every disagreement, and says what the comparison cannot prove.
- `ci_unreachable` hides a comparison, if there is one.
- No class says that a date is right. Read the source that the date cites.

`basis` names what the class rests on, and `reference_note` says it in a sentence. For a `single_source` calendar the note
names the years whose closed weekdays were also typed by hand from the authority's page, apart from the calendar. For a
`reference_compared` calendar it names the libraries.

## Class and evidence

| | About | Where | Example |
| --- | --- | --- | --- |
| `class` | a calendar | `verification.class` | `GBLO` is `reference_compared` |
| `evidence` | a date | each entry, each span and every answer | 2050-06-01 in `GBLO` is `predicted` |

In Python, `registry.calendar(id).verification` gives the first, and `evidence` in an answer the second.

A calendar of any class can hold published dates and predicted ones. To decide whether to trust an answer, read its
`evidence` first.

## What is checked

| Program | It fails when |
| --- | --- |
| `derive_verification.py --check` | a class, a basis or a note is not what it computes |
| `check_verification.py` | a calendar says something of its sources that its dates contradict: the eight rules K1 to K8 of ADR 0008, with K4 and K8 as [ADR 0009](decisions/0009-tunisia.md) widens them |
| `check_divergence.py` | a disagreement with a library has no verdict, or the dates are no longer those that were compared (D58, in [ADR 0010](decisions/0010-divergence.md)) |
| `check_stale_verifications.py` | a document that still speaks for the future was last read more than 549 days ago |
| `check_recheck_dates.py` | the day by which a doubt must be looked at again has passed |
| `check_expiring_sources.py` | no document of a calendar speaks for today |

Two of the rules decide where a date may cite its source, and how long a doubt may wait:

- **K4:** every date cites a document that its own period lists, whatever its evidence. A `published` date also needs one
  that still speaks on that day.
- **K8:** a `recheck_date` is at most 549 days after the newest document behind it was read. A period for which nothing is
  published has no document, so there the days count from `last_checked`.

The last three also run every day, and open an issue when they fail. Each prints a warning before its day.

## How to read a source again

1. **See what is due.** The check names the calendar or the document. This shows what comes next, for any day:

   ```
   python3 tools/check_recheck_dates.py --today YYYY-MM-DD
   python3 tools/check_stale_verifications.py --today YYYY-MM-DD
   ```

2. **Read the document** at its `source_url`. If the site blocks access, do not look for a way around it. Open the page in
   Firefox, save it as a PDF, and keep the exact URL and the day, as [CONTRIBUTING.md](../CONTRIBUTING.md) says. If the
   page has moved, the new address is a new document: put it in the place of the old one.
3. **Change the fields** of the outcome below. In every outcome, `checked_on` becomes the day you read the document,
   **everywhere its URL stands**: in the dates, the rules, the weekend and the coverage of every calendar that cites it.
   `check_verification.py` names a place that you missed.
4. **Regenerate and run the gate,** as [CONTRIBUTING.md](../CONTRIBUTING.md#regenerate) says. It starts with
   `make divergence`, because a date that changed is not the one that was compared. A ground truth is never corrected from
   a calendar: read the page.

| Outcome | What else changes |
| --- | --- |
| Nothing changed | A `recheck_date` that has come moves to the next day on which there will be something to read, at most 549 days later. The one of the span and those of its entries are separate |
| A doubt is settled | The entry becomes `published`, loses its `recheck_date` and cites the document that settles it. If the day turns out to be open, remove the entry. Take the day out of `unconfirmed` in its span |
| A date moved | Correct the entry and its citation. If it is a predicted date, the old one goes into `tools/prediction_exceptions.json` and the new one is typed (D32, in [ADR 0005](decisions/0005-city-calendars-and-predictions.md)). A rule that no longer holds gets an `effective_to`, and a new rule starts after it |
| A new year was published | Type its dates with their citation, move the end of the `published` span and the start of the next one, and set the document's new `covers_to` in every span of the calendar. Remove the exceptions of that year from `tools/prediction_exceptions.json`. Type its ground truth in `tests/ground_truth/` from the page, before the calendar if you can |

When a released answer changes, `CHANGELOG.md` says which day, from what to what, and why, and
[the registries that copy this one are told first](#announce-a-change-before-its-release).

When a reading has something to report beyond these fields, such as two documents that disagree or a page that is gone,
write it in `docs/verifications/<date>.md`, in a folder that the first such report creates.

## Announce a change before its release

Other registries copy this data, and their gates depend on it. A date that changes without a word turns them red on a day
that nobody chose. So before a release that changes a date or an evidence in any calendar, tell them (D64, in
[ADR 0011](decisions/0011-currencies-audit-and-announcements.md)). It is the same step for a feast that is confirmed, for a new
list of SIFMA, and for a holiday that Japan moves.

1. **List what changes:** each calendar, each date, and what it was and becomes. It is what `CHANGELOG.md` has under
   `## [Unreleased]`.
2. **Choose the day of the release.** No delay is fixed. A feast leaves a day or two.
3. **Open an issue** in the repository of each registry in [`tools/consumers.json`](../tools/consumers.json), with the list and
   the day.
4. **Release on that day,** and not before.

**No tool checks this.** The person who releases must remember it.

## How to confirm a feast

A lunar feast is confirmed a day or two before it, so `TN-SGMT` is read again four times in 2027. The `recheck_date` of
each feast says when.

| Feast of 2027 | Read again by | Weekdays in doubt |
| --- | --- | --- |
| Eid al-Fitr | 9 March | 9 to 12 March |
| Eid al-Adha | 13 May | 17 and 18 May |
| Islamic New Year | 7 June | 7 June |
| Mawlid | 12 August | none: 14 August is a Saturday, and 13 August is closed in any case |

1. **By that day, read both lists again,** the exchange's and the depository's: an authority may have corrected its dates.
   Change `checked_on` everywhere, also in `docs/divergence_triage.json`.
2. **After the feast, take two bulletins of the exchange,** the last one before it and the first one after it. The difference
   of their numbers is the number of sessions. Weekdays without a session were closed.
3. **Settle each day.** A day that was closed becomes `published` and loses its `recheck_date`. Its bulletins become documents
   of the span. A day that turned out to be open loses its entry. Take the settled days out of `unconfirmed`, and leave a
   disagreement between the lists in `contradicted_by`. The `recheck_date` of the span moves to that of the next feast in it.
4. **For the Islamic New Year,** 6 and 7 June are a span of their own. Once 7 June is known, that span becomes `published`. If
   7 June was closed, type it as a closure.
5. If the proof is not there yet on the `recheck_date`, move the date to the first working day after the feast.
6. **Correct the ground truth** in `tests/ground_truth/` from the pages, never from the calendar: the closed weekdays, and the
   evidence of each.
7. **Correct what repeats the days in words:** the `note` of the calendar, [source notes](source-notes.md), the limitations in
   [README.md](../README.md), and `tests/test_tn_sgmt_closures.py`, which has the answer of each disputed day.
8. **Run `make divergence`.** The library may now disagree on another day, or agree where it did not. It names each verdict
   that is missing, and each one in `docs/divergence_triage.json` that is no longer needed. Write or remove them, and run it
   again until it passes. A day that is settled can no longer be `unpublished`: `python3 tools/check_divergence.py` says
   which verdict must change, most often to `library_error`, with the bulletins as its sources.
9. **Regenerate and run the gate,** [as CONTRIBUTING.md says](../CONTRIBUTING.md#regenerate). Say in `CHANGELOG.md` which
   answer changed.
10. **[Announce the change](#announce-a-change-before-its-release),** then release.

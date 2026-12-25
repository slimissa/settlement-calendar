# ADR 0005: city calendars, predictions, and a horizon of 2099

- **Status:** Accepted
- **Date:** 2026-12-25
- **Decided by:** Le P'tit, with control for D25, D28, D30 and D31

## Context

The first six calendars follow one system or one association each. A city calendar such as `GBLO` or `JPTO` says
when **banks** are closed, and a public-holiday law does not always say that. Its later years also rest on
something weaker than a standing rule: a proclamation can move a London holiday, and two Tokyo holidays are
announced one year at a time.

This record says what a city calendar rests on, how later years are computed and marked, and how far each calendar
reaches. It also opens the schema, now 1.1.0, to benchmark calendars. Every file that was valid under schema 1.0.0
stays valid.

It replaces the number in D19 and amends the third point of D15, both in
[ADR 0003](0003-recurrence-and-first-calendars.md). It replaces no other decision.

## Decisions

### D25: the horizon is 2099-12-31

Calendars with a standing rule run to 2099-12-31: `EUTA`, `NYFD` and `US-FEDWIRE-SECURITIES`. So do `GBLO`, `JPTO`
and `JP-BOJNET`, with `predicted` dates. Calendars that rest on yearly publications keep the end of what is
published. The rest of D19 stands.

**Why:** a 50-year swap agreed today reaches about 2076, and D4 would raise after 2060.

### D26: a city calendar rests on a text that closes banks

A public-holiday law alone is not enough.

| Calendar | The text that closes banks | The list of dates |
| --- | --- | --- |
| `GBLO` | Banking and Financial Dealings Act 1971. Section 1(4): nobody can be made to pay on a bank holiday | GOV.UK, England and Wales |
| `JPTO` | Order for Enforcement of the Banking Act, Article 5: the holidays of the national holiday Act, 31 December to 3 January, and Saturdays | Cabinet Office of Japan |

**Corrected on 2026-12-25, in session S1c.** Section 3(1) of the Act of 1971 makes Saturday a non-business day for bills
of exchange only. The weekend of `GBLO` is therefore cited to the Bank of England's CHAPS page. CHAPS opening on a
weekend day would not by itself open `GBLO`: banks could still be closed to their customers. That would need a
decision of its own.

**Why:** a shop, a school and a bank can close on different days. What matters here is whether a bank must pay.

### D27: dates after the authority's list are predicted

They are computed, and have `evidence: predicted`, never `rule_derived`.

- `tools/predict.py` is a library with one predictor for London, one for New York and one for Tokyo, in a table by
  `calendar_id`.
- In a `predicted` span, `tools/build.py` asks the calendar's predictor. With no predictor, nothing is generated.
  This amends the third point of D15.
- Each entry has `predicted: true`, `predicted_reason`, `predicted_as_of`, `prediction_confidence`, the citation of
  the text it rests on, and the `recheck_date` of its span. `predicted_as_of` is a constant, never the clock.
- No predicted date is typed in `calendars/`.

**Why:** a royal proclamation can move a London date or add one, as in 2022 and 2023. Two Tokyo holidays are
equinoxes, announced each February for the next year. A standing rule promises more than that, so the two must not
look the same.

### D28: `GB-CHAPS` ends on 2028-12-31

Its last span has `recheck_date: 2027-06-30`.

**Why:** the Bank of England proposes to settle on one weekend day and on certain bank holidays, not before 2029,
and has decided nothing. Past 2028 the calendar would answer "closed" on days that may be open. This is the
reasoning of D16.

### D29: the Tokyo calendars start on 2026-01-01

This covers `JPTO` and `JP-BOJNET`. Earlier years come with the history, in session S9.

**Why:** the two lists that were read hold 2026 and 2027 only, and no year is filled without its document.

### D30: a kind for benchmark calendars

`kind: benchmark_publication` is for the days on which a benchmark has a rate.

- A date is the day the rate is **for**, not the day it is published. The delay between the two belongs to
  fin-conventions.
- The id is `<scope>-<ADMINISTRATOR>-<BENCHMARK>`, such as `US-NYFED-SOFR`, and `fpml_business_center` is null.
  Rule V13 checks both.
- There is no data yet.
- There is no SOFR rate for 2026-04-03. The rate for Thursday 2 April covers the days to Monday 6 April
  ([statement of 12 March 2026](https://www.newyorkfed.org/markets/opolicy/operating_policy_260312a),
  [the rates of that week](https://markets.newyorkfed.org/api/rates/secured/sofr/search.json?startDate=2026-04-01&endDate=2026-04-07)).
  The question was open when this record was written, and was closed the same day.

**Why:** a benchmark can have no rate on a day when payments settle, so it is neither a payment calendar nor a
banking one.

### D31: `USNY` holds the days that two sources share

The calendar holds the days that are on the State of New York's list **and** on which the New York Reserve Bank does
not operate. Lincoln's Birthday and Election Day are therefore not in it.

- In the years that the State has listed, 2025 to 2027, `evidence` is `published`: the State names the date, and
  marks the two days on which the Reserve Bank is open.
- After the list, dates are `predicted`.
- The weekend is cited to the Reserve Banks' page, as in `NYFD`: the calendar holds only days on which the New York
  Reserve Bank does not operate, and New York law does not close banks on Sundays.

**Why:** New York law lets banks close, and never makes them. The State's list alone would close Lincoln's Birthday
and Election Day, when the Reserve Bank is open.

### D32: a predicted date can be withdrawn

An authority can move a predicted date, as in London in 2022. Then:

- The new date is typed in `calendars/`, with the authority's citation.
- The old date goes into `tools/prediction_exceptions.json`, with `calendar_id`, `date`, `reason`, `source_title`,
  `source_url` and `checked_on`. The predictor no longer gives it.
- An exception that matches no predicted date fails the build, so it has to go when the year moves to the published
  list.

**Why:** without it, the old date would stay closed, and nobody could correct it before the authority lists the whole
year.

## Consequences

- An answer in a `predicted` span is worth less than one in a `published` span, for open days as well: a holiday
  that is created later is missing. Every answer carries the evidence of its span (D19).
- The list of an authority is read again each year, by the `recheck_date` of its span. The year it adds moves from
  `predicted` to `published`.

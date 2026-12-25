# Query semantics

What each question to the registry means, whatever the language of the wrapper. Schema 1.1.0
carries the data for all of it. Every function below is **specified here, implemented from S1c**.

Decision numbers D4 and D6 refer to [ADR 0001](decisions/0001-registry-charter.md), D12 to
[ADR 0002](decisions/0002-schema-corrections-before-release.md), and D19 to
[ADR 0003](decisions/0003-recurrence-and-first-calendars.md).

## Rules for every function

- **Out of range raises (D4).** A date outside `generation_range` raises an error. In a joint query it
  raises if the date is outside the range of *any* member, even when another member alone would
  settle the answer.
- **Unknown ids raise.** So does an empty list of ids.
- **No local clock.** Every date and time comes from the caller.
- **Doubt is visible (D6).** A closure whose `evidence` is `predicted`, `tentative` or `unconfirmed`
  counts as closed, and the result carries a flag. `published` and `rule_derived` closures carry no
  flag; the closure record still says which one it is.
- **Every answer says how its day is known (D19).** The result carries the `evidence` of the coverage span
  that holds the date, for open days as well as closed ones. A rule cannot know a holiday created after it
  was written, so "open" in a `rule_derived` span is worth less than "open" in a `published` one. In a
  joint query the result carries it for each member. *Specified here, implemented from S1c.*
- **Joint calendars are computed, never stored.**

## `is_business_day(ids, date, mode)`

*Specified here, implemented from S1c.*

A question about a date only. It never looks at hours or cut-offs.

A date is a business day on one calendar when all three hold:

1. it is in `special_openings` with `evidence` `published` or `rule_derived`, or its weekday is not in the
   `weekend_days` of the `weekend` entry in force on that date, which is the one with the latest
   `effective_from` on or before it;
2. it is not in `closures`;
3. it is not in `ad_hoc_closures` with `status: closed`.

| `mode` | True when the date is a business day on |
| --- | --- |
| `all` (default) | every member |
| `any` | at least one member |

- A date in `special_openings` whose `evidence` is `published` or `rule_derived` **is** a business day,
  although its weekday is in `weekend_days` (D12).
- When that `evidence` is `predicted`, `tentative` or `unconfirmed`, the date **is not** a business day,
  and the result carries the same flag as a doubtful closure. Doubt always gives the cautious answer.
- An ad hoc `delayed_open` or `early_close` day **is** a business day.
- A day in `early_closes` **is** a business day, whatever its scope.
- A closure that falls on a weekend day changes nothing: the day was already closed.

## `can_settle_at(id, datetime, kind=None)`

*Specified here, implemented from S1c. Cut-off data arrives in S6; until then every call raises.*

Whether an instruction given at that moment can still settle on its business day, using `cutoffs`.

- The datetime must carry a UTC offset. One without an offset raises, because the calendar's time zone
  must not be assumed.
- It raises when the calendar has no cut-off data for that date. It never guesses, and it never falls
  back to `operating_hours`.
- `kind` is `customer`, `interbank` or `securities`. With it, the answer uses that cut-off, and the call
  raises if the calendar has none of that kind on that date. Without it, the call answers only if
  exactly one kind applies on that date, and raises otherwise.
- The cut-offs with `day_type: early_close` apply on days in `early_closes` with `scope: settlement`,
  and those with `day_type: regular` on the other business days.
- An entry with `scope: trading`, in `early_closes` or in `ad_hoc_closures`, never changes a settlement
  answer.
- An ad hoc `early_close` with `scope: settlement` raises, because no standing cut-off can be assumed
  for that day. An ad hoc `delayed_open` uses the `regular` cut-off: it moves the start of the day, not
  its end.
- `day_offset` places a cut-off on the calendar day before (-1), of (0) or after (1) its business day.

## `business_days_between(ids, start, end)`

*Specified here, implemented from S1c.*

The number of business days from `start`, included, to `end`, excluded.

| Case | Result |
| --- | --- |
| `start` before `end` | the count, from 0 up |
| `start` equal to `end` | 0 |
| `start` after `end` | raises |

Both dates must be inside `generation_range`, `end` included, although `end` is not counted.

## Operating hours

A day with no `operating_hours` entry in force is **unknown, not closed**. An empty list says that the
hours have not been recorded, and nothing about whether the system operates.

`open_day_offset: -1` means that the business day opens on the calendar day before it.
`close_day_offset: 1` means that it closes on the calendar day after it.

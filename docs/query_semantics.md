# Query semantics

What each question to the registry means, whatever the language of the wrapper. Schema 1.1.0
carries the data for all of it. Each function below says when it arrives.

Decision numbers D4 and D6 refer to [ADR 0001](decisions/0001-registry-charter.md), D12 to
[ADR 0002](decisions/0002-schema-corrections-before-release.md), D19 to
[ADR 0003](decisions/0003-recurrence-and-first-calendars.md), and D38 and D43 to
[ADR 0007](decisions/0007-answers-and-python-wrapper.md).

[`tests/fixtures/queries/`](../tests/fixtures/queries) holds questions and whole answers, typed by hand from this page. A
wrapper in any language must give the same ones.

## Rules for every function

- **Out of range raises (D4).** A date outside `generation_range` raises an error. In a joint query it
  raises if the date is outside the range of *any* member, even when another member alone would
  settle the answer.
- **An unpublished day raises.** That is a date in a coverage span whose evidence is `unpublished`, for any member. The
  ranges of all members are looked at first.
- **Unknown ids raise.** So does an empty list of ids. A repeated id counts once.
- **No local clock.** Every date and time comes from the caller.
- **Doubt gives the cautious answer (D6).** A closure whose `evidence` is `tentative`, `predicted` or `unconfirmed`
  counts as closed, and a special opening with one of these does not open the day.
- **Joint calendars are computed, never stored.**

## What a calendar says about itself

*In the Python wrapper: `registry.calendar(id)`.*

A calendar has a name, a kind, an authority, a range and a verification: its class, what the class rests on, the day it was
computed, and a note. The class is about the calendar, and never changes an answer. How well a date is known is the
`evidence` of the answer. [The verification contract](VERIFICATION_CONTRACT.md) says what each class means (D49, in
[ADR 0008](decisions/0008-verification-contract.md)).

An unknown class or basis is an error in the file, and raises when it is read.

## `is_business_day(ids, date, mode)`

*In the Python wrapper.*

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
- When that `evidence` is `tentative`, `predicted` or `unconfirmed`, the date **is not** a business day.
- An ad hoc `delayed_open` or `early_close` day **is** a business day.
- A day in `early_closes` **is** a business day, whatever its scope.
- A closure that falls on a weekend day changes nothing: the day was already closed.

## How well an answer is known

The rule of D38. The values of `evidence`, from the strongest to the weakest: `published`, `rule_derived`, `tentative`,
`predicted`, `unconfirmed`.

### One calendar, one date

The answer has four parts: `open`, `evidence`, `coverage` and `causes`. `coverage` is the evidence of the coverage span
that holds the date (D19).

| The date is | `causes` | `evidence` |
| --- | --- | --- |
| open, and no list opens it | none | that of the span |
| open by a special opening that is `published` or `rule_derived` | that opening | that of the opening |
| closed | every reason that closes it: the weekend, a closure, an ad hoc entry with `status: closed` | the strongest among the causes |

- The weekend has no evidence of its own, so it takes that of the span. A closure and an ad hoc closure have their own,
  which goes before that of the span.
- A doubtful special opening does not open its weekend day. It **replaces** the weekend as a cause, with its own
  evidence, so the doubt is visible.
- A special opening that is not doubtful removes the weekend as a cause. If a closure closes that day all the same, the
  closure is the only cause.
- An ad hoc `delayed_open` or `early_close`, and an entry of `early_closes`, change neither `open` nor `evidence`, and are
  not causes.
- The causes are in this order: the weekend or the special opening, the closure, the ad hoc closure.

Each cause has its `kind` (`weekend`, `closure`, `ad_hoc_closure` or `special_opening`), its `name`, its `evidence` and its
source. A weekend has no name. A predicted cause has its reason and its confidence.

### Several calendars

| `mode` | The joint answer is | `evidence` |
| --- | --- | --- |
| `all` | open | the weakest among all members |
| `all` | closed | the strongest among the closed members |
| `any` | open | the strongest among the open members |
| `any` | closed | the weakest among all members |

The joint answer has `open` and `evidence`, and the whole answer of each member, in the order asked. With one calendar it
is that of the calendar, in both modes.

### Doubt

An answer is `doubtful` when its `evidence` is `tentative`, `predicted` or `unconfirmed`, for an open day too. It is
computed, never stored. "Open" in London in 2050 is a prediction: a holiday can be created before then.

## `business_days_between(ids, start, end, mode)`

*In the Python wrapper.*

The number of business days from `start`, included, to `end`, excluded. `mode` is that of `is_business_day`.

| Case | Result |
| --- | --- |
| `start` before `end` | the count, from 0 up |
| `start` equal to `end` | 0 |
| `start` after `end` | raises |

Both dates must be inside `generation_range`, `end` included, although `end` is not counted.

- **Evidence:** the weakest among the joint answers of the days looked at, closed days included. Those are the days from
  `start` to the day before `end`.
- With no day to look at, the `evidence` is null and the count is not doubtful.
- An `unpublished` day among the days looked at raises. `end` is not one of them.

## Steps from one business day to another

The rule of D43. A step chooses a day by counting business days, and nothing else. A roll, such as Modified Following,
is a convention, and belongs to fin-conventions.

- `date` may be a closed day, except for a step of 0.
- **Evidence:** the weakest among the joint answers of the days looked at. Those are the days after `date`, up to and
  including the result, or the same going back. `date` itself is not looked at, except for a step of 0.
- `date` outside the range of any member raises. So does a step that would go past it: nothing is extrapolated.
- An `unpublished` day on the way raises.

The answer has the `date` it reaches, its `evidence` and whether it is `doubtful`.

## `next_business_day(ids, date, mode)`

*Specified here, implemented from S4.*

The first business day strictly after `date`.

## `previous_business_day(ids, date, mode)`

*Specified here, implemented from S4.*

The first business day strictly before `date`.

## `add_business_days(ids, date, n, mode)`

*Specified here, implemented from S4.*

| `n` | Result |
| --- | --- |
| above 0 | the n-th business day strictly after `date` |
| below 0 | the same number of business days, strictly before `date` |
| 0 | `date` itself when it is a business day. When it is not, raises: choosing another day would be a roll |

## `can_settle_at(id, datetime, kind=None)`

*In the Python wrapper, where every call raises: the cut-off data arrives in S6.*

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

## Operating hours

A day with no `operating_hours` entry in force is **unknown, not closed**. An empty list says that the
hours have not been recorded, and nothing about whether the system operates.

`open_day_offset: -1` means that the business day opens on the calendar day before it.
`close_day_offset: 1` means that it closes on the calendar day after it.

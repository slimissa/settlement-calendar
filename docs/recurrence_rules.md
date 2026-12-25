# Recurrence rules

A standing rule of an authority, such as "closed on Good Friday", is written once in `rules`. The build turns
it into dates. Consumers read the dates and never run a rule (D5, in
[ADR 0001](decisions/0001-registry-charter.md)). The engine is `tools/recurrence.py`, and
[ADR 0003](decisions/0003-recurrence-and-first-calendars.md) gives the reasons (D15).

## What a rule does, by span

The `evidence` of each span in `verification.coverage` decides:

| Span | The build |
| --- | --- |
| `rule_derived` | adds each date the rules give, with `evidence: rule_derived`, `predicted: true` and the citation of the rule |
| `published` | compares the rules with the authority's list, and adds nothing |
| `predicted` | adds the dates that `tools/predict.py` gives, if it has a predictor for the calendar. See below |
| `unpublished` | does nothing |

The build fails, and names the entry, when:

- a rule gives a date that a `published` span does not list, or lists with another time or scope
- a `published` span lists a closure that no rule gives
- a date is typed in a `rule_derived` span, and a rule gives it too
- two rules of one calendar give the same date
- a date is typed in a `predicted` span, and it is the predictor that gives the dates of that span
- an exception withdraws a date that nothing predicts

This differs from exchange-calendar, where an explicit date silently wins over a rule. Here a disagreement
means that the authority changed something, or that somebody misread it. Both need a person.

A calendar with no rules is not compared with anything. In a calendar with rules, `closures` is compared only
if a rule has `status: closed`, and `early_closes` only if a rule has `status: early_close`.
`ad_hoc_closures` and `special_openings` are never compared: no rule produces them. A doubtful closure that the
rules do not give can be typed in a `rule_derived` span, and is kept.

## Predicted dates are not rules

Some calendars have a list for a year or two and no standing rule that is certain to hold after it. Their later
dates come from `tools/predict.py`, which has its own predictor for each city (D27, in
[ADR 0005](decisions/0005-city-calendars-and-predictions.md)). A predicted entry says so: `evidence: predicted`, a
reason, a confidence, the day of the prediction and a `recheck_date`.

| Calendars | Date | `prediction_confidence` |
| --- | --- | --- |
| `GBLO` | The two bank holidays of May, which a proclamation can move | `medium` |
| `GBLO` | The other six, each on its substitute weekday when it falls on a weekend | `high` |
| `USNY` | The eleven days that the State lists and on which the Reserve Bank is closed | `high` |
| `JPTO`, `JP-BOJNET` | A day that the national holiday Act fixes, and 31 December to 3 January | `high` |
| `JPTO`, `JP-BOJNET` | An equinox, and a date that depends on one | `medium` |
| `JPTO`, `JP-BOJNET` | The same, when the computed equinox is less than 30 minutes from midnight in Japan | `low` |

The equinoxes are computed in whole numbers, for 1980 to 2099. `tests/test_predict.py` computes them again with an
astronomical method, and both give the same day every time.

### When the authority changes a predicted year

- **It adds a day.** Type the date in `calendars/`, with the authority's citation.
- **It moves a day.** Type the new date, and withdraw the old one in `tools/prediction_exceptions.json`, with
  `calendar_id`, `date`, `reason`, `source_title`, `source_url` and `checked_on` (D32).
- **It publishes the whole year.** Type the list, move the year to the `published` span, and remove its exceptions.
  The build fails until they are gone, because an exception must match a predicted date.

An exception is about one date of one calendar. A change to a Tokyo holiday needs one for `JPTO` and one for
`JP-BOJNET`, and one more for each substitute that depended on it.

## The seven rule types

The weekend is Saturday and Sunday in this table.

| `rule` | Fields | Gives |
| --- | --- | --- |
| `fixed_date` | `month`, `day` | the date itself, on any weekday |
| `fixed_with_weekend_adjustment` | `month`, `day` | Saturday moves to the Friday before, Sunday to the Monday after |
| `fixed_with_sunday_observance` | `month`, `day` | Sunday moves to the Monday after; a Saturday gives no date |
| `fixed_with_thursday_observance` | `month`, `day` | Friday moves to the Thursday before, Sunday to Wednesday to the Thursday after; a Saturday stays |
| `nth_weekday` | `month`, `weekday`, `n` | the nth such weekday; no date when `n` is 5 and the month has four |
| `last_weekday` | `month`, `weekday` | the last such weekday |
| `easter_offset` | `offset_days` | that many days from Western Easter Sunday; Good Friday is -2 |

- **29 February** gives no date in a common year. A day no year has, such as 31 April, is an error.
- **Easter** is computed in whole numbers, with the anonymous Gregorian algorithm. The tests compare it with a
  second method, written from the church's tables, for every year from 1583 to 4099.
- **No rule adjusts for another weekend,** such as Friday and Saturday. A calendar that needs it must first
  extend the engine.

`tests/test_properties.py` checks what must hold for any rule: for example, a span cut in two gives the same dates
as the whole span, and no rule moves a holiday further than this table says. The gate tries the same examples
every time, and a weekly workflow tries many more, at random.

## The edges

- `effective_from` and `effective_to` are both inclusive. They apply to the date the rule gives, after it has
  moved, and not to the holiday it comes from.
- A moved date can fall in another year. 1 January 2028 is a Saturday, so the weekend adjustment gives
  31 December 2027. The engine asks the years next to a span too, then keeps the dates inside the span.

## Which file each tool reads

| Tool | Reads |
| --- | --- |
| `tools/validate.py` | both: `calendars/` and the built `settlement_calendar.json`, expanded ([format](built_format.md)) |
| `tools/update_facts.py` | the built file, expanded, so the generated dates are counted |
| `tools/check_recheck_dates.py` | `calendars/`; a generated date has no `recheck_date`, and a predicted one has that of its span |
| `tools/gen_sentinel_sources.py` | `calendars/`; a generated date has the citation of its rule, and a predicted one that of a document of its span |

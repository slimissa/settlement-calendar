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
| `predicted`, `unpublished` | does nothing |

The build fails, and names the entry, when:

- a rule gives a date that a `published` span does not list, or lists with another time or scope
- a `published` span lists a closure that no rule gives
- a date is typed in a `rule_derived` span, and a rule gives it too
- two rules of one calendar give the same date

This differs from exchange-calendar, where an explicit date silently wins over a rule. Here a disagreement
means that the authority changed something, or that somebody misread it. Both need a person.

A calendar with no rules is not compared with anything. In a calendar with rules, `closures` is compared only
if a rule has `status: closed`, and `early_closes` only if a rule has `status: early_close`.
`ad_hoc_closures` and `special_openings` are never compared: no rule produces them. A doubtful closure that the
rules do not give can be typed in a `rule_derived` span, and is kept.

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
| `tools/validate.py` | both: `calendars/` and the built `settlement_calendar.json` |
| `tools/update_facts.py` | the built file, so the generated dates are counted |
| `tools/check_recheck_dates.py` | `calendars/`; a generated date carries no `recheck_date` |
| `tools/gen_sentinel_sources.py` | `calendars/`; a generated date carries the citation of its rule |

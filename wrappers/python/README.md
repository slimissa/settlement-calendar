# settlement-calendar for Python

Ask whether money and securities can move on a day, and how well that is known. The data is in the package: it needs no
network, no other package, and never reads the clock.

## Install

It needs Python 3.12 or later. It is not on PyPI yet.

```
pip install "git+https://github.com/slimissa/settlement-calendar@v0.2.0#subdirectory=wrappers/python"
```

## Ask

```python
>>> import settlement_calendar
>>> registry = settlement_calendar.load()
>>> if registry.is_business_day(["EUTA", "NYFD"], "2027-03-25"):
...     print("TARGET and the Federal Reserve Banks are both open")
TARGET and the Federal Reserve Banks are both open

```

An answer is true when the day is a business day. It also says why it is closed, and how well that is known:

```python
>>> answer = registry.is_business_day("EUTA", "2027-03-26")
>>> bool(answer), answer.evidence
(False, 'published')
>>> cause = answer.members[0].causes[0]
>>> cause.name, cause.source.title
('Good Friday', 'ECB public holidays')

```

Far ahead, an answer can be a prediction, for an open day too:

```python
>>> answer = registry.is_business_day("GBLO", "2050-06-01")
>>> answer.open, answer.evidence, answer.doubtful
(True, 'predicted', True)

```

Count the business days between two dates. The first is included and the last is not:

```python
>>> count = registry.business_days_between(["EUTA", "NYFD"], "2027-01-01", "2028-01-01")
>>> count.days, count.evidence
(250, 'published')

```

A date outside the range of a calendar raises an error. It never gives a guess:

```python
>>> registry.is_business_day("EUTA", "2100-01-01")
Traceback (most recent call last):
    ...
settlement_calendar.OutOfRange: EUTA: 2100-01-01 is outside the range, 2025-01-01 to 2099-12-31

```

Ask how a calendar is verified. That is about the calendar, and `evidence` is about a date:

```python
>>> verification = registry.calendar("EUTA").verification
>>> verification.verification_class, verification.basis
('single_source', 'curated')
>>> verification.note
'No reference library is compared. The closed weekdays of 2026 and 2027 are checked against a ground truth typed by hand.'

```

## What there is

| Call | Answer |
| --- | --- |
| `load(path=None)` | a `Registry`, from the data in the package or from another built file |
| `registry.version`, `registry.calendar_ids` | the release of the data, and its calendars |
| `registry.calendar(id)` | a `Calendar`: name, kind, authority, country, currencies, time zone, first and last day, and how it is verified |
| `registry.is_business_day(ids, date, mode="all")` | an `Answer` |
| `registry.business_days_between(ids, start, end, mode="all")` | a `DayCount` |
| `registry.can_settle_at(id, moment, kind=None)` | always raises `NoCutoffData`: the cut-off times are not recorded yet |

- `ids` is one id, or several in a list. `mode` is `"all"` when every calendar must be open, and `"any"` when one is enough.
- A date is a `datetime.date` or a `YYYY-MM-DD` string. A `datetime` is refused, because its day depends on a time zone.
- `evidence` is one of `published`, `rule_derived`, `tentative`, `predicted` and `unconfirmed`, from the strongest to the
  weakest. `doubtful` is true for the last three.
- A `Verification` has `verification_class`, `basis`, `last_checked` and `note`.
  [The verification contract](https://github.com/slimissa/settlement-calendar/blob/main/docs/VERIFICATION_CONTRACT.md) says
  what each class means. `last_checked` is the day the class was computed, not the day a source was read.
- Every error of the registry is a `SettlementCalendarError`: `UnknownCalendar`, `OutOfRange`, `Unpublished`,
  `NoCutoffData`, `UnsupportedFormat` or `InvalidData`. A wrong type is a `TypeError`, and a wrong value a `ValueError`.

It does not move a date to the next business day, and does not roll one, as Modified Following does.

[Query semantics](https://github.com/slimissa/settlement-calendar/blob/main/docs/query_semantics.md) says exactly what each
answer means. The data and the package are under the Apache License 2.0.

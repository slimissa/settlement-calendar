# ADR 0007: what an answer says, and the Python wrapper

- **Status:** Accepted
- **Date:** 2026-12-25
- **Decided by:** Le P'tit, with control for the joint rule and the flag on open days of D38, for D41 and for D43

## Context

From version 0.2.0 on, the registry answers questions. A yes or a no is not enough: some days are on an authority's
list, some follow a rule, and some are predictions for 2090. An answer must say which one it is, and say it in the same
way for one calendar, for several, and for a count. fin-conventions builds its date rolls and schedules on these
answers, so what they mean becomes a promise with the first release that gives them.

This record extends the flag of D6, in [ADR 0001](0001-registry-charter.md), to open days, and the evidence of D19, in
[ADR 0003](0003-recurrence-and-first-calendars.md), to a whole answer. It replaces the list of functions in
`docs/DESIGN.md`. It replaces no other decision.

## Decisions

### D38: every answer has an evidence

From the strongest to the weakest: `published`, `rule_derived`, `tentative`, `predicted`, `unconfirmed`.

[Query semantics](../query_semantics.md#how-well-an-answer-is-known) has the whole rule. In short:

- An open day has the evidence of its span, or of the special opening that opens it.
- A closed day has the strongest evidence among the reasons that close it. Every reason is in the answer.
- A joint answer has the weakest evidence of all its members when it needs all of them, and the strongest of the
  members that settle it when one is enough.
- A count of days has the weakest evidence among the days it looked at.
- `doubtful` is computed from the evidence, for an open day too.

**Why:** one good reason is enough to close a day, so a rumour beside a published list adds no doubt. An open day needs
every reason to be absent, so it is worth no more than the weakest thing it rests on. "Open" in London in 2050 is a
prediction, and the reader must see it.

### D39: the Python wrapper

`wrappers/python/` is a package with the import name `settlement_calendar`. It uses the standard library only, on Python
3.12, and shares no code with `tools/`.

- `load(path=None)` gives a `Registry`. There is no global state, no network and no clock.
- `bool(answer)` is `answer.open`, and `bool(count)` is `count.days != 0`.
- A string is one id, never its characters. A repeated id counts once.
- A `datetime` where a date is asked raises `TypeError`, although Python makes it a kind of `date`: its day depends on
  a time zone that the call does not name.
- An error in one calendar of the file raises when the file is loaded, not at the first question.
- `can_settle_at` checks its arguments and then raises `NoCutoffData`. The answer arrives with the data, in session S6.
- **Not in the wrapper yet:** `next_business_day`, `previous_business_day` and `add_business_days` (D43).
- **Never in it:** a roll, such as Modified Following. Rolls belong to fin-conventions.

**Why:** an object is true in Python unless it says otherwise. Without the first rule on `bool`,
`if registry.is_business_day(...)` would be true on every day of the year, and nothing would show it.

### D40: the package

- The distribution is named `settlement-calendar-registry`, like those of the sibling registries. It is not published
  before session S11, and installs from the repository until then.
- `tools/sync_wrappers.py` writes byte copies of `settlement_calendar.json`, `VERSION`, `LICENSE` and `NOTICE` into
  `wrappers/python/`, and its `--check` is a gate. The package takes its version from the copy of `VERSION`.
- It needs Python 3.12 or later, because that is what is tested. `py.typed` is in the package.

**Why:** a package that carries its data needs no network and cannot meet a file of another version. A copy that a gate
compares cannot grow old.

### D41: an addition that can change an answer is a major version

This corrects one row of the table in [the built file](../built_format.md#what-the-next-versions-may-change). A new field
or a new table is a minor version only when a reader that ignores it still answers every question right.

**Why:** a reader ignores what it does not know. If 2.1.0 added a second list of closed days, a reader of 2.0.0 would
answer "open" on them.

### D42: a release resumes

When the release commit is on `main` and nothing is tagged, `bash scripts/release.sh X.Y.Z` continues. It resumes when all
of this holds:

- `VERSION` is `X.Y.Z`, and so is the newest section of the changelog
- `HEAD` equals `origin/main`, and its subject is `Release vX.Y.Z`
- the tag exists neither here nor on origin

It then runs the whole gate again, waits for CI, tags and reports. Any other commit on top of the release commit is
refused. fin-conventions accepts a later commit; here the tag names the release commit or nothing.

**Why:** when only the network failed, the release commit is right. Reverting it and releasing again would leave three
commits that say nothing.

### D43: steps from one business day to another

`next_business_day`, `previous_business_day` and `add_business_days` are queries of this registry. They arrive in session
S4, in all four wrappers. [Query semantics](../query_semantics.md#steps-from-one-business-day-to-another) specifies them
now, and `tests/fixtures/queries/` holds their expected results.

- The evidence is the weakest among the days looked at. The day of departure is not one of them, except for a step of 0.
- A step of 0 from a closed day is an error, because choosing another day would be a roll.
- A step that would leave the range of any member raises.

**Why:** fin-conventions needs these results from its phase F3. If they were specified only when the wrappers have them,
the two repositories could give two answers.

## Consequences

- `tests/fixtures/queries/cases.json` holds questions to an invented registry, and whole answers typed by hand. Every
  wrapper reads the same file (D2).
- `tests/fixtures/queries/steps.json` does the same on the real calendars, for days that the authorities have published.
- The invented registry has days that `tools/validate.py` would refuse, such as an opening and a closure on one day (V7).
  A wrapper must still answer them as D38 says.

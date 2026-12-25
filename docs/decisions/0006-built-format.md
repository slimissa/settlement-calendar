# ADR 0006: the format of the built file

- **Status:** Accepted
- **Date:** 2026-12-25
- **Decided by:** Le P'tit, with control for D33, D34 and D36

## Context

`settlement_calendar.json` had 3,865,862 bytes with eleven calendars. Its entries repeat a few dozen citations and
about forty reasons thousands of times. fin-conventions will read the file, and a wrapper will ship it. No release
holds data yet, so this is the last moment to choose its format freely: after that it is a promise.

This record also makes a push survive a short failure of the network. On 2026-12-25 one push was red because the host
of the sibling registries answered 503, and the same commit passed a few minutes later.

It replaces no other decision.

## Decisions

### D33: the built file has a format of its own

`settlement_calendar.json` has format 2.0.0. `schema/built.schema.json` describes it, and `meta.format_version` names
it. The number is separate from the version of the source schema (`schema.json`, for the files in `calendars/`) and
from `VERSION`. A reader refuses a major version it does not know.

The number starts at 2 because the file of v0.1.0 had the shape of the source schema.

**Why:** the files that people write and the file that programs read change for different reasons.

### D34: citations and reasons are written once per calendar

Each calendar of the built file has two tables:

- `sources`: `source_title`, `source_url` and `checked_on`, once per distinct citation
- `reasons`: each distinct `predicted_reason`, once

In the dated lists, and in `rules`, `weekend`, `operating_hours` and `cutoffs`, an entry has `source` in place of its
three citation fields, and `reason` in place of `predicted_reason`. Everything else stays on the entry,
`prediction_confidence` included. The documents of `verification` are not touched.

- A key is `s` or `r`, and the first 8 hexadecimal digits of the SHA-256 of its content, laid out as every generated
  file is. Two contents with one key fail the build.
- The tables belong to a calendar.

**Why:** a new citation never renames the others, so a small change stays a small diff. One calendar can be read
alone, without the rest of the file.

### D35: nothing is lost

Expanding the built file gives back the full form, field by field. That is the form that `definitions/registry` of
`schema.json` describes. The build does it every time, and so does the gate on every push. A key that points nowhere,
or a row that nothing uses, fails.

**Why:** a format that saves space by losing a field would be a wrong answer with a good size.

### D36: a calendar has at most 750,000 bytes

This is its size in the built file, with the indentation it has there. Above it the build fails and names the
calendar. The limit is one constant, `MAX_CALENDAR_BYTES` in `tools/built_format.py`. Raising it needs a line in an
ADR.

**Why:** the limit makes growth a decision. It is set per calendar, because the number of calendars will grow.

### D37: a network failure is not a red push

A check of the gate that reads the network tries 3 times, and waits 2 and then 5 seconds. It tries again after a
timeout, a connection error, HTTP 429 or 5xx, and after no other answer, such as 404. Each retry is printed. After the
third failure the check exits 2, as before.

**Why:** a push that is red for a reason outside its own change teaches people to ignore red (D24).

## Consequences

- A program that reads the full form expands the file first. [The format](../built_format.md) says how, for somebody who
  writes a reader in another language.
- `tools/validate.py` checks the built file, its two tables, and then the full form against the source schema and rules
  V2 to V17.
- Format 2.0.0 is a promise from version 0.2.0 on. A field that is removed or renamed after that needs format 3.

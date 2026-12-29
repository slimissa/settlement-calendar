# Contributing

The first rule: a value nobody can trace to a real-world text does not go in. A data decision is accepted
only if it keeps that traceability as high as possible and preserves trust in the source (D8, in
[ADR 0001](docs/decisions/0001-registry-charter.md)).

## Sources

In this order:

1. **The authority's own publication:** a central bank's calendar decision, a payment system's holiday
   schedule, an association's recommendations.
2. **An official gazette,** only where the authority itself says that it follows the gazette. Cite both.
3. **Leads, never sources:** calendar libraries, data vendors and the press. They tell you where to look, or
   that two sources disagree.

A public-holiday law alone is not a source. It says that offices close, not that a payment system does.

When you cannot settle a date, record the doubt with `evidence` and a `recheck_date`. Do not guess, and do not
type a date from memory.

A source is read again when a check says that it is due.
[The verification contract](docs/VERIFICATION_CONTRACT.md#how-to-read-a-source-again) says how, step by step.

### When a site blocks access

Do not look for a way around the block. Open the page in Firefox, save it as a PDF, and attach the file to the
issue with the exact URL and the day you saved it.

## Add a calendar

1. Choose the `calendar_id` with the rules of D3, in
   [ADR 0001](docs/decisions/0001-registry-charter.md#d3-calendar-ids-dir-002-1-dir-003-1-dir-003-2). It cannot
   be renamed after a release.
2. Write `calendars/<calendar_id>.json`. [schema.json](schema.json) describes every field, and
   [query semantics](docs/query_semantics.md) says what the values mean to a reader.
3. Cover the whole `generation_range` in `verification.coverage`, with no gap. Where the authority has published
   nothing, say `unpublished`. Leave out `class`, `basis`, `last_checked` and `reference_note`:
   `derive_verification.py` writes them, in the commands below.
   Where the authority has a standing rule, write it in `rules`: the build then generates the dates of the
   `rule_derived` spans, and checks the lists of the `published` ones. Never type a generated date. See
   [recurrence rules](docs/recurrence_rules.md).
4. Say in `tools/divergence_references.json` which calendar of each library it is compared with, or why there is none.
   Choose one that is about the same thing: a calendar of trading days is not one of settlement days.
5. Regenerate, as below, and run the gate. `update_facts.py` wrote the tables of `README.md`; correct any other
   number that the gate reports.

## Regenerate

After any change in `calendars/`, in this order, with the date of today in UTC:

```
make divergence
python3 tools/derive_verification.py --date YYYY-MM-DD
python3 tools/build.py
python3 tools/sync_wrappers.py
python3 tools/update_facts.py
python3 tools/gen_sentinel_sources.py
```

When a date or an evidence changed, [tell the registries that copy this one](docs/VERIFICATION_CONTRACT.md#announce-a-change-before-its-release)
before the release.

`make divergence` compares the calendars with reference libraries. The first time, it needs the network to install them in
`.venv-divergence`. It names each disagreement that has no verdict.
**Read the authority's document before you write one** in `docs/divergence_triage.json`: a library is a lead, and it may be
right. When it is, correct the date, and write no verdict. The four verdicts are in D57, in
[ADR 0010](docs/decisions/0010-divergence.md).

`settlement_calendar.json` is generated, and so is its copy in `wrappers/python/`: never edit them. To read
it in a tool or a test, use `tools/built_format.py`, which gives back the full form.

Leave `registry_release.json` alone. It describes the newest release, and only the release writes it (D22, in
[ADR 0004](docs/decisions/0004-shared-structure.md)).

A new version of a library changes its line in `constraints-divergence.txt`, and every other line that `pip freeze` in
`.venv-divergence` then shows. Run the commands above again.

## The gate

```
make gate
```

It checks the calendars against schema 1.1.0 and rules V1 to V17, the built file against its own schema and its
copies, then what each calendar says about its sources, the comparison with reference libraries, the code lists, the
dates, the documents and the tests. Run it before every commit. A check exits with `0` when it passed, `1` when it
found a problem and `2` when it could not run.
Never weaken a test to make
it pass.

The rules cited in the documents, such as H7 or H10, are listed in [docs/rules.md](docs/rules.md).

## Commits

One subject per commit. The first line is `type(scope): summary`, where the type is `feat`, `fix`, `data`, `docs`,
`ci`, `test` or `chore`. The body says why. A change that a user can notice has a line in `CHANGELOG.md`, under
`## [Unreleased]`. Stage the paths by name, and read `git diff --cached --stat` before you
commit.

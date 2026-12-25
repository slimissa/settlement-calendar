# ADR 0004: one outer structure with fin-conventions

- **Status:** Accepted
- **Date:** 2026-12-25
- **Decided by:** Le P'tit

## Context

settlement-calendar and fin-conventions are read by the same people and the same programs. Their manifests,
changelogs and daily checks had grown apart. This record gives both the same outer structure. It changes no
calendar, no date and no field of `schema.json`.

It also corrects a defect. Between two releases, every work session wrote `registry_release.json` again. On
2026-12-24 the file on `main` was named v0.1.0 and dated 2026-12-23, and held the size and SHA-256 of a
`settlement_calendar.json` that was never released: 451,614 bytes, where the released file has 376. The tag
`v0.1.0` itself is correct.

This record amends D13 in [ADR 0002](0002-schema-corrections-before-release.md), and replaces no other
decision.

## Decisions

### D21: one manifest format (decided by control on 2026-12-25)

The top-level keys of `registry_release.json` are exactly those of fin-conventions: `registry`, `version`,
`schema_version`, `released`, `tag`, `files`, `counts` and `vendors`.

- `commit` and `tag_object` are gone. The verification report of the release, `docs/v<version>-verification.md`,
  records both.
- `distribution` is gone. Its only value was `source-only`, and the list of files already says so.
- Each file has `path`, `bytes`, `sha256`, and an optional `layer`. The list holds what a user relies on, so
  also the licence, the notices and the documents that say what the data means.
- `released` is a date, never null.
- v0.1.0 keeps its old manifest. The format changes from 0.2.0.

**Why:** a file cannot hold the hash of the commit that contains it. A field that is always null makes a claim
it never fulfils. With one format, one reader serves both registries.

### D22: the manifest describes a release

Only `scripts/release.sh` writes `registry_release.json`. Between releases, `main` carries the manifest of the
newest release, unchanged. So the comparison with the working tree is a step of the release, not of
`make gate`. Every day, `gen_registry_release.py --check-newest-tag` compares the newest tag with its own
manifest, and reads both from the tag.

**Why:** a generated file that sits in the gate is refreshed by habit, not by decision. That is how the file
came to describe a release that does not exist.

### D23: changes wait under Unreleased, and claims are checked when they can be true

Changes wait in `CHANGELOG.md` under `## [Unreleased]`, and get a version and a date at the release.
`tools/release_claims.json` is checked in two ways:

- The claims of the version in `VERSION` are compared with the files only while `## [Unreleased]` is empty,
  that is, while the tree still is the release. After that only their form is checked.
- The claims of a version above `VERSION` are pending. They are compared with the files on every run.

**Why:** a later change may rightly break a claim about an older release. A pending claim has no such excuse:
it is true of the tree it is committed with (H6c).

### D24: checks outside the gate

A sibling's release, a passing day and a random seed must not turn a push red. A check that one of them can fail
runs every day or every week, and a failure opens an issue.

Three date checks were in the gate before this record: `check_snapshot_freshness.py`, `check_recheck_dates.py`
and `check_expiring_sources.py`. They stay there, and also run every day. A new check of this kind goes on the
schedule only.

**Why:** a push that fails for a reason outside its own change teaches people to ignore red.

## Consequences

- A reader of the manifest of v0.1.0 uses the schema inside that tag. `--check-tag` does the same.
- `gen_registry_release.py --check` fails on `main` between releases. That is expected.
- The commit of a release is found from its tag, or in its verification report.

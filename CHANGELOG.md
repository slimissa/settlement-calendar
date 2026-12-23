# Changelog

## [0.1.0] - unreleased

The scaffold of the registry. It holds no calendar yet: this release fixes the format, the checks and the way
releases are made, so that the first data arrives under rules that already exist.

### The format

- Schema 1.0.0. Weekends, rules, operating hours and cut-offs are dated lists. Every date carries its source, its
  `status`, a `predicted` flag and an `evidence` value that says how it is known.
- `special_openings`, for weekend days on which a calendar operates by exception, and a `scope` (`trading` or
  `settlement`) on early closes and ad hoc entries.
- Identifiers: an FpML business-centre code where the calendar is exactly what the code means, otherwise a scoped
  id such as `US-FEDWIRE-FUNDS`.
- Query semantics, as a specification. No wrapper implements them yet.

### The checks

- A build that gives the same bytes for the same input, and validation rules V1 to V17.
- Vendored code lists for currencies, countries, markets and FpML business centres, each pinned to its source and
  with a review date.
- Date checks: a recheck date that has passed, or a calendar whose newest source has expired, turns the build red.
  They also run every day.
- Document checks: numbers, links, encoding, changelog order, release claims and cited rules.
- An audit of the dependencies, on every push and every day.

### The releases

- `scripts/release.sh`, with a dry run. It refuses to tag before CI is green, and writes a verification report.
- `registry_release.json`, with the SHA-256 and the size of every shipped file.
- The gate list, the source list and the consumer list that qlf-sentinel reads.

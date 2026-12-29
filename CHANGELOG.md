# Changelog

All notable changes to this registry are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- `tools/consumers.json` names the registry that copies this one, fin-conventions, and the fields that it reads.
- `docs/VERIFICATION_CONTRACT.md` has one more step: a change of a date or of an evidence is announced to those registries
  before it is released (ADR 0011).

### Changed

- The reference libraries are audited every day and no longer on a push: a vulnerability in one of them opens an issue and
  stops no release (ADR 0011).
- "Known limitations" in `README.md` is shorter, and says what is true today. `docs/ROADMAP.md` has the sessions of phase S4.
- The currencies are checked against iso4217 2.0.3, and the countries against iso3166 1.15.12. No calendar changes.
- `tools/check_currency_codes.py` refuses a code that is active and does not circulate, such as gold, a fund, the code for
  tests or the one for no currency. Since iso4217 2.0 these codes are active, and the check would have accepted them (ADR 0011).

## [0.5.0] - 2026-12-28

Every calendar is compared with reference libraries.

### Added

- `make divergence` compares every day of every calendar, weekends apart, with QuantLib and with `holidays`, in an environment
  of its own (ADR 0010).
- [`docs/DIVERGENCE.md`](docs/DIVERGENCE.md) shows the result, and first what it cannot prove. The two libraries differ from
  the registry on four dates. Each has a verdict and a source in `docs/divergence_triage.json`, and no released date was
  wrong.
- `tools/check_divergence.py`, a new gate. It fails when a disagreement has no verdict, and when a date is no longer the one
  that was compared. It needs neither library.
- A weekly workflow repeats the comparison, and tries the newest versions of the libraries. It opens an issue and changes
  nothing.
- The manifest of a release also lists `docs/DIVERGENCE.md`.

### Changed

- The class of the twelve calendars is `reference_compared`, and was `single_source`. It says that somebody looked, not that
  the dates are right. `registry.calendar(id).verification` shows it, with another `basis` and `note`.
- `TN-SGMT`: 21 and 22 March 2026 are `published`, no longer `unconfirmed`. The exchange's bulletin of 18 March 2026 shows
  that 19 and 23 March were working days, so Eid al-Fitr did not move. Both days stay closed.

## [0.4.0] - 2026-12-27

The first calendar for the Tunisian dinar.

### Added

- `TN-SGMT`: the days of SGMT, the large-value payment system of the Central Bank of Tunisia, for 2026 and 2027. Two official
  lists for 2027 disagree on both Eids. Until the feasts are confirmed, the days that both name are `tentative`, and the
  four that only one names are `unconfirmed`. All of them count as closed (ADR 0009).
- `docs/VERIFICATION_CONTRACT.md` says how to confirm a lunar feast.

### Changed

- `tools/check_verification.py` asks that every date cites a document of its own period. It asked this of published dates
  only. A period for which nothing is published must be looked at again within 549 days too. No calendar broke either rule
  (ADR 0009, D54).

## [0.3.0] - 2026-12-26

What a calendar says about its own verification is computed and checked.

### Added

- `tools/derive_verification.py` computes the class of every calendar, and the note beside it, from the state of its
  fetcher and from the comparisons with reference libraries. All eleven calendars are still `single_source`, because none
  is compared yet (ADR 0008).
- `tools/reference_comparisons.json`, the list of those comparisons. It is empty.
- `tools/check_verification.py`: eight rules on what a calendar says about its sources. They compare the coverage with the
  dates, and compute the class again from a second table.
- `tools/check_stale_verifications.py`: a source that still speaks for the future is read again within 18 months. It runs on
  every push and every day.
- `docs/VERIFICATION_CONTRACT.md`: what each class means, what it does not say, and how to read a source again. The release
  manifest lists it.
- `registry.calendar(id).verification` in the Python wrapper: the class, its basis, its day and its note.
- The README and `docs/facts.json` count the calendars of each class.

### Changed

- `JP-BOJNET` cites the Bank of Japan's rules for the use of BOJ-NET. One sentence in them says that the whole system, funds
  and bonds, runs on the business days of the Bank, so a known limitation is gone. No date changes.
- In the format of the built file, a new value of `class` or `basis` will be a major version: a reader refuses one that it
  does not know.
- `verification.last_checked` is the day the classes were derived, one day for all calendars.

### Fixed

- The coverage of `US-FEDWIRE-FUNDS`, `USGS` and `JPTO` now names a document that their rules or their weekend already
  cited. No date changes.

## [0.2.0] - 2026-12-25

The first data.

### Added

- `EUTA`: TARGET closing days, 2025 to 2099. The European Central Bank lists 2026 to 2028; the other years follow
  its decision of 14 December 2000.
- `NYFD` and `US-FEDWIRE-SECURITIES`, 2025 to 2099. The Reserve Banks list the years to 2030; the later ones follow
  the pattern in the Federal Reserve's own accounting manual. Every rule of the three Reserve Banks calendars cites it.
- `US-FEDWIRE-FUNDS`, 2025 to 2027 only. The service is due to open on Sundays and weekday holidays in 2028 or
  2029, on a date not yet published.
- `USGS`, 2025 to 2028: SIFMA's recommendations for trading, with their early closes.
- `US-SIFMA-SETTLEMENT`, 2025 to 2028: the days on which U.S. dollar bonds settle. On 6 days SIFMA advises a full
  trading close, the Reserve Banks are open, and no document read gives its advice on settlement. They are `unconfirmed`,
  and count as closed with a flag.
- Standing rules generate dates: `tools/recurrence.py`, with the seven rule types of the schema. In years the
  authority has not listed, the rules fill the calendar. In years it has, they check its list, and a
  disagreement fails the build.
- ADR 0003: how rules and lists work together, how far each calendar reaches, and why SIFMA has two calendars.
- `docs/recurrence_rules.md`: how a standing rule becomes dates.
- A check that keeps one public author name in every document.
- `tools/check_siblings_current.py`, run every day. It reports a newer release of a sibling registry, and fails
  only when the codes differ.
- `gen_registry_release.py --check-tag` and `--check-newest-tag` compare a release with its manifest. A daily job
  runs the second.
- Property tests of every recurrence rule. The gate tries the same examples on every push, and a weekly workflow
  tries many more, at random. They need one new development dependency, `hypothesis`.
- A scheduled check that fails opens an issue, or comments on the one that is already open.
- `docs/source-notes.md`: where the sources disagree or leave a gap, and what the registry does in each case.
- ADR 0004: the outer structure shared with fin-conventions.
- Schema 1.1.0: `kind` accepts `benchmark_publication`, for the days on which a benchmark has a rate. Rule V13
  checks the id of such a calendar. No calendar uses it yet, and every file valid under 1.0.0 stays valid.
- `GBLO`, the bank holidays of London, 2025 to 2099. GOV.UK lists the years to 2029; the later ones are predicted.
- `USNY`, the bank holidays of New York, 2025 to 2099: the days that the State lists and on which the New York
  Reserve Bank is closed. The State lists the years to 2027; the later ones are predicted.
- `GB-CHAPS`, the days on which CHAPS does not run, 2025 to 2028 only. The Bank of England proposes to settle on
  a weekend day and on most bank holidays, from 2029 at the earliest.
- `JPTO`, the bank holidays of Tokyo, and `JP-BOJNET`, the days on which the Bank of Japan's system does not run,
  2026 to 2099. The authorities list 2026 and 2027; the later years are predicted. The list for 2028 is due in
  February 2027.
- Predicted dates for London, New York and Tokyo: `tools/predict.py` computes the years after the authority's list.
  They are marked `predicted`, with a reason and a confidence, because an announcement can change them.
- `tools/prediction_exceptions.json` withdraws a predicted date that an authority has moved, with the source. An
  exception that matches nothing fails the build. The file starts empty.
- The closed weekdays of London, New York and Tokyo in 2026 and 2027, typed by hand from the authorities'
  pages before the calendars were written, so that a test can compare them.
- The built file has a format of its own, 2.0.0, with its schema and a page for whoever writes a reader. Each
  citation and each reason is written once per calendar, so the file has 2.2 MB instead of 3.9. The gate expands
  it on every push and compares it with the full form (ADR 0006).
- The weekends of `GBLO` and `USNY` cite pages that state them: the Bank of England for CHAPS, and the Reserve Banks.
- The source notes say why there is no SOFR rate for 2026-04-03.
- A package for Python, in `wrappers/python/`. It says whether a day is a business day on one calendar or several, why
  each is closed, and how well that is known, and it counts business days. It carries its data and needs no other
  package. It installs from this repository.
- Every answer says how well it is known, for one day or several calendars, open or closed, and for a count of days
  (ADR 0007). Open days are flagged too when they rest on a prediction.
- `tests/fixtures/queries/`: questions and whole answers, typed by hand, for the wrappers of every language. They also
  hold the steps from one business day to another, which arrive later.
- ADR 0005: what a city calendar rests on, how later years are predicted and marked, and a horizon of 2099.

### Changed

- A release that CI stopped can continue: run the failed jobs again, then the same command.
- A dry run of the release bumps, regenerates and runs the whole gate on a temporary clone. It now finds a manifest or a
  README that only the next version would break.
- `settlement_calendar.json` no longer has the shape of `schema.json`. A reader checks `meta.format_version` first.
- Rules V2 to V17 also run on the built file, because it holds more dates than the files in `calendars/`.
- `docs/facts.json` counts the built file.
- Every document has the one public author name.
- The country and market lists come from iso3166 v1.15.8 and iso10383 v1.2.0. Their codes are the same.
- `registry_release.json` has the format of fin-conventions. `commit`, `tag_object` and `distribution` are gone,
  and it also lists the licence, the notices, the query semantics, the source notes and its own schema (ADR 0004).
- The README has the structure of fin-conventions. Its numbers and its list of calendars are computed from the
  data, and it states the known limitations.
- This changelog follows Keep a Changelog. The claims of the next version are checked on every change. Those of
  the newest release are compared with the files only until the next change is listed here.

### Fixed

- A check that reads the network tries three times before it fails. A single 503 from the host of the sibling
  registries had turned a push red.
- Only a release writes `registry_release.json`. Until now every change on `main` rewrote it, so between releases
  it was named v0.1.0 and held the hash of data that was never released. The tag v0.1.0 was never affected.

## [0.1.0] - 2026-12-23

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

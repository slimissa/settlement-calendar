# settlement-calendar

[![validate](https://github.com/slimissa/settlement-calendar/actions/workflows/validate.yml/badge.svg?branch=main)](https://github.com/slimissa/settlement-calendar/actions/workflows/validate.yml)

## What it is

A registry of the days on which money and securities can move: the dated operating calendars of payment
systems, securities settlement systems and market associations, and the bank holidays of a city.

It covers the euro area, Japan, Tunisia, the United Kingdom and the United States, and every date names the
document it comes from. The data is plain JSON that a schema describes: a package for Python answers questions from it.

## At a glance

`tools/update_facts.py` writes these tables, and CI fails when they are out of date.

<!-- facts:start -->

| Fact | Value |
| --- | --- |
| Newest release | 0.5.0 |
| Schema version | 1.1.0 |
| Format of the built file | 2.0.0 |
| Calendars | 12 |
| Closures | 6670 |
| [Verification](docs/VERIFICATION_CONTRACT.md) | `reference_compared` 12, `source_verified` 0, `single_source` 0, `ci_unreachable` 0 |
| Gates | 27 |
| Vendored sources | FpML 9.4.0, iso10383 1.2.0, iso3166 1.15.12, iso4217 2.0.3, qlf-sentinel 0.0.0 |

| Calendar | Name | Authority | First day | Last day | Listed by the authority up to |
| --- | --- | --- | --- | --- | --- |
| [`EUTA`](calendars/EUTA.json) | TARGET closing days | European Central Bank | 2025-01-01 | 2099-12-31 | 2028-12-31 |
| [`GB-CHAPS`](calendars/GB-CHAPS.json) | CHAPS operating days | Bank of England | 2025-01-01 | 2028-12-31 | 2028-12-31 |
| [`GBLO`](calendars/GBLO.json) | London bank holidays | UK Government | 2025-01-01 | 2099-12-31 | 2029-12-31 |
| [`JP-BOJNET`](calendars/JP-BOJNET.json) | BOJ-NET operating days | Bank of Japan | 2026-01-01 | 2099-12-31 | 2027-12-31 |
| [`JPTO`](calendars/JPTO.json) | Tokyo bank holidays | Government of Japan | 2026-01-01 | 2099-12-31 | 2027-12-31 |
| [`NYFD`](calendars/NYFD.json) | Federal Reserve Banks holiday schedule | Federal Reserve Bank of New York | 2025-01-01 | 2099-12-31 | 2030-12-31 |
| [`TN-SGMT`](calendars/TN-SGMT.json) | SGMT operating days | Banque Centrale de Tunisie | 2026-01-01 | 2027-12-31 | 2027-12-31 |
| [`US-FEDWIRE-FUNDS`](calendars/US-FEDWIRE-FUNDS.json) | Fedwire Funds Service operating days | Federal Reserve Banks | 2025-01-01 | 2027-12-31 | 2027-12-31 |
| [`US-FEDWIRE-SECURITIES`](calendars/US-FEDWIRE-SECURITIES.json) | Fedwire Securities Service operating days | Federal Reserve Banks | 2025-01-01 | 2099-12-31 | 2030-12-31 |
| [`US-SIFMA-SETTLEMENT`](calendars/US-SIFMA-SETTLEMENT.json) | SIFMA U.S. settlement days | Securities Industry and Financial Markets Association | 2025-01-01 | 2028-12-31 | 2028-12-31 |
| [`USGS`](calendars/USGS.json) | SIFMA U.S. trading recommendations | Securities Industry and Financial Markets Association | 2025-01-01 | 2028-12-31 | 2028-12-31 |
| [`USNY`](calendars/USNY.json) | New York bank holidays | New York State Department of Financial Services | 2025-01-01 | 2099-12-31 | 2027-12-31 |

<!-- facts:end -->

After the last column's date, a calendar that goes further follows the authority's standing rules, or holds
predicted dates that are marked as such. A question about a day outside a calendar's range must raise an error,
never answer "open" or "closed".

## Ask it from Python

```
pip install "git+https://github.com/slimissa/settlement-calendar@v0.5.0#subdirectory=wrappers/python"
```

```python
import settlement_calendar

registry = settlement_calendar.load()
answer = registry.is_business_day(["EUTA", "NYFD"], "2027-03-26")
if not answer:
    print("closed, as", answer.evidence)
```

The answer says whether the day is a business day, why each calendar is closed, and how well that is known. A date
outside the range of a calendar raises an error. [Its own page](wrappers/python/README.md) has the other questions.

## Why a trading day is not a settlement day

A stock exchange decides when it trades. A central bank, a securities depository or a market association
decides when a payment or a delivery can settle. The two calendars differ:

- TARGET, the euro payment system, is open on national holidays when some euro-area exchanges are closed.
- When a holiday falls on a Saturday, the Federal Reserve Banks stay open on the Friday before it, and the
  New York Stock Exchange usually closes.

A payment date or a value date rolled on a trading calendar can therefore land on a day when nothing
settles. Trading days are recorded in [exchange-calendar](https://github.com/slimissa/exchange-calendar).
Settlement days belong here.

## How to read a record

Each calendar is one file, `calendars/<calendar_id>.json`. `settlement_calendar.json` is all of them, built into
one file, with the dates that the standing rules and the predictions give added. [schema.json](schema.json)
describes every field.

The built file has a format of its own: each citation and each reason is there once per calendar, and an entry
names it by a key. [The format of the built file](docs/built_format.md) says how to read it, in any language.

Every date says where it comes from (`source_title`, `source_url`, `checked_on`), and three fields say what
it is worth:

| Field | Question it answers |
| --- | --- |
| `status` | What happens that day: `closed`, `early_close`, `delayed_open` or `open` |
| `predicted` | Was the date derived, with no notice read for that year? `true` or `false` |
| `evidence` | How is the date known? |

| `evidence` | Meaning |
| --- | --- |
| `published` | The authority's own list names the date |
| `rule_derived` | The authority's own standing rule, applied to a year it has not listed |
| `predicted` | Computed or taken from a precedent, with no such rule |
| `tentative` | The authority published it and calls it provisional |
| `unconfirmed` | The authority's document has not been read, or does not settle the point |

The last three are doubts. A doubtful closure counts as closed, a doubtful special opening does not open the
day, and the answer carries a flag.
[Query semantics](docs/query_semantics.md) says exactly what each question means, for one calendar and for several.

## Identifiers

| Kind of calendar | `calendar_id` | Example |
| --- | --- | --- |
| Exactly what an FpML business-centre code means, such as a city's bank holidays | that code | `GBLO`, London |
| A payment or settlement system that no FpML code describes | `<scope>-<system>` | `GB-CHAPS` |

The scope is an ISO 3166-1 alpha-2 country code, `EU` for Eurosystem infrastructures, or `INTL` for global
ones. A city and a payment system in that city are different calendars. A released id is never renamed.

## What is in the repository

| Path | Content |
| --- | --- |
| [schema.json](schema.json) | Schema 1.1.0, for the files in `calendars/` |
| `calendars/` | One file per calendar |
| `settlement_calendar.json` | The built registry |
| [schema/built.schema.json](schema/built.schema.json), [docs/built_format.md](docs/built_format.md) | The format of the built registry, for a program and for a person |
| [registry_release.json](registry_release.json) | The manifest of the newest release: its files, with their SHA-256 |
| [wrappers/python/](wrappers/python/README.md) | The package for Python, with its copy of the data |
| `tests/fixtures/queries/` | Questions and whole answers, for the wrapper of any language |
| `tools/` | The build, the checks and the vendored code lists |
| `scripts/release.sh` | The release |
| [docs/query_semantics.md](docs/query_semantics.md) | What each question means |
| [docs/VERIFICATION_CONTRACT.md](docs/VERIFICATION_CONTRACT.md) | How each calendar is verified, and how to read a source again |
| [docs/DIVERGENCE.md](docs/DIVERGENCE.md) | The comparison with reference libraries, and a verdict on each disagreement |
| [docs/recurrence_rules.md](docs/recurrence_rules.md) | How a standing rule becomes dates |
| [docs/source-notes.md](docs/source-notes.md) | Where sources disagree or leave a gap, and what the registry does |
| [docs/decisions/](docs/decisions/) | The decisions, with their reasons |
| [docs/DESIGN.md](docs/DESIGN.md), [docs/ROADMAP.md](docs/ROADMAP.md) | The original design, and the plan |
| [docs/RELEASE_PATTERN.md](docs/RELEASE_PATTERN.md) | How a release is made |

The codes in a calendar are checked against 3 registry snapshots (currencies, countries and markets) and
212 FpML business-centre codes. Rules V1 to V17 in `tools/validate.py` check what a schema cannot express.

## How correctness is checked

`make gate` runs every check in this table, and so does CI on every push. A check that cannot run fails.

| Check | What it protects |
| --- | --- |
| `build.py`, `validate.py` | The built file is what the calendars and their rules give, and nothing is lost in its format. A rule and an authority's list that disagree fail the build |
| `derive_verification.py`, `check_verification.py` | How a calendar is verified is computed, never typed, and each document it cites is one that its coverage names |
| `check_divergence.py` | Every disagreement with a reference library has a verdict and a source, and what was compared is still what the registry says |
| `sync_wrappers.py` | The data in the package for Python is the data of the registry |
| `vendor_snapshots.py`, `vendor_fpml.py`, `check_snapshot_freshness.py` | The vendored code lists equal their pinned sources, and none is used past its review date |
| `check_currency_codes.py`, `check_country_codes.py`, `check_mic_codes.py`, `check_business_centers.py` | Every code in a calendar exists, and every currency is money that circulates |
| `check_recheck_dates.py`, `check_expiring_sources.py`, `check_stale_verifications.py` | A date held on doubt is looked at again when that was promised, no calendar outlives its sources, and each source is read again in time |
| `update_facts.py`, `check_doc_facts.py` | The numbers on this page are counted, not typed |
| `check_mojibake.py`, `check_author_name.py`, `check_doc_links.py`, `check_rules_refs.py` | The documents are readable, and what they point to exists |
| `check_changelog_order.py`, `check_release_claims.py`, `check_version_consistency.py` | The version is the same everywhere, and what a release claims is true of its files |
| `gen_sentinel_sources.py` | The list of sources to watch is complete |
| `pytest` | Closed days typed by hand from the authorities' pages agree with the calendars, every recurrence rule keeps its properties, the package for Python and a second engine give the same answer on every day of every calendar, and every check can fail |

Some things change on days when nobody pushes. Every day, a workflow repeats the checks that depend on the date,
audits the dependencies, looks for a sibling registry whose newer release has different codes, and compares the
newest release with its manifest. Every week, another one tries the recurrence rules on many random examples, and a third
one compares the calendars again with the reference libraries, also with their newest versions. When a scheduled check
fails, it opens an issue.

To run the gate, with Python 3.12:

```
python3 -m venv .venv && . .venv/bin/activate
python3 -m pip install -r requirements-dev.txt -c constraints.txt
make gate
```

One check compares the snapshots with their pinned tags and needs the network. The others do not.

## Known limitations

- Only the euro area, Japan, Tunisia, the United Kingdom and the United States are covered.
- There is a wrapper for Python only, and no export. It says whether a day is a business day and counts business days;
  it does not move a date to the next one yet.
- There are no operating hours and no cut-offs, only days.
- Every calendar is compared with reference libraries, and that proves little for the years that no authority has
  published: both sides then apply the same rules. [The comparison](docs/DIVERGENCE.md) says what it can show.
- The years after an authority's list come from its standing rules. A rule cannot know a holiday created later.
- The years of a city after its list are predicted, which is weaker still. A proclamation can move a holiday of
  London. For Tokyo, the days of the two equinoxes are announced one year ahead, and a law can move a holiday.
- New York law lets banks close, and never makes them. `USNY` says when they may close and the Reserve Bank does, not
  what one bank decides.
- For Tunisia there are the days of the payment system SGMT, and no `TNTU`, the bank holidays of Tunis: no text read
  says on which days the banks close. Two official lists disagree on both Eids of the last year covered. The four disputed
  days count as closed, and are `unconfirmed`.
- Some dates are doubtful, because an authority calls them provisional or its documents do not settle the point.
  They are in the data, and flagged. [Source notes](docs/source-notes.md) says which, and why.
- Fedwire Funds and CHAPS stop early on purpose: their operating days are due to change, or may change, on a date
  that is not published yet.
- SIFMA has two calendars, because its advice for trading and for settlement can differ on one day: on Good Friday
  2026-04-03 it advised an early close for trading, and no settlement.

## Releases and roadmap

- [Releases](https://github.com/slimissa/settlement-calendar/tags) are annotated tags. Each one carries
  `registry_release.json`, a manifest with the size and SHA-256 of the files a user relies on, and has a
  verification report in `docs/`.
- [Changelog](CHANGELOG.md)
- [Roadmap](docs/ROADMAP.md)
- [Decisions](docs/decisions/) and [rules](docs/rules.md)
- [Contributing](CONTRIBUTING.md) and [security](SECURITY.md)

## Ecosystem

| Registry | What it records |
| --- | --- |
| [iso4217](https://github.com/slimissa/iso4217) | Currencies |
| [iso3166](https://github.com/slimissa/iso3166) | Countries |
| [iso10383](https://github.com/slimissa/iso10383) | Markets (MIC) |
| [exchange-calendar](https://github.com/slimissa/exchange-calendar) | Trading days and sessions |
| [fin-conventions](https://github.com/slimissa/fin-conventions) | Day counts, date rolling and settlement cycles |

## Licence and notices

Apache 2.0. See [LICENSE](LICENSE). The FpML codes have their own terms, stated in [NOTICE](NOTICE).

**Le P'tit**, [github.com/slimissa](https://github.com/slimissa)

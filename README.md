# settlement-calendar

A registry of the days on which money and securities can move: the dated operating calendars of payment
systems, securities settlement systems and market associations.

> **Current state, as of v0.1.0: the first data is here, and not released yet.** The registry holds 6 calendars.
> The wrappers and the exports do not exist yet.

## Why a trading day is not a settlement day

A stock exchange decides when it trades. A central bank, a securities depository or a market association
decides when a payment or a delivery can settle. The two calendars differ:

- TARGET, the euro payment system, is open on national holidays when some euro-area exchanges are closed.
- When a holiday falls on a Saturday, the Federal Reserve Banks stay open on the Friday before it, and the
  New York Stock Exchange usually closes.

A payment date or a value date rolled on a trading calendar can therefore land on a day when nothing
settles. Trading days are recorded in [exchange-calendar](https://github.com/slimissa/exchange-calendar).
Settlement days belong here.

## The calendars

| `calendar_id` | What it records | From | To |
| --- | --- | --- | --- |
| [`EUTA`](calendars/EUTA.json) | TARGET closing days (European Central Bank) | 2025-01-01 | 2060-12-31 |
| [`NYFD`](calendars/NYFD.json) | The Federal Reserve Banks' holidays | 2025-01-01 | 2060-12-31 |
| [`US-FEDWIRE-FUNDS`](calendars/US-FEDWIRE-FUNDS.json) | Fedwire Funds operating days | 2025-01-01 | 2027-12-31 |
| [`US-FEDWIRE-SECURITIES`](calendars/US-FEDWIRE-SECURITIES.json) | Fedwire Securities operating days | 2025-01-01 | 2060-12-31 |
| [`USGS`](calendars/USGS.json) | SIFMA's U.S. recommendations for trading | 2025-01-01 | 2028-12-31 |
| [`US-SIFMA-SETTLEMENT`](calendars/US-SIFMA-SETTLEMENT.json) | Days on which U.S. dollar bonds settle | 2025-01-01 | 2028-12-31 |

Fedwire Funds stops early on purpose: its operating days are due to change, on a date that is not published yet.
SIFMA has two calendars, because its advice for trading and for settlement can differ on one day: on Good Friday
2026-04-03 it advised an early close for trading, and no settlement.

A question about a day outside a calendar's range must raise an error, never answer "open" or "closed".

## How to read a record

Each calendar is one file, `calendars/<calendar_id>.json`. `settlement_calendar.json` is all of them, built into
one file, with the dates that the standing rules give added. [schema.json](schema.json) describes every field.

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
[Query semantics](docs/query_semantics.md) says exactly what each question means. It is a specification: no
wrapper answers these questions yet.

## Identifiers

| Kind of calendar | `calendar_id` | Example |
| --- | --- | --- |
| Exactly what an FpML business-centre code means, such as a city's bank holidays | that code | `GBLO`, London |
| A payment or settlement system that no FpML code describes | `<scope>-<system>` | `GB-CHAPS` |

The scope is an ISO 3166-1 alpha-2 country code, `EU` for Eurosystem infrastructures, or `INTL` for global
ones. A city and a payment system in that city are different calendars. A released id is never renamed. The
examples show the form of the ids; these calendars are not in the registry yet.

## What is in the repository

| Path | Content |
| --- | --- |
| [schema.json](schema.json) | Schema 1.0.0 |
| `calendars/` | One file per calendar |
| `settlement_calendar.json` | The built registry |
| `registry_release.json` | The files of the newest release, with their SHA-256 |
| `tools/` | The build, the checks and the vendored code lists |
| `scripts/release.sh` | The release |
| [docs/query_semantics.md](docs/query_semantics.md) | What each question means |
| [docs/recurrence_rules.md](docs/recurrence_rules.md) | How a standing rule becomes dates |
| [docs/decisions/](docs/decisions/) | The decisions, with their reasons |
| [docs/DESIGN.md](docs/DESIGN.md), [docs/ROADMAP.md](docs/ROADMAP.md) | The original design, and the plan |
| [docs/RELEASE_PATTERN.md](docs/RELEASE_PATTERN.md) | How a release is made |

The codes in a calendar are checked against 3 registry snapshots (currencies, countries and markets) and
212 FpML business-centre codes. Rules V1 to V17 in `tools/validate.py` check what a schema cannot express.

## Run the checks

With Python 3.12:

```
python3 -m venv .venv && . .venv/bin/activate
python3 -m pip install -r requirements-dev.txt -c constraints.txt
make gate
```

One check compares the snapshots with their pinned tags and needs the network. The others do not.

## Ecosystem

| Registry | What it records |
| --- | --- |
| [iso4217](https://github.com/slimissa/iso4217) | Currencies |
| [iso3166](https://github.com/slimissa/iso3166) | Countries |
| [iso10383](https://github.com/slimissa/iso10383) | Markets (MIC) |
| [exchange-calendar](https://github.com/slimissa/exchange-calendar) | Trading days and sessions |
| [fin-conventions](https://github.com/slimissa/fin-conventions) | Day counts, date rolling and settlement cycles |

## License and author

Apache 2.0. See [LICENSE](LICENSE). The FpML codes have their own terms, stated in [NOTICE](NOTICE).

**Le P'tit**, [github.com/slimissa](https://github.com/slimissa)

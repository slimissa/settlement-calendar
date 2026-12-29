# settlement-calendar registry: full description

Nov 21, 2026 · Le P'tit

> **Amended 2026-12-23** by control directives 002 and 003: the US calendar ids and the id policy. Everything else is the text of 21 November 2026. `docs/decisions/0001-registry-charter.md` records where schema 1.0.0 departs from this design.

## Summary

settlement-calendar is the 8th QuantOS registry. It records **when money and securities can move**: the business days, closures, early closes and cut-offs of payment systems, securities depositories and market associations. exchange-calendar records when a stock exchange trades. The two calendars differ, and every date-rolling convention in fin-conventions (Following, Modified Following, spot lag, payment dates) needs the settlement calendar, not the trading one.

Confidence tags follow the house rule: \[Confirmed\] = read in a primary source today, \[Likely\] = strong inference, \[Guess\] = gap filled.

### Why a trading day is not a settlement day

| Calendar | Authority | How it differs from the exchange calendar |
| --- | --- | --- |
| TARGET (euro) | ECB Governing Council | Closed only on New Year's Day, Good Friday, Easter Monday, 1 May, 25 and 26 Dec, under a long-term calendar in force from 2002. Open on national holidays when Xetra or Euronext can be closed. \[Confirmed\] ([ECB, 14 Dec 2000](https://www.ecb.europa.eu/press/pr/date/2000/html/pr001214_4.en.html)) |
| USD payments (Fedwire Funds) | Federal Reserve Banks | Saturdays, Sundays and the Reserve Banks' holiday schedule. A holiday on a Saturday leaves the Fed open on Friday, where the NYSE closes on Friday. \[Confirmed\] ([Fedwire hours](https://frbservices.org/resources/financial-services/wires/operating-hours.html), [St. Louis Fed](https://www.stlouisfed.org/about-us/resources/legal-holiday-schedule)) |
| USD fixed income (SIFMA) | SIFMA recommendations | Full closes on Columbus Day and Veterans Day, when the NYSE is open; 2 pm ET early closes. SIFMA's early closes do not change the settlement close time. \[Confirmed\] ([SIFMA](https://www.sifma.org/resources/general/holiday-schedule/)) |

### Three findings that shape the schema

1. **Values change over time, so everything is dated.** TARGET had an extra closing day on 31 Dec 2001 and a temporary exception for Greece from 2002 ([ECB 2000](https://www.ecb.europa.eu/press/pr/date/2000/html/pr000525_2.en.html), [ECB 2002](https://www.ecb.europa.eu/press/pr/date/2002/html/pr020228_1.en.html)). \[Confirmed\]
2. **Even the weekend changes.** The Federal Reserve announced that Fedwire Funds and NSS will operate on Sundays and weekday holidays, no earlier than 2028; Fedwire Securities is not included. So the weekend definition is a dated list, and Fedwire Funds and Fedwire Securities are two separate calendars. \[Confirmed\] ([Fed, 9 Oct 2025](https://www.federalreserve.gov/newsevents/pressreleases/other20251009a.htm))
3. **Authorities publish tentative data.** SIFMA issues two years of recommendations each December, and its Japan dates stay tentative until the Bank of Japan confirms them. That maps directly onto `unconfirmed` plus `recheck_date`. \[Confirmed\] ([SIFMA, 17 Dec 2025](https://www.sifma.org/news/press-releases/sifma-issues-2026-and-2027-fixed-income-recommendations-for-full-early-holiday-closes-in-the-u-s-u-k-and-japan))

## Scope

The registry holds the dated operating calendar of each settlement authority, and nothing that is only a trading calendar or a formula.

| In scope | Out of scope (and where it lives) |
| --- | --- |
| Payment-system calendars: TARGET, Fedwire Funds, CHAPS, BOJ-NET, SIC, … | Exchange trading days and sessions (exchange-calendar) |
| Securities-settlement calendars: T2S, Fedwire Securities, DTC, Euroclear, CREST, … | Settlement cycles such as T+1 (fin-conventions, Layer B) |
| Market-association calendars: SIFMA US, UK and Japan | Business-day conventions and roll rules (fin-conventions, Layer A) |
| National banking-day calendars where an authority publishes one (e.g. a central bank's list of bank holidays) | Public-holiday laws by themselves (not a source: hard-won rule 2) |
| Dated weekend definitions, full closures, early closes, settlement cut-off times | Intraday payment-system processing windows beyond the final cut-off \[Guess: revisit in S5\] |
| Joint calendars computed from members (e.g. `NYFD+EUTA`) | Stored joint calendars: always derived, never stored, so they cannot drift |
| CLS settlement-currency calendar | Fixing publication calendars such as SOFR or €STR (fin-conventions, Layer C) \[Likely\] |

The boundary test: if a payment or securities transfer between two banks can or cannot settle on that date, it belongs here.

## Identifiers

The primary key is the **FpML business-centre code** where one exists, and a registry-defined code only where FpML has none.

- **Shape:** mostly the ISO 3166 alpha-2 country code plus two letters for the location: `GBLO` London, `JPTO` Tokyo, `USNY` New York, `CHZU` Zurich. \[Confirmed\] ([FpML 3.0 schemes](https://www.fpml.org/spec/2002/wd-fpml-3-0-2002-04-17/html/schemeDefinitions.html))
- **Exceptions are already in FpML:** `EUTA` = TARGET, a currency area, not a city. The scheme also holds non-city codes such as `NYFD` (New York Fed) and exchange codes. \[Confirmed\] ([FpML issue tracker](https://fpml.org/?p=3209))
- **The scheme is alive:** FpML still adds codes in recent scheme releases (e.g. `UZTA` Tashkent). Vendor the scheme with a `review_by` date, as exchange-calendar does for iso10383. \[Confirmed\] ([FpML set-of-schemes 2-2](https://www.fpml.org/coding-scheme/set-of-schemes-2-2.xml))
- **One business centre may need several calendars.** `USNY` alone does not say whether you mean Fedwire Funds, Fedwire Securities or SIFMA. The registry therefore keys on `calendar_id` and maps it to a business-centre code:

| `calendar_id` | FpML code | Authority |
| --- | --- | --- |
| `EUTA` | EUTA | ECB (TARGET) |
| `NYFD` | NYFD | Federal Reserve Banks (holiday schedule) |
| `US-FEDWIRE-FUNDS` | none | Federal Reserve Banks |
| `US-FEDWIRE-SECURITIES` | none | Federal Reserve Banks |
| `USGS` | USGS | SIFMA |
| `GBLO` | GBLO | Bank of England / UK bank holidays \[Likely\] |

Decided (DIR-002-1): `calendar_id` is the FpML business-centre code where the calendar is exactly what that code means. Calendars no FpML code describes get a registry id `<scope>-<system>` and no FpML code (scope: an alpha-2 code, `EU` or `INTL`; DIR-003-2). A suffix on an FpML code is never used.

## Data model

One record per calendar. Every value that can change carries an `effective_from` list. Every date carries its source and its evidence. This is the lesson of the XBUE hours, built in from schema 1.0.0.

### Calendar record

| Field | Type | Notes |
| --- | --- | --- |
| `calendar_id` | string | Primary key (see Identifiers) |
| `fpml_business_center` | string or null | Checked against the vendored FpML scheme |
| `kind` | enum | `payment_system`, `securities_settlement`, `market_association`, `banking_day`, `fx_settlement` |
| `authority` | object | Name, plus its MIC or LEI where one exists |
| `currency` | ISO 4217 code or null | Checked against the vendored iso4217 snapshot |
| `country` | ISO 3166 code or null | Null for currency areas such as TARGET |
| `timezone` | IANA zone | Needed for cut-offs and early closes |
| `weekend` | dated list | `[{effective_from, days:["SAT","SUN"], source}]`, a list because of Fedwire's planned change |
| `rules` | dated list | Recurring closures, such as "Easter Monday" or "Saturday holiday → open Friday"; see below |
| `closures` | list | Dated full closures, each with `name`, `source`, `status` |
| `early_closes` | list | Date, time and scope (`trading` or `settlement`) |
| `cutoffs` | dated list | Final settlement cut-off per day type |
| `verification` | object | `class`, `coverage` spans with `unconfirmed`, `contradicted_by`, `recheck_date` (exchange-calendar's shape) |
| `note` | string | Primary-source citation |

### Rules and closures

- **Rules generate dates; the registry stores the dates.** The build runs the rules and writes every closure from the rule start to the generation horizon. Consumers read dates and never run rules, so the four wrappers cannot disagree on Easter. \[Likely\] This is exchange-calendar's model.
- **Each closure has a `status`:** `published` (the authority's own list names the date), `rule_derived` (the authority's standing rule, e.g. TARGET's 2000 long-term calendar, applied to a year it hasn't listed yet), `tentative` (SIFMA Japan before BOJ confirmation) or `unconfirmed` with a `recheck_date`. Nothing is hidden behind a label.
- **Observance rules are explicit:** a holiday on Saturday → open Friday (Federal Reserve); a holiday on Sunday → closed Monday. NYSE and the Fed differ here, so it is a per-calendar field, never a global default. \[Confirmed\] ([St. Louis Fed](https://www.stlouisfed.org/about-us/resources/legal-holiday-schedule))
- **Early-close scope matters:** a SIFMA early close is a trading recommendation and "will not affect the closing time for settlements". The field records which. \[Confirmed\] ([SIFMA](https://www.sifma.org/resources/general/holiday-schedule/))

### Joint calendars

Never stored. Computed by every wrapper:

- `all_open(ids, date)` = business day on every member calendar (the usual meaning for a USD/JPY swap rolled on `NYFD+JPTO`)
- `any_open(ids, date)` = business day on at least one member

The cross-language fixture includes joint-calendar queries.

## Sources and verification

Sourcing should be easier than for exchange-calendar: most settlement authorities are central banks or public bodies that publish their calendars openly. \[Likely\]

### Source hierarchy (CONTRIBUTING, day one)

1. **The authority's own publication:** an ECB decision, a Federal Reserve holiday schedule, a SIFMA recommendation, a CSD's notice.
2. **An official gazette**, only where the authority itself says it follows the gazette's bank holidays. Both documents are cited.
3. **Leads, never sources:** QuantLib, the `holidays` library, vendors, press, tradinghours.com.

### Primary sources already found

| Calendar | Primary source | Publishes ahead |
| --- | --- | --- |
| TARGET | [ECB long-term calendar decision (2000)](https://www.ecb.europa.eu/press/pr/date/2000/html/pr001214_4.en.html) and the [ECB public-holidays page](https://www.ecb.europa.eu/ecb/contacts/working-hours/html/index.en.html), which marks TARGET closing days | About 3 years (2026–2028 listed) \[Confirmed\] |
| Fedwire | [Federal Reserve Banks holiday schedules](https://www.frbservices.org/about/holiday-schedules) | 5 years (2026–2030) \[Confirmed\] |
| SIFMA US, UK and Japan | [SIFMA holiday schedule](https://www.sifma.org/resources/general/holiday-schedule/) | 2 years, issued each December; Japan tentative until BOJ confirms \[Confirmed\] |

### Evidence and gates (inherited from exchange-calendar)

- `verification.class`: `reference_compared`, `source_verified`, `single_source`, `ci_unreachable`
- `verification.coverage` spans must tile the generation range: a blocking check, as in exchange-calendar.
- `check_recheck_dates.py` and `check_expiring_sources.py` run on a **daily cron**, not only on push. In exchange-calendar today they run only in `validate.yml` (push and PR), so a date can pass unnoticed. \[Confirmed\]
- `fetcher_status` and live fetchers for the authorities that publish machine-readable pages, with BLOCKED.md for the rest.

### Divergence testing

> **Done in S3.** [ADR 0010](decisions/0010-divergence.md) has the decisions, and [DIVERGENCE.md](DIVERGENCE.md) the result. Both libraries cover TARGET.

- **Reference:** QuantLib calendars, pinned (it has TARGET, US government-bond, Federal Reserve, UK settlement and Japan calendars). \[Likely\] Verify the exact class list when pinning.
- **Second reference:** the `holidays` library's financial calendars, pinned, if they cover TARGET. \[Guess\]
- **Every disagreement gets a verdict:** `library_error`, `registry_error`, `convention_difference`, `unpublished`, stored in `docs/divergence_triage.json`.
- **Environment** locked by `constraints-divergence.txt`.

## Place in the ecosystem

settlement-calendar is a sibling of exchange-calendar, not a child. It depends only on the base registries and the FpML scheme, and fin-conventions F2 depends on it.

*Diagram: settlement-calendar sits beside exchange-calendar, under fin-conventions (QuantOS registries · where settlement-calendar fits)*

iso3166 · countries\
iso10383 · MICs (markets)\
iso4217 · currencies\
FpML scheme · business centres\
exchange-calendar · trading days, sessions · vendors iso3166, iso10383\
settlement-calendar (new) · payment and settlement days · vendors iso4217, iso3166, FpML\
fin-conventions · day counts, rolls, cycles · uses iso4217, iso3166, iso10383\
QLF · DeBou · Tempus\
trading days\
business days (F2)\
pinned via registries.lock

> **Since its v0.4.0, fin-conventions vendors settlement-calendar.** `tools/consumers.json` says what it reads.

Arrows point from a dependency to its user. The dashed line is optional: fin-conventions needs trading days only for exchange-specific conventions. \[Guess\] Each dependency is a vendored snapshot with a `review_by` date and a freshness check, as exchange-calendar does today.

## API and wrappers

The same query surface in Python, JavaScript, Go and Rust, proven identical by one cross-language fixture. Every function takes dates as ISO strings or native dates, and never uses the local clock.

| Function | Returns |
| --- | --- |
| `is_business_day(calendar_ids, date, mode="all")` | bool; `mode` = `all` or `any` for joint calendars |
| `closure(calendar_id, date)` | The closure record (name, status, source) or null |
| `next_business_day` / `previous_business_day(ids, date)` | date |
| `add_business_days(ids, date, n)` | date; `n` may be negative |
| `business_days_between(ids, start, end)` | int, start inclusive and end exclusive (stated in the contract) |
| `early_close(calendar_id, date)` | Time, timezone and scope, or null |
| `cutoff(calendar_id, date)` | Final settlement cut-off, or null |
| `calendars()` / `calendar(calendar_id)` | Metadata, including `generation_range` and verification class |

> [ADR 0007](decisions/0007-answers-and-python-wrapper.md) replaces this table: what each function returns, and when it arrives. The answers are objects that carry their evidence.

### Contract rules

- A date outside `generation_range` raises an error. It never silently answers "business day". \[Guess: the reasonable default; record it in an ADR\]
- A `tentative` or `unconfirmed` closure counts as closed, and the result carries a flag so the caller can see the doubt.
- `business_days_between` is O(1) per query: each wrapper builds a prefix-sum array per calendar at load time. This is also the primitive fin-conventions uses for BUS/252.

### Exports (ADR 0012 shapes)

SQL in four dialects, CSV in four dialects and deterministic Parquet, with tables `calendars`, `weekends`, `closures`, `early_closes`, `cutoffs` and `business_centers`. All drift-checked in CI.

## Initial coverage

About 20 calendars in three tiers, ordered by how many conventions in fin-conventions need them. The G10 currencies first, then the major Asia-Pacific centres, then the market-infrastructure calendars. Codes marked \[Likely\] still have to be checked against the vendored FpML scheme.

| Tier | Calendars | Why first |
| --- | --- | --- |
| 1 (S1) | `EUTA` TARGET, `NYFD`, `US-FEDWIRE-FUNDS`, `US-FEDWIRE-SECURITIES`, `USGS` (SIFMA US), `GBLO`, `JPTO` | EUR, USD, GBP and JPY cover most swap and bond conventions; three sources already confirmed |
| 2 (S3) | `CHZU` (SIC), `CATO`, `AUSY`, `NZAU`/`NZWE` \[Likely\], `SEST` \[Likely\], `NOOS` \[Likely\], `DKCO`, `HKHK`, `SGSI` | The rest of the G10 plus HKD and SGD |
| 3 (S4) | CLS settlement calendar, T2S, SIFMA UK, SIFMA Japan, DTC | FX settlement and securities infrastructure; SIFMA UK and Japan bring the first `tentative` statuses |

Generation range: 2010 onward for tier 1, to match exchange-calendar's backfill depth; 2025 onward for tiers 2 and 3 until backfilled. \[Guess: confirm per source, since archives may not reach 2010\]

> **Tunisia is no longer deferred.** A consumer needs it, so `TN-SGMT` came with release 0.4.0 ([ADR 0009](decisions/0009-tunisia.md)).

Tunisia (BCT) and other MENA centres are deferred until a consumer needs them. Their FpML codes and published calendars still have to be checked.

## Phases

Seven phases from scaffold to publication. S1 is the gate that unblocks fin-conventions F2. Each phase runs in the three-role workflow (planner prompt, executor session, tarball, maintainer applies).

| Phase | Delivers | Exit gate | Release |
| --- | --- | --- | --- |
| S0 Scaffold | Repo shape copied from iso4217 and exchange-calendar; schema 1.0.0; vendored iso4217, iso3166 and FpML snapshots; every integrity gate; daily cron; `release.sh`; ADR 0001 | Empty data validates, CI green, `DRY_RUN=1` release passes | 0.1.0 |
| S1 Tier 1 data | 6 calendars, 2010 onward, rules + generated closures + evidence | Every span sourced or marked; check 6-style coverage tiling passes | 0.2.0 |
| S2 Divergence | QuantLib pinned, triage for every disagreement | Zero untriaged disagreements | 0.3.0 |
| S3 Tier 2 + exports + wrappers | 9 more calendars; SQL, CSV, Parquet; four wrappers; cross-language fixture with joint-calendar probes | All four runners agree byte for byte | **1.0.0** |
| S4 Tier 3 | CLS, T2S, SIFMA UK and Japan, DTC; first `tentative` statuses | Recheck dates set for every tentative date | 1.1.0 |
| S5 Cut-offs + fetchers | Final settlement cut-offs; live fetchers where pages are machine-readable; BLOCKED.md | Fetcher freshness checks green | 1.2.0 |
| S6 QLF readiness | QLF manifest, `health.json` for Sentinel, `registries.lock` entry | QLF manifest generated at the released tag | 1.3.0 |

## Risks and open decisions

The biggest risk is scope: an 8th registry competes with exchange-calendar's phases 4b to 6 and with bringing asset-identifiers and corporate-actions up to standard before QLF starts.

### Risks

| Risk | Mitigation |
| --- | --- |
| Calendar sprawl: several calendars per city (Fedwire Funds, Fedwire Securities, SIFMA) | `calendar_id` separate from the FpML code; `kind` field; tiered coverage |
| Archive depth: authorities may not publish calendars back to 2010 | Mark the gap as `unpublished` and use Wayback captures of the authority's own page, as for XBUE |
| Fedwire's planned 7-day operation (no earlier than 2028) | Weekend is a dated list from schema 1.0.0; a recheck date on the Fed announcement |
| Gazette inference sneaking in ("national holiday, so the payment system is closed") | Rule-2 lint: a `rule_derived` closure must cite the authority's standing rule, not only a law |
| Overlap with exchange-calendar tooling drifting apart | Copy, don't share code (each registry owns its own repo); cite rule IDs such as `ec/H7` |

### Decisions for you

1. **Order:** settlement-calendar S0–S1 in parallel with fin-conventions F0–F1 (recommended), or sequentially before it.
2. **`calendar_id` policy:** decided, see Identifiers (DIR-002-1).
3. **Out-of-range behaviour:** raise an error (recommended) or return "unknown".
4. **Tier 1 history depth:** 2010 (matches exchange-calendar) or 2020 (faster first release).
5. **QLF inclusion:** same rule as fin-conventions; decided later, manifest shipped from S0.
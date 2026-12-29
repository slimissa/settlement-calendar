# settlement-calendar: roadmap to perfection (v2, exchange-calendar parity)

As of 2026-12-23 (first written 2026-11-21) · Owner: Le P'tit · Repo: `slimissa/settlement-calendar` · Design: `docs/DESIGN.md`

Confidence tags: [Confirmed] = read in a primary source or a sibling repo today · [Likely] = strong inference · [Guess] = gap filled, verify before relying on it.

**What changed from v1:** v1 copied the iso10383 engineering bar but under-specified the calendar machinery. settlement-calendar is a calendar registry, so its benchmark is `slimissa/exchange-calendar`, component by component (§2). It also takes in exchange-calendar's late lessons on day one, so it never needs the equivalent of exchange-calendar's phases 4d (verification audit) and 4f (schema v3).

**Amended 2026-12-23** (control directives 001 to 003): qlf-sentinel's client contract replaces `health.json`; new calendar ids; city calendars are researched before system calendars. Where this file and an accepted ADR differ, the ADR wins.

---

## 0. The goal in one paragraph

settlement-calendar records when money and securities can move: the dated operating calendars, closures, early closes, operating hours and cut-offs of payment systems, securities depositories and market associations. **Perfect = correct + fully covered + machine-checked.**
- **Correct:** every date is sourced to the authority's own publication or carries an explicit status.
- **Fully covered:** every entry in the coverage universes (§1.2) has a record or a verdict.
- **Machine-checked:** every claim in the docs is verified by CI, and every date-driven check runs daily.

---

## 1. Definition of Done

### 1.1 Correctness

- [ ] Every closure, early close, operating-hours change and cut-off cites the **authority's own document**. A public-holiday law alone is never a source (hard-won rule 2).
- [ ] Every closure has a `status`: `published`, `rule_derived` (the authority's standing rule applied to an unlisted year), `predicted` (with `predicted_reason`, `predicted_as_of`, `prediction_confidence`), `tentative` or `unconfirmed` + `recheck_date`.
- [ ] `verification.class` is **derived, never authored** (exchange-calendar's `derive_verification.py` model), and `--check` fails on drift. [Confirmed: exchange-calendar VERIFICATION_CONTRACT.md]
- [ ] `verification.coverage` spans tile `generation_range`; `covers_to` is recorded **per source document** (exchange-calendar defers this to its 3.0.0; settlement-calendar has it at 1.0.0).
- [ ] Every calendar with a reference-library equivalent is compared weekly; every disagreement has a triage verdict.
- [ ] Ground-truth fixtures for each tier 1 calendar for at least one full year, taken by hand from the authority's page (exchange-calendar's `tests/ground_truth/*_2025.json` model). [Confirmed: those files exist]
- [ ] Ad hoc closures (national mourning days, emergencies) are a separate list with their own source. Example: the UK bank holiday for the Queen's funeral on 19 Sep 2022 [Confirmed]; whether CHAPS closed that day is [Likely] and must be sourced.

### 1.2 Full coverage

| Universe (vendored, with `review_by`) | Full coverage = |
| --- | --- |
| Every active ISO 4217 currency | Mapped to its payment-system calendar, or a verdict (`no_rtgs_published`, `dollarised`, `uses_other_currency_calendar`) |
| Every FpML business-centre code that fin-conventions references | A calendar record |
| The securities-settlement systems behind exchange-calendar's 74 MICs [Confirmed: 74] | A calendar record, or a verdict |
| CLS settlement currencies | One CLS calendar entry per currency [Likely: verify CLS's publication] |
| Every calendar × every year in `generation_range` | Coverage spans with sources, `unpublished` or `predicted` |

### 1.3 Engineering

The iso10383 bar (one JSON source of truth, exports ×9, four wrappers, cross-language fixture `--strict`, CLI, `release.sh` with E1–E8 and H1–H10, `registry_release.json`, release claims, checksums, facts, verification report per release; the release manifest carries the checksums) **plus every exchange-calendar component in §2**.

---

## 2. Component parity with exchange-calendar

Each row: what exchange-calendar has today (read from `main` on 2026-11-21), what settlement-calendar builds, and the phase. [Confirmed for the left column; the right column is the plan.]

### 2.1 Data and build

| exchange-calendar | settlement-calendar | Phase |
| --- | --- | --- |
| `exchanges/<MIC>.json`, one file per exchange, assembled by `tools/build.py` into `calendar.json` | `calendars/<calendar_id>.json`, assembled by `tools/build.py` into `settlement_calendar.json` | S0 |
| `tools/generate_dates.py` recurrence engine + `docs/recurrence_rules.md` (Easter, weekend adjustment) | Same engine shape, plus **observance rules per calendar** (Saturday → Friday open for the Fed, Sunday → Monday) and dated weekends | S1 |
| `ad_hoc_closures` + `tests/ad_hoc_expected.py` | `ad_hoc_closures` with status (`closed`, `delayed_open`, `early_close`) and source | S1 |
| `sessions`, `tools/regular_hours.py`, ADR 0013 (the close = end of the closing auction) | `operating_hours` and `cutoffs`, dated; an ADR defining "the cut-off" (the final customer-payment cut-off vs the interbank close) | S6 |
| `predicted` dates + `tools/verify_predicted_dates.py` + `docs/predicted_dates_pending.md` (Islamic holidays) | Same, for payment systems on lunar calendars (Gulf, Egypt, Indonesia, …) and announced-but-unscheduled changes | S7 |
| `confidence` export + `tools/derive_confidence.py` | Same: confidence per calendar-year, derived | S4 |

### 2.2 Sources and fetchers

| exchange-calendar | settlement-calendar | Phase |
| --- | --- | --- |
| `tools/update_from_exchange.py` + weekly `update-exchange.yml` (auto-PR) | `tools/update_from_authority.py` + weekly `update-authority.yml` | S5 |
| `tools/fetch_render.py`, Playwright render mode (ADRs 0009, 0010) | Same, for JS-rendered authority pages | S5 |
| `fetcher_manifest.json`, `fetcher_status` (implemented / ci_unreachable / blocked / none) | Same enum | S5 |
| `BLOCKED.md` + `tools/summarize_blocked.py` | Same | S5 |
| `live-fetcher-check.yml` (weekly) + `tools/live_fetcher_check.py` | Same | S5 |
| Removal guard: a fetcher cannot silently delete an entry (`BLOCKED_BY_REMOVAL`, ADR 0008, `check_removed_entries.py`) | Same, from the first fetcher | S5 |
| `check_fetcher_freshness.py` | Same | S5 |

### 2.3 Verification and divergence

| exchange-calendar | settlement-calendar | Phase |
| --- | --- | --- |
| `docs/VERIFICATION_CONTRACT.md`; four classes `reference_compared`, `source_verified`, `single_source`, `ci_unreachable` | Same four classes, derived | S0 (schema), S2 (derivation) |
| `tools/derive_verification.py --check` | Same | S2 |
| `verification.coverage` with `contradicted_by`, `unconfirmed`, `recheck_date` | Same, plus `covers_to` per source document | S0 |
| `check_verification.py`, `check_stale_verifications.py`, `docs/verifications/` | Same, **in CI from day one** (exchange-calendar v2.28.0 shipped with `check_verification.py` failing because nothing ran it [Confirmed: handoff brief]). `docs/verifications/` is created by the first re-reading that has something to report | S2 |
| `divergence.yml` weekly; `divergence_test.py`, `divergence_pins.py`, `divergence_report.py`; `docs/DIVERGENCE.md` regenerated Mondays; `docs/divergence_triage.json` | Same, against QuantLib and `holidays`, both pinned, in one tool, `tools/divergence.py`. The page is regenerated by hand: the weekly job writes nothing (D59) | S3 |
| `constraints-divergence.txt` | Same | S3 |
| Per-exchange tests (`test_<exchange>_holidays.py`) | Per-calendar tests (`test_<calendar>_closures.py`) | S1 onward |
| `test_check_partition.py` (coverage tiling) | Same | S0 |

### 2.4 Integrity and docs

| exchange-calendar | settlement-calendar | Phase |
| --- | --- | --- |
| `check_recheck_dates.py`, `check_expiring_sources.py` (push and PR only) | Same, **plus a daily cron** | S0 |
| `check_stale_year_urls.py` with an expiring allowlist | Same | S0 |
| `check_country_codes.py`, `check_mic_codes.py`, `mic_allowlist.json` | `check_currency_codes.py`, `check_country_codes.py`, `check_business_centers.py` (FpML) + allowlist | S0 |
| Vendored iso3166 and iso10383 snapshots with `review_by` | Vendored iso4217, iso3166 and FpML snapshots with `review_by` | S0 |
| `docs/facts.json`, `update_facts.py`, `check_doc_facts.py`, `gen_readme_table.py` | Same | S0 |
| `schema_audit.py` + `docs/schema-audit.md` | Same, run before every schema bump | S4 |
| `docs/status_at_semantics.md`, `docs/update_semantics.md`, `docs/DRIFT.md` | `docs/query_semantics.md` (what `is_business_day`, `can_settle_at` and joint calendars mean), `update_semantics.md`, `DRIFT.md` | S0 (semantics), S5 |
| `docs/CONSUMERS.md`, `las_shell_integration.md`, `MARKET_CONTEXT_SPEC.md` | `docs/CONSUMERS.md` covering fin-conventions, corporate-actions, DeBou, Tempus, LAS_Shell | S9 |
| `rust-verify.yml` | Same, with the Rust wrapper (D60) | S4 |

### 2.5 Contracts exchange-calendar had to change later, fixed at 1.0.0

| exchange-calendar's later change | settlement-calendar at 1.0.0 |
| --- | --- |
| `is_open` meaning changes in 3.0.0 (any session → regular hours only); `in_session` added as an alias in 4d2 | `is_business_day` (date) and `can_settle_at` (datetime, uses cut-offs) are separate functions from the start; no alias needed |
| `covers_to` per source document (4f) | Required field at 1.0.0 |
| Dated sessions (4f) | `operating_hours` and `cutoffs` are dated lists at 1.0.0 |
| Prediction fields (4e) | `predicted_reason`, `predicted_as_of`, `prediction_confidence` in schema 1.0.0, even before S7 fills them |
| Hours verification added late (4b) | `verification.hours` in schema 1.0.0 |

---

## 3. Phases

Phase names follow exchange-calendar's history, so lessons map one to one.

| Phase | exchange-calendar equivalent | Delivers | Exit gate (machine-checked) | Release |
| --- | --- | --- | --- | --- |
| **S0 Scaffold + docs/facts** | Phase 1 | Repo shape; schema 1.0.0 with every field in §2.5; integrity gates; daily cron; `release.sh`; snapshots; ADR 0001; `query_semantics.md`; qlf-sentinel client contract CC-1 to CC-5 | Empty data validates; CI green; `DRY_RUN=1` passes; each gate has a failing test (H10) | 0.1.0 |
| **S1 Tier 1 data** | — | `EUTA`, `NYFD`, `US-FEDWIRE-FUNDS`, `US-FEDWIRE-SECURITIES`, `USGS`; `GBLO` and `GB-CHAPS`, `JPTO` and `JP-BOJNET`; the `USNY` research item; ADR on sources for city calendars; recurrence engine; ad hoc list; ground-truth fixtures; per-calendar tests; Python wrapper | Coverage tiles 2025 → horizon; every closure sourced or marked | 0.2.0 |
| **S2 Verification contract** | Phase 4d | Derived classes; `check_verification.py` in CI | `derive_verification.py --check` green | 0.3.0 |
| **S2b Tunisia** | — | `TN-SGMT` for 2026 and 2027, with the doubts of its lunar feasts; K4 and K8 widened ([ADR 0009](decisions/0009-tunisia.md)) | The numbers of the exchange's bulletins equal the counted days | 0.4.0 |
| **S3 Divergence** | Phase 2 | Every calendar compared with QuantLib and `holidays`; triage; a gate that needs no library; weekly divergence workflow ([ADR 0010](decisions/0010-divergence.md)). The Rust verify workflow moved to S4 | Zero untriaged disagreements | 0.5.0 |
| **S4 Tier 2 + distribution** | — | City calendars first, then their payment systems (for example `CATO` / `CA-LYNX`, `CHZU` / `CH-SIC`): `CHZU`, `CATO`, `AUSY`, NZD, SEK, NOK, `DKCO`, `HKHK`, `SGSI`, `BRSP`/`BRBD` (for BUS/252); exports ×9; JS, Go, Rust, with the Rust verify workflow, `rust-verify.yml`, moved here from S3 (D60); `next_business_day`, `previous_business_day` and `add_business_days` in the four wrappers (ADR 0007, D43); fixture with joint calendars; `setcal` CLI; confidence export; schema audit | Four runners agree byte for byte, `--strict` | 0.6.0, then **1.0.0**, by session as below |
| **S5 Fetchers** | Phase 3 | `update_from_authority.py`, render mode, manifest, BLOCKED.md, live check, removal guard | Every calendar has a `fetcher_status`; freshness green | 1.1.0 |
| **S6 Hours and cut-offs** | Phase 4b | Dated operating hours and cut-offs, verified per ADR; Fedwire's funds-transfer day (9:00 pm ET previous day to 7:00 pm ET) as the first record [Confirmed: frbservices.org] | `verification.hours` on every tier 1–2 calendar | 1.2.0 |
| **S7 Predictions** | Phase 4e | Lunar-calendar payment systems; reconciliation tool and pending list | No predicted date older than its recheck date | 1.3.0 |
| **S8 Currency universe + tier 3** | Phase 4h | Every active ISO 4217 currency mapped or given a verdict; `EU-T2S`, DTC, Euroclear, CREST, `INTL-CLS-<CCY>`, SIFMA UK and Japan | `check_coverage.py` = 100% on every universe | 1.4.0 |
| **S9 Backfill + consumers** | Phases 4c, 4g | Tiers 1–2 back to 2010 where archives allow (Wayback of the authority's own page); `CONSUMERS.md`; fin-conventions and corporate-actions alignment | Coverage tiles 2010 → horizon for tiers 1–2 | 1.5.0 |
| **S10 Sentinel** | Phase 5 | The client contract complete at every tag; the verification contract enforced continuously | Sentinel reads the repo green | 1.6.0 |
| **S11 Publication** | Phase 6 | PyPI, npm, crates.io; QLF manifest at the tag, if a written spec exists; `registries.lock` | Published packages pass the fixture | 1.7.0 |

**Phase S4 is several sessions** (D65, in [ADR 0011](decisions/0011-currencies-audit-and-announcements.md)). Its exit gate is the
one above.

| Session | Delivers | Release |
| --- | --- | --- |
| X-sc | True statements, current pins, the audit of the reference libraries | none |
| S4a | A yes or no and the steps in Python; the JavaScript wrapper | none |
| S4b | The Go and Rust wrappers, `rust-verify.yml`, the strict comparison of the four | 0.6.0 |
| S4c | Exports, `setcal`, the confidence export, the schema audit | none |
| S4d and after | The calendars of Tier 2, a few currencies in each session | **1.0.0** after the last one |

The items that qlf-sentinel adds to its client contract are declared during S4, once it has their wording.

---

## 4. Calendar-driven work

A session here that changes a date announces it before the release (D64).

| When | Session | Why |
| --- | --- | --- |
| Every December | SIFMA refresh (next two years) | SIFMA publishes each December [Confirmed] |
| On Bank of Japan confirmation | SIFMA Japan: `tentative` → `published` | Japan dates are tentative until BoJ confirms [Confirmed] |
| Yearly | ECB adds a year of TARGET closing days | ECB page lists about three years ahead [Confirmed] |
| When announced | Fedwire 7-day operation date (no earlier than 2028) | New dated weekend entry [Confirmed: Fed, 9 Oct 2025] |
| After each lunar holiday | Predicted → published reconciliation | Same process as exchange-calendar |

---

## 5. What this roadmap does not cover

- Exchange trading days and sessions (exchange-calendar).
- Settlement cycles and conventions (fin-conventions).
- Sequencing between registries (`PARALLEL-BUILD-PLAN.md`, updated to these phase numbers).
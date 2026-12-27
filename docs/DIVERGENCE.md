# Divergence from reference libraries

`make divergence` writes this page from [the result](divergence.json) and
[the verdicts](divergence_triage.json). Do not edit it. [ADR 0010](decisions/0010-divergence.md) has
the decisions and their reasons.

## What this comparison cannot prove

- **Agreement is not proof.** For the years that no authority has published, the registry and the
  libraries apply the same rules. They can be wrong together, and two sources that copy the same rule
  are one source.
- **It says nothing of the doubt.** A doubtful day is compared like the others. Read its `evidence`.
- **A library is not an authority.** No date of this registry comes from one. A disagreement says
  where to read again.
- **Only days are compared.** An early close is an open day here, and no hour is compared.

What it can show is a slip: a day that somebody forgot, or typed a day too early.

## What was compared

The versions are QuantLib 1.44.1 and holidays 0.111. Every day of a calendar's range that is not in its weekend is compared.

| Calendar | Library | Reference | Days compared | Days of years it does not know | Disagreements |
| --- | --- | --- | --- | --- | --- |
| `EUTA` | QuantLib | `TARGET()` | 19567 | 0 | 0 |
| `EUTA` | holidays | `financial XECB` | 19567 | 0 | 0 |
| `GB-CHAPS` | QuantLib | `UnitedKingdom(Settlement)` | 1043 | 0 | 0 |
| `GB-CHAPS` | holidays | `country GB, ENG` | 1043 | 0 | 0 |
| `GBLO` | QuantLib | `UnitedKingdom(Settlement)` | 19567 | 0 | 0 |
| `GBLO` | holidays | `country GB, ENG` | 19567 | 0 | 0 |
| `JP-BOJNET` | QuantLib | `Japan()` | 19306 | 0 | 0 |
| `JP-BOJNET` | holidays | `country JP, bank and public` | 19306 | 0 | 0 |
| `JPTO` | QuantLib | `Japan()` | 19306 | 0 | 0 |
| `JPTO` | holidays | `country JP, bank and public` | 19306 | 0 | 0 |
| `NYFD` | QuantLib | `UnitedStates(FederalReserve)` | 19567 | 0 | 0 |
| `NYFD` | holidays | `financial XFED` | 19567 | 0 | 0 |
| `TN-SGMT` | QuantLib | QuantLib has no calendar for Tunisia. | - | - | - |
| `TN-SGMT` | holidays | `country TN` | 522 | 0 | 3 |
| `US-FEDWIRE-FUNDS` | QuantLib | `UnitedStates(FederalReserve)` | 783 | 0 | 0 |
| `US-FEDWIRE-FUNDS` | holidays | `financial XFED` | 783 | 0 | 0 |
| `US-FEDWIRE-SECURITIES` | QuantLib | `UnitedStates(FederalReserve)` | 19567 | 0 | 0 |
| `US-FEDWIRE-SECURITIES` | holidays | `financial XFED` | 19567 | 0 | 0 |
| `US-SIFMA-SETTLEMENT` | QuantLib | `UnitedStates(GovernmentBond)` | 1043 | 0 | 1 |
| `US-SIFMA-SETTLEMENT` | holidays | `financial XSIF` | 1043 | 0 | 1 |
| `USGS` | QuantLib | `UnitedStates(GovernmentBond)` | 1043 | 0 | 0 |
| `USGS` | holidays | `financial XSIF` | 1043 | 0 | 0 |
| `USNY` | QuantLib | `UnitedStates(FederalReserve)` | 19567 | 0 | 0 |
| `USNY` | holidays | `financial XFED` | 19567 | 0 | 0 |

## Each disagreement

### `TN-SGMT`: 2026-05-26, 2026-05-29

| Date | The registry | Its evidence | Library | It says |
| --- | --- | --- | --- | --- |
| 2026-05-26 | open | `published` | holidays | closed, "Day of Arafah (estimated)" |
| 2026-05-29 | open | `published` | holidays | closed, "Eid al-Adha Holiday (estimated)" |

**`library_error`:** The library estimates a day of Arafah and a third day of Eid al-Adha. The exchange's list has the feast on 27 and 28 May only, and its bulletins no. 8845 of 22 May and no. 8848 of 29 May leave room for two closures in that week. The second one is itself the bulletin of 29 May.

- [Holidays (2026), as captured on 2026-05-14](https://web.archive.org/web/20260514231213/https://tunis-stockexchange.com/en/jours-feries), read on 2026-12-27
- [Bulletin Officiel no. 8845](https://tunis-stockexchange.com/sites/default/files/2026-05/Bull20260522.pdf), read on 2026-12-27
- [Bulletin Officiel no. 8848](https://tunis-stockexchange.com/sites/default/files/2026-05/Bull20260529.pdf), read on 2026-12-27

### `TN-SGMT`: 2027-03-12

| Date | The registry | Its evidence | Library | It says |
| --- | --- | --- | --- | --- |
| 2027-03-12 | closed | `unconfirmed` | holidays | open |

**`unpublished`:** The depository has Eid al-Fitr on 10, 11 and 12 March, and the exchange on 9, 10 and 11 March. The library estimates the same days as the exchange. Nothing settles the day before the feast is announced, so it counts as closed and is unconfirmed.

- [Jours fériés (Holidays 2027)](https://www.tunisieclearing.com/tc/fr/jours-feries), read on 2026-12-27
- [Holidays (2027)](https://tunis-stockexchange.com/en/jours-feries), read on 2026-12-27

### `US-SIFMA-SETTLEMENT`: 2026-04-03

| Date | The registry | Its evidence | Library | It says |
| --- | --- | --- | --- | --- |
| 2026-04-03 | closed | `published` | QuantLib | open |
| 2026-04-03 | closed | `published` | holidays | open |

**`convention_difference`:** On Good Friday 2026 SIFMA recommended an early close at 12:00 for trading, and that the day should not be a good one for settlement. The two libraries give the days of trading, as USGS does, and this calendar gives those of settlement.

- [SIFMA Fixed Income Market Close Recommendations in the U.S., the U.K., and Japan for Good Friday & Easter Monday Holidays](https://www.sifma.org/news/press-releases/sifma-fixed-income-market-close-recommendations-in-the-u-s-the-u-k-and-japan-for-good-friday-easter-monday-holidays-2026), read on 2026-12-23

# Source notes

Some sources disagree with each other, or leave a question open. This page says what each one states, where to
read it, and what the registry does about it. It describes the texts and does not reprint them. Every date and
its citation are in [`calendars/`](../calendars), and the reasons are in
[ADR 0003](decisions/0003-recurrence-and-first-calendars.md).

Five sources come back below:

| Name here | Document | Read on |
| --- | --- | --- |
| SIFMA's schedule | [Holiday Schedule](https://www.sifma.org/resources/guides-playbooks/holiday-schedule), U.S. section, 2026 to 2028 | 2026-12-23 |
| SIFMA's archive | [U.S. Holiday Archive](https://www.sifma.org/resources/guides-playbooks/us-holiday-archive), 2025 | 2026-12-23 |
| The Good Friday release | [SIFMA's recommendations for Good Friday and Easter Monday 2026](https://www.sifma.org/news/press-releases/sifma-fixed-income-market-close-recommendations-in-the-u-s-the-u-k-and-japan-for-good-friday-easter-monday-holidays-2026) | 2026-12-23 |
| The Reserve Banks' schedule | [Holiday Schedules](https://www.frbservices.org/about/holiday-schedules/), 2026 to 2030 | 2026-12-23 |
| The archived schedule | [The same page as archived on 2025-05-27](https://web.archive.org/web/20250527141302/https://www.frbservices.org/about/holiday-schedules), 2025 to 2029 | 2026-12-24 |

SIFMA publishes recommendations. Each firm decides for itself, and SIFMA may change them.

## Good Friday 2026: trading and settlement differ

| Source | What it says about 2026-04-03 |
| --- | --- |
| The Good Friday release, on trading | An early close at 12:00 |
| The Good Friday release, on settlement | Not a good settlement day |
| The Reserve Banks' schedule | Not a holiday |

**There are two calendars** (D17). `USGS` has an early close at 12:00, with `scope: trading`, and the day is a
business day. `US-SIFMA-SETTLEMENT` is closed. `NYFD` and the Fedwire calendars are open. All these answers are
`published`.

## Full closes on days when the Reserve Banks are open

On six days, SIFMA recommends a full close and the Reserve Banks do not list a holiday:

| Date | SIFMA's occasion | SIFMA's source | Reserve Banks' source |
| --- | --- | --- | --- |
| 2025-04-18 | Good Friday | SIFMA's archive | The archived schedule |
| 2026-07-03 | Independence Day (observed) | SIFMA's schedule | The Reserve Banks' schedule |
| 2027-03-26 | Good Friday | SIFMA's schedule | The Reserve Banks' schedule |
| 2027-06-18 | Juneteenth | SIFMA's schedule | The Reserve Banks' schedule |
| 2027-12-24 | Christmas Day | SIFMA's schedule | The Reserve Banks' schedule |
| 2028-04-14 | Good Friday | SIFMA's schedule | The Reserve Banks' schedule |

These pages do not say whether bonds settle on those days. A full close for trading does not prove that nothing
settles, and an open Fedwire does not prove that the market settles.

**`USGS` is closed on all six, as `published`.** `US-SIFMA-SETTLEMENT` is closed too, as `unconfirmed`: the
answer carries a flag, and each date has a `recheck_date` by which it must be looked at again (D6, D17).

## Presidents Day 2028: a mark that names another country

SIFMA's schedule lists 2028-02-21 in its U.S. section, and makes it subject to confirmation by the Bank of Japan.
The Reserve Banks' schedule lists the same day as a holiday, with no reservation.

**`USGS` records it as `tentative`**, because that is what SIFMA wrote (D20). The mark looks like a mistake, but
correcting an authority is guessing. `NYFD`, the Fedwire calendars and `US-SIFMA-SETTLEMENT` have the day as
`published`, cited to the Reserve Banks.

## A holiday on a Saturday

Two dates of 2028 show that the two authorities treat a Saturday differently.

| Date | SIFMA's schedule | The Reserve Banks' schedule |
| --- | --- | --- |
| 2028-01-01, New Year's Day | No full close. An early close at 14:00 on Friday 2027-12-31 | Not observed: open on the Friday before |
| 2028-11-11, Veterans Day | A full close on the Saturday itself | Not observed: open on the Friday before |

**Each calendar follows its own authority** (D18). `USGS` has a closure on Saturday 2028-11-11 and an early close
on 2027-12-31, and nothing on 2028-01-01. The calendars that follow the Reserve Banks have no entry for either
Saturday. No answer changes: a Saturday is a weekend day in all of them.

## Fedwire Funds after 2027

The Federal Reserve Board plans for the Fedwire Funds Service to open on Sundays and on weekday holidays "in 2028
or 2029" ([its notice of 9 October 2025](https://www.federalreserve.gov/newsevents/pressreleases/files/other20251009a1.pdf)).
It gives no date. It says that longer hours for the Fedwire Securities Service are not being considered at this
time.

**`US-FEDWIRE-FUNDS` ends on 2027-12-31**, and a question about a later day raises an error (D4, D16). Its last
span has a `recheck_date`. `US-FEDWIRE-SECURITIES` goes on.

## The weekend of the two SIFMA calendars

SIFMA's pages do not state the weekend. The
[page of the Fedwire Securities Service](https://www.frbservices.org/resources/financial-services/fedwire-securities-resources/fedwire-securities-service-schedule-fedpayments-manager-securities-hours-availability/),
read on 2026-12-23, says that the Reserve Banks close on all Saturdays and Sundays.

**`USGS` and `US-SIFMA-SETTLEMENT` cite that page for their weekend**, and their `note` says so. It is the service
on which these securities settle, not a statement by SIFMA.

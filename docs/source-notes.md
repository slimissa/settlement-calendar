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

SIFMA's and the Reserve Banks' pages do not say whether bonds settle on those days. A full close for trading does not prove that nothing
settles, and an open Fedwire does not prove that the market settles.

**`USGS` is closed on all six, as `published`.** `US-SIFMA-SETTLEMENT` is closed too, as `unconfirmed`: the
answer carries a flag, and each date has a `recheck_date` by which it must be looked at again (D6, D17).

## 2026-07-03: what DTC and NSCC say

Two other documents speak about one of those six days. Both were read on 2026-12-25.

| Source | What it says about 2026-07-03 |
| --- | --- |
| [DTC's schedule for 2026](https://www.dtcc.com/-/media/Files/pdf/2025/10/15/23036-25.pdf), a plan of 15 October 2025 | Open for limited settlement services, with the same mark as Good Friday, 2026-04-03 |
| [NSCC's notice of 5 June 2026](https://www.dtcc.com/Globals/PDFs/2026/June/05/a9778) | Closed. Nothing settles in its netting service. DTC takes a limited set of delivery orders |

**The day stays `unconfirmed`.** It looks like Good Friday, on which SIFMA said that settlement was not good, but
neither text is SIFMA's advice on settlement.

## The Reserve Banks' pattern

The Reserve Banks' schedule lists dates, year by year. It does not say that a holiday is the third Monday of
January. The Federal Reserve's own
[accounting manual](https://www.federalreserve.gov/aboutthefed/chapter-6-reporting-requirements.htm), paragraph
60.52, read on 2026-12-24, does. It gives the pattern of the eleven holidays and what happens on a Saturday and on a
Sunday, and it names Fedwire Funds and Fedwire Securities among the services that stop.

**The dates cite the schedule, and the rules cite the manual.** The rules give every date that the schedule lists
from 2025 to 2030. The manual does not say since when a rule applies, so each rule starts with the calendar's
range.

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

## Tokyo: a holiday law, and a text that closes banks

The [Cabinet Office's page](https://www8.cao.go.jp/chosei/shukujitsu/gaiyou.html), read on 2026-12-24 and in
Japanese, lists the national holidays of 2026 and 2027 and gives the text of the Act. That does not close a bank.
Article 5 of the
[Order for Enforcement of the Banking Act](https://www.japaneselawtranslation.go.jp/en/laws/view/3602/en), read the
same day in translation, does: it names the holidays of the Act, 31 December to 3 January, and Saturdays. It does
not name Sundays.

- **The dates** cite the page for a national holiday and the Order for the other days.
- **The weekend** cites the Bank of Japan, which is closed on Saturdays and Sundays.
- **The names** in English are translations made here, because the page is in Japanese.
- **From 2028 the dates are predicted.** The page says that the equinoxes are announced each February for the next
  year. It also shows that a special law moved three holidays in 2020 and in 2021. No prediction can know that.

## BOJ-NET: one sentence covers funds and bonds

The [Bank of Japan's schedule](https://www.boj.or.jp/en/about/outline/holi.htm), read on 2026-12-24, lists the days
on which its offices are closed. Two more of its documents say what that means for its system:

| Document | Read on | What it says |
| --- | --- | --- |
| [Rules for the use of BOJ-NET, common part](https://www5.boj.or.jp/bojnet/saisoku/01/1index.htm), as of 7 December 2026, Part 1, chapter V, section 1, in Japanese | 2026-12-26 | The system runs on the business days of the Bank |
| [Regulations on the book-entry system](https://www.boj.or.jp/en/paym/jgb_bes/data/fyoryo01.pdf), Article 4 | 2026-12-25 | The holidays for government bonds are the holidays of the Bank. The Bank may close on another day, or open on a holiday |

The sentence is 「日銀ネットは、日本銀行の営業日に運行します。」, in English "BOJ-NET runs on the business days of the
Bank of Japan". The translation was made here. The next sentences of the section speak of funds transfers, foreign
exchange settlement and government bonds together.

**`JP-BOJNET` has the holidays of the Bank for both services** (D48, in
[ADR 0008](decisions/0008-verification-contract.md)). If the Bank closes or opens its bond services alone one day, that day
becomes an ad hoc entry.

## London: the Act and the list

The [Banking and Financial Dealings Act 1971](https://www.legislation.gov.uk/ukpga/1971/80) says what a bank holiday
is: a day on which nobody can be made to pay. [GOV.UK](https://www.gov.uk/bank-holidays) lists the days. Both were
read on 2026-12-24, for England and Wales, and they do not name the same days.

| Day | Schedule 1 of the Act | GOV.UK's list |
| --- | --- | --- |
| New Year's Day, Good Friday, the first Monday of May, Christmas Day | Not named | Listed |
| Easter Monday, the last Mondays of May and August | Named | Listed |
| 26 December 2026, a Saturday | Named | Not listed. Monday 28 December is, as the substitute day |

**`GBLO` follows the list.** The Act explains part of the gap. It takes Good Friday and Christmas Day as its measure
of a day on which nobody has to pay, and a proclamation can add a day or replace one.

**The weekend cites the Bank of England**, which runs CHAPS from Monday to Friday. Section 3(1) of the Act makes Saturday
a non-business day for bills of exchange only. If CHAPS opens on a weekend day one day, `GBLO` does not follow by
itself (D26).

**From 2030 the dates are predicted,** because a proclamation can move a holiday. The pattern gives every date listed from 2021 to 2029 but four, and one date
that is not listed. All five come from events: in 2022 the Spring bank holiday moved to 2 June, two days were added
that year, and one was added in 2023.

## CHAPS after 2028

[The Bank of England](https://www.bankofengland.co.uk/payments/chaps) says that CHAPS runs from Monday to Friday, except
on bank or public holidays in England and Wales. Its
[paper of May 2026](https://www.bankofengland.co.uk/paper/2026/cp/extending-rtgs-and-chaps-settlement-hours-next-steps)
proposes to settle on one weekend day, most likely Sunday, and on most bank holidays, not before 2029. Christmas Day and
New Year's Day would stay closed. Both pages were read on 2026-12-24.

**`GB-CHAPS` ends on 2028-12-31**, and a question about a later day raises an error (D4, D28). The paper is a proposal,
so no later day is recorded, open or closed.

## Tunisia: two lists for 2027, and the numbers of the bulletins

The Central Bank's [page on payment systems](https://www.bct.gov.tn/bct/siteprod/page.jsp?id=96), section 7, says that the
normal hours of SGMT are its own working hours, Monday to Friday. No list of its holidays was found. An
[order of 12 January 2016](https://www.cmf.tn/sites/default/files/pdfs/reglementation/textes-reference/reglement%20_TC_fr.pdf),
article 37, says that the business days of the central securities depository coincide with those of the exchange and of the
Central Bank, and that the depository publishes the holidays of the next year on its site. All the pages of this section were
read on 2026-12-27.

**For 2027 the two lists disagree on both Eids:**

| Holiday | [Tunis Stock Exchange](https://tunis-stockexchange.com/en/jours-feries) | [Tunisie Clearing](https://www.tunisieclearing.com/tc/fr/jours-feries), the depository | `TN-SGMT` |
| --- | --- | --- | --- |
| Eid al-Fitr, marked | 9, 10 and 11 March | 10, 11 and 12 March | 10 and 11 `tentative`, 9 and 12 `unconfirmed` |
| Eid al-Adha, marked | 16 and 17 May | 17 and 18 May | 17 `tentative`, 16 and 18 `unconfirmed` |
| Islamic New Year, marked | 6 June | 6 June | `tentative` |
| Mawlid, marked | 14 August | 14 August | `tentative` |
| 1 January, 20 March, 9 April, 1 May, 25 July, 13 August, 15 October, 17 December | The same | The same | `published` |

- **The mark differs.** The exchange writes that these days depend on the lunar calendar. The depository writes that they
  await confirmation by the authorities.
- **Two labels look like leftovers of 2026.** The exchange calls 20 March 2027 "Independence Day, Eid al-Fitr", as it did in
  2026, when both fell on that day. The depository calls 6 June 2027 the New Year of 1448, the year that began in June 2026.
- **There is no `TNTU`.** FpML has this code for the bank holidays of Tunis, and no text read says on which days the banks
  close. `TN-SGMT` has the days of the payment system.
- **7 June 2027 is a Monday.** If the Islamic New Year moves by one day, it closes. It is open, with the evidence
  `predicted`.

**For 2026 the exchange's list was read
[as captured on 14 May 2026](https://web.archive.org/web/20260514231213/https://tunis-stockexchange.com/en/jours-feries).** It
marks the feasts too. The exchange numbers its daily bulletins by session, so the numbers count the days on which it
worked:

| Bulletin | Number | Sessions since the one before | Weekdays | Closed |
| --- | --- | --- | --- | --- |
| [18 March 2026](https://tunis-stockexchange.com/sites/default/files/bulletin/pdf/bull20260318.pdf) | 8801 | | | |
| [22 May 2026](https://tunis-stockexchange.com/sites/default/files/2026-05/Bull20260522.pdf) | 8845 | 44 | 47 | 20 March, 9 April and 1 May |
| [29 May 2026](https://tunis-stockexchange.com/sites/default/files/2026-05/Bull20260529.pdf) | 8848 | 3 | 5 | 27 and 28 May |
| [17 June 2026](https://tunis-stockexchange.com/sites/default/files/2026-06/Bull20260617.pdf) | 8860 | 12 | 13 | 16 June |
| [30 July 2026](https://tunis-stockexchange.com/sites/default/files/2026-07/Bull20260730.pdf) | 8891 | 31 | 31 | none |
| [26 August 2026](https://tunis-stockexchange.com/sites/default/files/2026-08/Bull20260826-1.pdf) | 8908 | 17 | 19 | 13 and 25 August |

The numbers say how many weekdays had no session. The list says which. The bulletin of 17 June also repeats a notice: in
the week of 15 to 19 June, only the day of the New Year, announced by the Mufti, is not a working day.

**Eid al-Fitr of 2026 did not move.** The list has it on 20, 21 and 22 March, a Friday and a weekend. A day earlier it would
have closed Thursday 19 March, and a day later Monday 23 March. The numbers leave room for three closed weekdays between
18 March and 22 May, and 20 March, 9 April and 1 May are three. The bulletin of 18 March also announces the winter trading
hours from 23 March. So 21 and 22 March are `published`.

**What would settle each doubt:**

| Doubt | What settles it |
| --- | --- |
| The feasts of 2027 | The announcement of the feast, then the numbers of the bulletins after it. [The verification contract](VERIFICATION_CONTRACT.md#how-to-confirm-a-feast) says how |

## New York: banks may close, and none has to

The Department of Financial Services lists the days on which banks may be closed, one page a year. The pages for
[2025](https://www.dfs.ny.gov/industry-guidance/bank-holidays-2025) and
[2026](https://www.dfs.ny.gov/industry-guidance/bank_holidays_2026) were read on 2026-12-25, in translation, and the one
for [2027](https://www.dfs.ny.gov/industry-guidance/bank_holidays_2027) on 2026-12-23. The days come from
[section 24](https://www.nysenate.gov/legislation/laws/GCN/24) of the General Construction Law, and
[section 24-a](https://www.nysenate.gov/legislation/laws/GCN/24-A) speaks about the closing of banks. Both sections were
read on 2026-12-24. They leave the choice to each bank.

| Day | The State's list | `USNY` |
| --- | --- | --- |
| Lincoln's Birthday, 12 February | Listed, and marked as a day on which the Reserve Bank is open | Open |
| Election Day, in November | Listed, with the same mark | Open |
| The other eleven | Listed | Closed |
| Flag Day, a Sunday in June | In the law, and not on the list | No entry |

**`USNY` holds the eleven days** (D31). A holiday on a Saturday is recorded on the Saturday, as the State lists it, and
one on a Sunday on the Monday. Every weekday that is closed in `USNY` is closed in `NYFD`, and the reverse, in the
whole range.

**The weekend cites the Reserve Banks' page**, as `NYFD` does, because no law read closes banks on a Sunday. Section 24-a
lets a bank close on Saturdays, and only keeps a transaction made on a Sunday valid.

## SOFR on Good Friday 2026

On 2026-04-03 the Reserve Banks are open, and there is no SOFR rate. The New York Fed says why in its
[statement of 12 March 2026](https://www.newyorkfed.org/markets/opolicy/operating_policy_260312a): SOFR is not
published that day, and the rate published on Monday 6 April covers repos that settle on Thursday 2 April and end on
6 April. [Its data](https://markets.newyorkfed.org/api/rates/secured/sofr/search.json?startDate=2026-04-01&endDate=2026-04-07)
agrees: there is a rate for 1, 2, 6 and 7 April, and none for 3 April. Both were read on 2026-12-25.

The statement also says that cleared Treasury repo was not due to settle that day, and that the unsecured rates, EFFR
and OBFR, are published as usual.

**No calendar changes.** A benchmark calendar would have no rate on 2026-04-03 (D30), when `NYFD` is open. This is
why it needs a kind of its own.

# ADR 0009: Tunisia, and days that await the moon

- **Status:** Accepted
- **Date:** 2026-12-27
- **Decided by:** Le P'tit

## Context

The first consumer in Tunisia needs payment days in dinars. The design had left Tunisia out until somebody needed it.

Two things are new here. The Central Bank of Tunisia says when its payment system is open, but no list of its holidays
was found. And the religious feasts follow the moon: an authority publishes a date, and confirms it a day or two before.
For 2027, two official lists disagree on both Eids:

| Feast of 2027 | Tunis Stock Exchange | Tunisie Clearing, the central securities depository |
| --- | --- | --- |
| Eid al-Fitr | 9, 10 and 11 March | 10, 11 and 12 March |
| Eid al-Adha | 16 and 17 May | 17 and 18 May |

Both lists mark these days. The exchange writes that they depend on the lunar calendar, and the depository that they
await confirmation by the authorities. This record does not choose between them. It says how the registry shows the
doubt.

It also widens two of the rules of [ADR 0008](0008-verification-contract.md) (D54).

## Decisions

### D50: one calendar, `TN-SGMT`

SGMT is the large-value payment system of the Banque Centrale de Tunisie. The calendar has the kind `payment_system`, the
currency `TND`, the country `TN` and the time zone `Africa/Tunis`. No FpML code describes it.

**There is no `TNTU` yet.** FpML has that code for Tunis, but no text read says on which days the banks of Tunis close. The
presidential decree 2021-223 is for the staff of the State. `TNTU` waits for such a text. When it comes, a test will
compare the two calendars.

**Why:** a payment in dinars settles in SGMT, so its days are the ones that the consumer needs. A code that names a city
would promise the bank holidays of that city, and nobody has shown them.

### D51: where its days come from

- The chain has three links. The Central Bank's page says that the normal hours of SGMT are its own working hours, Monday to
  Friday. An order of 12 January 2016, article 37, says that the business days of the depository coincide with those of the
  exchange and of the Central Bank. Then come the lists of the exchange and of the depository.
- 2026 rests on the exchange's list. 2027 rests on the depository's list, which the order names, compared with the
  exchange's.
- The weekend is Saturday and Sunday, and cites the Central Bank's page.
- A holiday on a weekend has no substitute day, because no list gives one. The entry stays on its date.

**Why:** the Central Bank does not publish the dates itself, as far as was found. The order ties the three together, so the
lists of the two others say when the Central Bank works.

### D52: a day that awaits the moon

For 2027:

| The day | Entry | `evidence` |
| --- | --- | --- |
| both lists name it, with a mark: 10 and 11 March, 17 May, 6 June, 14 August | closure | `tentative` |
| only one list names it: 9 and 12 March, 16 and 18 May | closure | `unconfirmed` |
| both lists name it, with no mark | closure | `published` |

- `tentative` is a date that an authority publishes and calls provisional. `unconfirmed` is one that no document settles.
  `predicted` is for a date that the registry computes, and none is computed here.
- **A disputed day counts as closed, with its doubt.** Four days are closed in March where three will be.
- The four disputed days are in `unconfirmed` and in `contradicted_by` of their span.
- **7 June 2027 is a Monday.** If the Islamic New Year moves by one day, that Monday closes. So 6 and 7 June are a span of
  their own, with the evidence `predicted`: 7 June is open, and doubtful.
- 2026 is past. A lunar day whose closure is proved by the numbers of the exchange's daily bulletins is `published`, and
  the bulletins are documents of its span. One that they do not prove is `unconfirmed`. That is the case of 21 and 22 March
  2026, a weekend, on which there is no bulletin in any case. D61, in [ADR 0010](0010-divergence.md), settles these two.

Each doubt has a day on which it is looked at again:

| Feast of 2027 | `recheck_date` |
| --- | --- |
| Eid al-Fitr | 2027-03-09 |
| Eid al-Adha | 2027-05-13 |
| Islamic New Year, and its span | 2027-06-07 |
| Mawlid | 2027-08-12 |

**Why:** a payment planned one day early does less harm than one planned on a closed day. A reader who is shown one list
only would trust it, and one of the two is wrong.

### D53: the range is 2026-01-01 to 2027-12-31

Nothing is predicted beyond the lists.

**Why:** the lunar feasts of later years need a tool of their own.

### D54: two verification rules are widened

- **K4:** every dated entry, whatever its evidence, cites a document of its own span. The condition on `covers_to` stays for
  `published` entries only.
- **K8:** the `recheck_date` of an `unpublished` span is at most 549 days after `verification.last_checked`.

**Why:** K4 looked at published entries only, so a date given by a rule could cite a document that only another span lists.
K8 counts from the day a document was read, and an unpublished span has no document. No calendar broke either rule.

## Consequences

- The feasts are confirmed four times in 2027, and each confirmation changes the data.
  [The verification contract](../VERIFICATION_CONTRACT.md) says how.
- A count of days that crosses March, May or June 2027 is doubtful, and says so.
- The list of 2028 is due in December 2027. Until it is read, a question about 2028 raises an error.

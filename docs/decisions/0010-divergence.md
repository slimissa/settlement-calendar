# ADR 0010: comparison with reference libraries

- **Status:** Accepted
- **Date:** 2026-12-27
- **Decided by:** Le P'tit

## Context

A person read every date of this registry in a document. A person can also forget a day, or type it a day too early, and
the checks of the gate would not see it when the rule and the list are both silent. Two open libraries, QuantLib and
`holidays`, know most of the same calendars. Comparing with them is cheap, and says where to read again.

It is also easy to misread. A library is a lead and never a source. When it agrees, that is not a proof: for the years that
no authority has published, both sides apply the same rule. This record says what is compared, who decides when the two
disagree, and how the result stays true between two comparisons.

## Decisions

### D55: the references

- The libraries are QuantLib and `holidays`. `constraints-divergence.txt` pins them and every package they bring. They live
  in an environment of their own, `.venv-divergence`, and never in `requirements-dev.txt`, in `constraints.txt` or in the
  gate.
- `tools/divergence_references.json` says which reference each calendar is compared with in each library. Where a library
  has none, the file gives the reason.
- **The reference must be about the same thing.** `UnitedStates(Settlement)` in QuantLib and the country `US` in `holidays`
  close on the Friday before a holiday that falls on a Saturday. The Reserve Banks do not, and neither does `USNY`. Those
  references would give 54 false disagreements with each library, so the reference is the calendar of the Federal Reserve.
- **Agreement is not proof.** For the years that nobody has published, the registry and the libraries apply the same rules,
  and can be wrong together.

**Why:** a library in the gate would make every push depend on somebody else's release. A calendar that nobody compares
must say so, or its silence looks like agreement.

### D56: what is compared

Every day of `generation_range` that is not a weekend day of the calendar. Closed is what the full form of the built file
says, and an early close is an open day. Doubtful days are compared like the others, and the result shows their evidence.
A day in an `unpublished` period has no answer, so it is not compared. A day of a year that a library does not know is not
compared either, and is counted.

`tools/divergence.py` refuses to run with other versions than the pinned ones. It uses no network and no clock, and gives
the same bytes twice. It writes `docs/divergence.json`: for each calendar and library, the number of days compared and
the disagreements, and the SHA-256 of the calendar's closed weekdays.

**Why:** weekends are the same everywhere in these calendars, and would drown the numbers. The SHA-256 is what lets the
gate know, without a library, that what was compared is still what the registry says.

### D57: every disagreement has a verdict

A person writes it in `docs/divergence_triage.json`. One entry covers one calendar, one library or both, and one or more
dates. It has a verdict, a reason, and at least one source with its address and the day it was read.

| Verdict | It says | Condition |
| --- | --- | --- |
| `library_error` | the authority's document supports us | a source that is not the library |
| `convention_difference` | both are right, about different things | the reason names the two things, and `two_things` lists them |
| `unpublished` | no authority has settled the day | our entry for that day is doubtful |
| `registry_error` | we were wrong | never on file: correct the data in the same commit |

**Why:** a list of differences that nobody explains is soon a list that nobody reads. An error of ours that has a verdict
would be an error that we keep.

### D58: the gate checks it without the libraries

`tools/check_divergence.py` needs the standard library only. It fails when:

- a disagreement has no verdict, or two, or a verdict covers a day that is no disagreement
- a condition of D57 is not met
- what was compared is no longer what the registry says: the closed weekdays by their SHA-256, and also the range, the
  number of weekdays, and the evidence of a disagreement
- a version in the result is not the pinned one, or a reference is not the one of `tools/divergence_references.json`
- a calendar has neither a comparison nor a reason
- `docs/DIVERGENCE.md` or `tools/reference_comparisons.json` is not what the tool writes from the result

`make divergence` creates `.venv-divergence` when it is missing or when its lock changed, builds the registry, runs the
comparison, and writes the three generated files.

**Why:** a comparison is true of one state of the data. Without this gate, a date could change the day after, and the class
`reference_compared` would still stand.

### D59: a weekly workflow, that writes nothing

`.github/workflows/divergence.yml` runs on Mondays, and by hand:

- The job `pinned` runs `make divergence`, and fails when a file changed.
- The job `newest` installs the newest versions of the two libraries, compares, and fails when a disagreement has no
  verdict. When a library now agrees where it did not, it says so in its log and does not fail.

A failure opens an issue, and never a pull request.

**Why:** a new version can know a year or a holiday that the pinned one does not. What to think of it is a person's work.

### D60: the Rust workflow moves to S4

There is no Rust wrapper yet. `rust-verify.yml` comes with it, in phase S4.

**Why:** a workflow that checks nothing is a false promise.

### D61: Eid al-Fitr of 2026 is settled

21 and 22 March 2026 are `published` in `TN-SGMT`. The exchange's list names them, and the bulletins no. 8801 of 18 March and
no. 8845 of 22 May 2026 are 44 sessions apart. That leaves no room for a closure on Thursday 19 or on Monday 23 March, so
the feast did not move. This replaces what D52, in [ADR 0009](0009-tunisia.md), says of these two days.

**Why:** no bulletin exists for a weekend, but the days on both sides of it have one.

## Consequences

- The twelve calendars become `reference_compared` (D44, in [ADR 0008](0008-verification-contract.md)). That says that
  somebody looked, not that the dates are right.
- A change of a closed weekday needs `make divergence`, and so the network once, to install the two libraries.
- [DIVERGENCE.md](../DIVERGENCE.md) shows the comparison and every verdict.

# Release pattern

How `scripts/release.sh` releases this registry, and the working rules around it. The rule ids and their
meanings come from iso4217 (`4217/E1` to `4217/H10`). The text below says how each applies **here**.
[rules.md](rules.md) is the index.

```
DRY_RUN=1 bash scripts/release.sh 0.1.0    # makes the release in a temporary clone, changes nothing here
bash scripts/release.sh 0.1.0              # releases
```

A dry run checks the preconditions, clones `HEAD` into a temporary folder and does steps 2 to 4 there: it bumps the
version, regenerates every file and runs the whole gate on the result, the manifest included. It then prints the files
it would commit, the tag message, and what it would push. The clone has no `origin`, and it is deleted at the end, also
after a failure. Run it before every release: it finds what only the files of the next version would break.

**One precondition that only a person can check** (D64, in
[ADR 0011](decisions/0011-currencies-audit-and-announcements.md)): when the release changes a date or an evidence in any
calendar, the registries of `tools/consumers.json` were told which calendars, which dates and which day.
[The verification contract](VERIFICATION_CONTRACT.md#announce-a-change-before-its-release) says how. The script does not ask, and
no tool checks it.

## The essential eight

### E1. Refuse to start on an unclean state

The branch is `main`, the tree is clean, and `HEAD` equals a freshly fetched `origin/main`. The script also
refuses a git author other than the registry's, a `python3` without the pinned modules, and a `gh` that is
missing or not logged in, because CI could then not be read.

The same holds when a release resumes: `HEAD` is then the release commit itself, on `origin/main`.

**Why:** a release must be reproducible from what everyone else can see.

### E2. Refuse a version that collides or has no changelog section

The tag is free here and on origin, the target is above `VERSION`, and `CHANGELOG.md` has no section for it.
`## [Unreleased]` says something, without a placeholder (`TODO`, `TBD`, `XXX`), and
`tools/release_claims.json` has at least one claim for the target.

**One exception (D42, in [ADR 0007](decisions/0007-answers-and-python-wrapper.md)):** when `VERSION` and the newest
section of the changelog already are the target, the subject of `HEAD` is `Release v<version>` and the tag is free, the
script continues that release. It says so, and on which commit. It skips steps 2, 3 and 5 and runs the whole gate again.
With any other commit on top, it refuses.

**Why:** a release has a description before it has a tag.

### E3. Bump every version site, then verify them

Four sites are written by the script: `VERSION`, `updated` in `tools/registry_meta.json`, the command that installs the
Python package, in the two pages that show it, and the changelog.
In the changelog, `## [<version>] - <date>` goes between `## [Unreleased]` and its text, with the date of today
in UTC. The next changes then start under an empty `## [Unreleased]`. The generated files follow, and so does
the version in the table of `README.md`.
`tools/check_version_consistency.py` then compares them all.

**Why:** a partial bump ships a registry that disagrees with itself.

### E4. Verify after the rebuild

This repository has several generators, so it uses that shape of the rule: regenerate everything, then let
the gate compare. The generators are `build.py`, `sync_wrappers.py`, `update_facts.py`, `gen_sentinel_sources.py`
and `gen_registry_release.py`, in that order, because the last one hashes what the others write. The first four
have a `--check` in the gate. The last one writes the manifest of a release, so only the release runs it, and
its `--check` is a step of the release (D22, in [ADR 0004](decisions/0004-shared-structure.md)).

**Why:** a generator that fails in silence leaves an old file in the release.

### E5. Run the gate before the commit

The script runs every gate in `tools/sentinel_gates.json`, then two checks of the release itself:
`check_release_claims.py <version>` and `gen_registry_release.py --check`. All of them are in the verification
report. A dry run does the same on its clone, with the files of the next version. After the release, a daily job compares
the newest tag with its own manifest.

A gate that exits 2 is reported as "could not run", not as "failed". If one does not pass, the files go back to
what they were and nothing is committed.

The list exists once. Tests compare it with `make gate` and with the `validate` job.

**One exception:** the dependency audit runs in CI and not in the gate, because it needs its own install. The
script still waits for it, since it is a job of the workflow it polls (E6).

**Why:** a check that runs only in CI can turn `main` red after the release commit.

### E6. Poll every workflow before tagging

`validate.yml` is the only workflow that runs on a push, and a test fails if a second one appears. The script
reads its push run on the release commit itself. No run yet means wait, never pass. After 10 minutes it gives
up, with exit code 1.

**Why:** a tag must not hide a check that was still running.

### E7. Tag only on green

Every job of that run is finished and successful. The tag is annotated. Its message is `Release v<version>`,
a blank line, and the changelog section byte for byte. The script reads the message back from git before it
pushes the tag.

**Why:** the tag is the claim that this commit passed.

### E8. Tags are immutable

A pushed tag is never moved, replaced or deleted. A mistake is corrected by the next version, whose changelog
says so. After the tag, the script commits `docs/v<version>-verification.md` and its SHA-256: the commit, the
tag object, and every gate with its exit code.

**Why:** a moved tag breaks everyone who already fetched it.

## Recovery

| The script stopped | State | What to do |
| --- | --- | --- |
| in steps 1 to 4 | nothing changed | fix the cause and run it again |
| at the push of step 5 | the release commit exists only here | `git reset --hard origin/main`, pull, run it again |
| in step 6, CI too slow, or red only because a check could not reach the network | the release commit is on `main`, with no tag | `gh run rerun <run id> --failed` if it is red, then run the same command again: it continues |
| in step 6, CI red because something is wrong | the release commit is on `main`, with no tag | `git revert` that commit, fix the cause, push, run it again. The revert puts the text back under `## [Unreleased]` |
| in step 7, before the push of the tag | as above, and the tag may exist here | `git tag --delete` it here, then run the same command again: it continues |
| in step 8 | the release is complete; its report is missing or not pushed | write or push the report by hand; do not run the script again |

**When CI is red only because a check could not reach the network,** the log ends with `CANNOT RUN` and three failed
tries, and nothing in the commit is wrong.

- **On an ordinary push:** run the failed jobs again, with `gh run rerun <run id> --failed` or the button on the page of
  the run. Do not push an empty commit.
- **On a release commit:** run the failed jobs again in the same way, then the same command, `bash scripts/release.sh
  <version>`. The script prints the id of the run when it stops. It continues from the release commit, and nothing is
  reverted. Never make the tag by hand: the check of its message and the report would be missing.

## Operator hygiene

### H1. No heredocs for multi-line scripts

`scripts/release.sh` has none. Longer steps are in `scripts/release_steps.py`.

### H2. Read the diff before every add

Paths are staged by name, never with `git add -A` or `git add .`.

### H3. Read every CI status before the next step

`queued`, `in_progress` and "no run yet" are not green. Only a completed success is.

### H4. Every multi-line construct goes into a file

If it needs a second level of quoting, it is a file with a name and a test.

### H5. A pipeline's exit code is its last command's

No step of the workflow or of `make gate` holds a pipe, a `;` or an `&`. A test checks it.

### H6. An artifact that quotes an implementation detail is coupled to it

When a message, a name or a number changes, every document and claim that quotes it changes in the same
commit. `tools/check_doc_facts.py` covers the numbers in the prose, and `tools/update_facts.py` writes the ones
in the tables of `README.md`.

### H6b. The commit is not the working tree

Run `git diff --cached --stat` before every commit, and read it against the message.

### H6c. Manifest claims describe state, not intent

A claim in `tools/release_claims.json` is true of the tree it is committed with. A consumer, a source or a
file that does not exist yet is not listed.

### H6d. A check is only meaningful against the artifact it was designed for

A check copied from another registry is rewritten for this one's data. Each check names the file and the
place of every problem it prints.

### H7. A check that cannot run must fail, not pass

Every tool exits 0 when it passed, 1 when it found a problem and 2 when it could not run. A check that finds
nothing to read has not run. Zero calendars is the exception, stated in the output, because the registry
starts empty.

### H8. Every tool proves its own reachability

Every program in `tools/` is a gate, a step of a scheduled workflow, or a library that the others import. A
test compares the folder with the gate and with the workflows. A check goes on the schedule and not in the gate
when something outside this repository can make it fail, such as a sibling's release.

### H9. Every lockfile is audited on every push

`constraints.txt` is this repository's lock. The `audit` job reads it on every push and every day, and a vulnerability
blocks a push and a release.

**One exception (D63, in [ADR 0011](decisions/0011-currencies-audit-and-announcements.md)):** `constraints-divergence.txt`, the
lock of the reference libraries, is audited every day and not on a push. No user installs these libraries and the gate
does not run them, so a vulnerability opens an issue and blocks nothing.

### H10. A check that cannot fail is not a check

Each gate has a test that makes it exit 1 and a test that makes it exit 2.

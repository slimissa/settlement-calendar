# Release rules

The ids and meanings are those of iso4217, where they are defined (`4217/E1` to `4217/H10`). In this
repository a bare id means this repository's rule. A citation of another repository names it, and other
repositories cite this one as `sc/`.

| Rule | Meaning |
| --- | --- |
| E1 | Refuse to start on an unclean state |
| E2 | Refuse a version that collides or has no changelog section |
| E3 | Bump every version site, then verify them |
| E4 | Verify after the rebuild |
| E5 | Run the gate before the commit |
| E6 | Poll every workflow before tagging |
| E7 | Tag only on green |
| E8 | Tags are immutable |
| H1 | No heredocs for multi-line scripts |
| H2 | Read the diff before every add |
| H3 | Read every CI status before the next step |
| H4 | Every multi-line construct goes into a file |
| H5 | A pipeline's exit code is its last command's |
| H6 | An artifact that quotes an implementation detail is coupled to it |
| H6b | The commit is not the working tree |
| H6c | Manifest claims describe state, not intent |
| H6d | A check is only meaningful against the artifact it was designed for |
| H7 | A check that cannot run must fail, not pass |
| H8 | Every tool proves its own reachability |
| H9 | Every lockfile is audited on every push |
| H10 | A check that cannot fail is not a check |

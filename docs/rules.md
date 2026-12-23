# Release rules

The ids and meanings are those of iso4217, where they are defined (`4217/E1` to `4217/H10`). In this
repository a bare id means this repository's rule. A citation of another repository names it, and other
repositories cite this one as `sc/`.

This file is only the index. [RELEASE_PATTERN.md](RELEASE_PATTERN.md) says how each rule applies here.

| Rule | Meaning |
| --- | --- |
| [E1](RELEASE_PATTERN.md#e1-refuse-to-start-on-an-unclean-state) | Refuse to start on an unclean state |
| [E2](RELEASE_PATTERN.md#e2-refuse-a-version-that-collides-or-has-no-changelog-section) | Refuse a version that collides or has no changelog section |
| [E3](RELEASE_PATTERN.md#e3-bump-every-version-site-then-verify-them) | Bump every version site, then verify them |
| [E4](RELEASE_PATTERN.md#e4-verify-after-the-rebuild) | Verify after the rebuild |
| [E5](RELEASE_PATTERN.md#e5-run-the-gate-before-the-commit) | Run the gate before the commit |
| [E6](RELEASE_PATTERN.md#e6-poll-every-workflow-before-tagging) | Poll every workflow before tagging |
| [E7](RELEASE_PATTERN.md#e7-tag-only-on-green) | Tag only on green |
| [E8](RELEASE_PATTERN.md#e8-tags-are-immutable) | Tags are immutable |
| [H1](RELEASE_PATTERN.md#h1-no-heredocs-for-multi-line-scripts) | No heredocs for multi-line scripts |
| [H2](RELEASE_PATTERN.md#h2-read-the-diff-before-every-add) | Read the diff before every add |
| [H3](RELEASE_PATTERN.md#h3-read-every-ci-status-before-the-next-step) | Read every CI status before the next step |
| [H4](RELEASE_PATTERN.md#h4-every-multi-line-construct-goes-into-a-file) | Every multi-line construct goes into a file |
| [H5](RELEASE_PATTERN.md#h5-a-pipelines-exit-code-is-its-last-commands) | A pipeline's exit code is its last command's |
| [H6](RELEASE_PATTERN.md#h6-an-artifact-that-quotes-an-implementation-detail-is-coupled-to-it) | An artifact that quotes an implementation detail is coupled to it |
| [H6b](RELEASE_PATTERN.md#h6b-the-commit-is-not-the-working-tree) | The commit is not the working tree |
| [H6c](RELEASE_PATTERN.md#h6c-manifest-claims-describe-state-not-intent) | Manifest claims describe state, not intent |
| [H6d](RELEASE_PATTERN.md#h6d-a-check-is-only-meaningful-against-the-artifact-it-was-designed-for) | A check is only meaningful against the artifact it was designed for |
| [H7](RELEASE_PATTERN.md#h7-a-check-that-cannot-run-must-fail-not-pass) | A check that cannot run must fail, not pass |
| [H8](RELEASE_PATTERN.md#h8-every-tool-proves-its-own-reachability) | Every tool proves its own reachability |
| [H9](RELEASE_PATTERN.md#h9-every-lockfile-is-audited-on-every-push) | Every lockfile is audited on every push |
| [H10](RELEASE_PATTERN.md#h10-a-check-that-cannot-fail-is-not-a-check) | A check that cannot fail is not a check |

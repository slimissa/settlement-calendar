# Security policy

## Report a vulnerability

Do not open a public issue. Use GitHub's private reporting:

https://github.com/slimissa/settlement-calendar/security/advisories/new

A fix goes to `main` and into the next release. A released tag is never moved.

## In scope

- **The vendoring tools** (`tools/vendor_snapshots.py`, `tools/vendor_fpml.py`): a file that passes the pinned
  hashes or tags although it is not the one that was pinned.
- **The checks:** an input that makes a check pass when it should fail, or run code.
- **The release** (`scripts/`, `.github/workflows/`): a way to publish something other than what was checked.

## Out of scope

- **A wrong or missing date.** It is a data issue, not a vulnerability, and it is just as welcome: open an
  ordinary issue with the authority's document, as [CONTRIBUTING.md](CONTRIBUTING.md#sources) describes.
- **The websites of the authorities** and of FpML, ISO or GitHub.
- **A vulnerability in a dependency:** report it to that project. The dependencies are audited on every push and
  every day, and the reference libraries of `make divergence` every day.

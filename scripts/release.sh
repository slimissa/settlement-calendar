#!/usr/bin/env bash
# Cut one release of this registry.
#
#   bash scripts/release.sh <version>             release
#   DRY_RUN=1 bash scripts/release.sh <version>   check everything, change nothing
#
# The order is that of docs/RELEASE_PATTERN.md:
#
#   1  preconditions   E1, E2   nothing is written before they all hold
#   2  version sites   E3
#   3  regenerate      E4       several generators, then the gate compares the results
#   4  gate            E5       every gate in tools/sentinel_gates.json, the release claims, and the
#                               manifest, which nothing else writes or compares (D22)
#   5  commit, push
#   6  poll CI         E6, E7   validate.yml is the only workflow that runs on a push
#   7  tag, push       E8
#   8  report
#
# A failure in steps 2 to 4, or before the commit of step 5, puts every file back. A dry run does
# steps 1 and 4 for real and prints the others. Everything longer than a line of shell is in
# scripts/release_steps.py (H1, H4).

set -euo pipefail

AUTHOR="Le P'tit"
CI_INTERVAL_SECONDS=15
CI_TIMEOUT_SECONDS=600
RELEASE_PATHS=(
  VERSION
  CHANGELOG.md
  README.md
  tools/registry_meta.json
  settlement_calendar.json
  docs/facts.json
  tools/sentinel_sources.json
  registry_release.json
)

stop() { echo "release.sh: STOP: $*" >&2; exit 1; }
step() { echo; echo "== $*"; }
steps() { python3 scripts/release_steps.py "$@"; }

[ "$#" -eq 1 ] || stop "usage: [DRY_RUN=1] bash scripts/release.sh <version>"
version="$1"
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || stop "$version is not X.Y.Z"
tag="v$version"
case "${DRY_RUN:-}" in
  "") dry=false ;;
  1) dry=true ;;
  *) stop "DRY_RUN is '$DRY_RUN'; use DRY_RUN=1, or leave it unset for a real release" ;;
esac

top="$(git rev-parse --show-toplevel)" || stop "not inside a git repository"
cd "$top"

# Print a command in a dry run, and run it otherwise.
run() {
  if "$dry"; then
    printf 'dry run:'
    printf ' %q' "$@"
    echo
  else
    "$@"
  fi
}

# Working files stay inside .git, where git status does not see them and a failure can be studied.
work="$(git rev-parse --git-path release)"
mkdir -p "$work"
restore_needed=false
finish() {
  local code=$?
  if "$restore_needed"; then
    git restore --staged --worktree -- .
    echo "release.sh: every file is back as it was, and nothing was committed" >&2
  fi
  exit "$code"
}
trap finish EXIT

step "1. Preconditions"
steps interpreter || stop "python3 has not the modules that constraints.txt pins"
[ "$(git config user.name || true)" = "$AUTHOR" ] || stop "git user.name must be $AUTHOR"
[ -n "$(git config user.email || true)" ] || stop "git user.email is not set"
[ -z "${GIT_AUTHOR_NAME:-}${GIT_COMMITTER_NAME:-}" ] \
  || stop "GIT_AUTHOR_NAME or GIT_COMMITTER_NAME is set and would override git user.name"
branch="$(git rev-parse --abbrev-ref HEAD)"
[ "$branch" = "main" ] || stop "the branch is $branch, not main"
[ -z "$(git status --porcelain)" ] || stop "the working tree is not clean"
git fetch --quiet origin main || stop "cannot fetch origin/main"
[ "$(git rev-parse HEAD)" = "$(git rev-parse FETCH_HEAD)" ] \
  || stop "HEAD is not origin/main; pull or push first"
[ -z "$(git tag --list "$tag")" ] || stop "the tag $tag exists here"
remote_tag="$(git ls-remote --tags origin "refs/tags/$tag")" || stop "cannot list the tags of origin"
[ -z "$remote_tag" ] || stop "the tag $tag exists on origin"
steps ready "$version" || stop "VERSION, CHANGELOG.md or the claims are not ready for $version"
command -v gh > /dev/null || stop "the gh command is missing, so CI could not be read"
gh auth status > /dev/null 2>&1 || stop "gh is not logged in; run: gh auth login"
echo "all hold for $tag"

step "2. Version sites"
today="$(date -u +%F)"
"$dry" || restore_needed=true
run python3 scripts/release_steps.py bump "$version" "$today"

step "3. Regenerate"
run python3 tools/build.py
run python3 tools/update_facts.py
run python3 tools/gen_sentinel_sources.py
run python3 tools/gen_registry_release.py

step "4. Gate"
steps gates "$version" "$work/gates.json" || stop "the gate did not pass"

step "5. Commit and push"
run git add -- "${RELEASE_PATHS[@]}"
if ! "$dry"; then
  git diff --cached --stat
  # In the short format, a fully staged file has a space in the second column.
  left="$(git status --porcelain | grep -v '^[MADRC] ' || true)"
  [ -z "$left" ] || stop "files are left unstaged or untracked: $left"
fi
run git commit --quiet -m "Release $tag"
restore_needed=false
run git push --quiet origin main \
  || stop "cannot push. The release commit exists only here; to undo it: git reset --hard origin/main"

step "6. Poll CI"
commit="$(git rev-parse HEAD)"
if "$dry"; then
  echo "dry run: wait for the push run of validate.yml on the release commit to be green"
else
  waited=0
  while true; do
    # A failed call gives no run, and no run means wait.
    gh run list --workflow validate.yml --event push --commit "$commit" \
      --json headSha,event,status,conclusion,workflowName > "$work/runs.json" \
      || echo "[]" > "$work/runs.json"
    state="$(steps ci-state "$commit" "$work/runs.json")"
    echo "after ${waited}s: $state"
    case "$state" in
      green) break ;;
      red) stop "CI is red on $commit; nothing is tagged. See docs/RELEASE_PATTERN.md, Recovery" ;;
    esac
    [ "$waited" -lt "$CI_TIMEOUT_SECONDS" ] \
      || stop "CI is not green after ${waited}s; nothing is tagged. See docs/RELEASE_PATTERN.md, Recovery"
    sleep "$CI_INTERVAL_SECONDS"
    waited=$((waited + CI_INTERVAL_SECONDS))
  done
fi

step "7. Tag"
steps message "$version" "$work/message"
if "$dry"; then
  echo "dry run: the tag message would be:"
  sed 's/^/  | /' "$work/message"
fi
run git tag --annotate --cleanup=verbatim --file "$work/message" "$tag" "$commit"
if ! "$dry"; then
  git cat-file tag "$tag" | sed '1,/^$/d' > "$work/recorded"
  if ! cmp -s "$work/message" "$work/recorded"; then
    git tag --delete "$tag"
    stop "git recorded another tag message; the local tag is deleted and nothing is pushed"
  fi
fi
run git push --quiet origin "refs/tags/$tag"

step "8. Report"
report="docs/$tag-verification.md"
if "$dry"; then
  echo "dry run: write $report and $report.sha256"
else
  steps report "$version" "$today" "$commit" "$(git rev-parse "refs/tags/$tag")" "$work/gates.json"
fi
run git add -- "$report" "$report.sha256"
run git commit --quiet -m "docs: $tag verification"
run git push --quiet origin main

echo
if "$dry"; then
  echo "Dry run complete: nothing was changed."
else
  echo "Released $tag."
fi

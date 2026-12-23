#!/usr/bin/env bash

set -euo pipefail

: "${GH_REPO:?GH_REPO must be set}"
: "${GH_TOKEN:?GH_TOKEN must be set}"

readonly max_attempts="${MAX_ATTEMPTS:-6}"
readonly retry_seconds="${RETRY_SECONDS:-10}"

if [[ -n "${PR_NUMBER:-}" ]]; then
  prs=""
  # GitHub computes the merge state in the background and says UNKNOWN until then.
  for ((attempt = 1; attempt <= max_attempts; attempt++)); do
    state="$(
      gh pr view "$PR_NUMBER" --repo "$GH_REPO" \
        --json autoMergeRequest,mergeStateStatus \
        --jq 'if .autoMergeRequest == null then "NO_AUTO_MERGE" else .mergeStateStatus end'
    )"
    [[ "$state" != "UNKNOWN" ]] && break
    [[ "$attempt" -lt "$max_attempts" ]] && sleep "$retry_seconds"
  done
  case "$state" in
    BEHIND) prs="$PR_NUMBER" ;;
    UNKNOWN) echo "::warning title=automerge-keep-fresh::merge state of PR #$PR_NUMBER still unknown" ;;
  esac
else
  prs=""
  for ((attempt = 1; attempt <= max_attempts; attempt++)); do
    prs="$(
      gh pr list --repo "$GH_REPO" --state open --limit 100 \
        --json number,autoMergeRequest,mergeStateStatus \
        --jq '.[] | select(.autoMergeRequest != null and .mergeStateStatus == "BEHIND") | .number'
    )"
    [[ -n "$prs" ]] && break
    [[ "$attempt" -lt "$max_attempts" ]] && sleep "$retry_seconds"
  done
fi

updated=()
while read -r pr; do
  [[ -z "$pr" ]] && continue
  echo "Updating PR #$pr (behind main, auto-merge enabled)"
  gh api "repos/$GH_REPO/pulls/$pr/update-branch" -X PUT
  updated+=("$pr")
done <<<"$prs"

{
  if ((${#updated[@]})); then
    printf '## ✅ automerge-keep-fresh: %s PR(s) updated\n\n' "${#updated[@]}"
    printf -- '- #%s\n' "${updated[@]}"
  else
    echo "## ✅ automerge-keep-fresh: no PR behind"
  fi
} >>"${GITHUB_STEP_SUMMARY:-/dev/stdout}"

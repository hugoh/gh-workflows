#!/usr/bin/env bash

set -euo pipefail

: "${GH_REPO:?GH_REPO must be set}"
: "${GH_TOKEN:?GH_TOKEN must be set}"

readonly max_attempts="${MAX_ATTEMPTS:-6}"
readonly retry_seconds="${RETRY_SECONDS:-10}"
readonly fields="number,autoMergeRequest,mergeStateStatus"
readonly to_line='select(.autoMergeRequest != null) | "\(.number) \(.mergeStateStatus)"'

auto_merge_prs() {
  if [[ -n "${PR_NUMBER:-}" ]]; then
    gh pr view "$PR_NUMBER" --repo "$GH_REPO" --json "$fields" --jq "$to_line"
  else
    gh pr list --repo "$GH_REPO" --state open --limit 100 --json "$fields" --jq ".[] | $to_line"
  fi
}

# GitHub computes the merge state in the background and says UNKNOWN until then.
for ((attempt = 1; attempt <= max_attempts; attempt++)); do
  prs="$(auto_merge_prs)"
  [[ "$prs" == *UNKNOWN* ]] || break
  [[ "$attempt" -lt "$max_attempts" ]] && sleep "$retry_seconds"
done

updated=()
while read -r pr state; do
  case "$state" in
    BEHIND)
      echo "Updating PR #$pr (behind main, auto-merge enabled)"
      if gh api "repos/$GH_REPO/pulls/$pr/update-branch" -X PUT; then
        updated+=("$pr")
      else
        echo "::warning title=automerge-keep-fresh::could not update PR #$pr"
      fi
      ;;
    UNKNOWN) echo "::warning title=automerge-keep-fresh::merge state of PR #$pr still unknown" ;;
  esac
done <<<"$prs"

{
  if ((${#updated[@]})); then
    printf '## ✅ automerge-keep-fresh: %s PR(s) updated\n\n' "${#updated[@]}"
    printf -- '- #%s\n' "${updated[@]}"
  else
    echo "## ✅ automerge-keep-fresh: no PR updated"
  fi
} >>"${GITHUB_STEP_SUMMARY:-/dev/stdout}"

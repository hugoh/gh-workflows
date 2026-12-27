# `automerge-keep-fresh`

Updates branches for open auto-merge pull requests that are behind the
repository's default branch.

## Usage

```yaml
steps:
  # Not github.token: its updates don't trigger the required checks.
  - uses: actions/create-github-app-token@<pinned-sha>
    id: app-token
    with:
      client-id: ${{ vars.RELEASE_APP_CLIENT_ID }}
      private-key: ${{ secrets.RELEASE_APP_PRIVATE_KEY }}
      permission-contents: write
      permission-pull-requests: write
      permission-workflows: write
  - uses: hugoh/gh-workflows/automerge-keep-fresh@<pinned-sha>
    with:
      pull-request-number: ${{ github.event.pull_request.number }}
    env:
      GH_TOKEN: ${{ steps.app-token.outputs.token }}
      GH_REPO: ${{ github.repository }}
```

## Inputs

<!-- AUTO-DOC-INPUT:START - Do not remove or modify this section -->

|        INPUT        | REQUIRED | DEFAULT |                       DESCRIPTION                        |
|---------------------|----------|---------|----------------------------------------------------------|
| pull-request-number |  false   |         | PR number to inspect instead of reconciling all open PRs |

<!-- AUTO-DOC-INPUT:END -->

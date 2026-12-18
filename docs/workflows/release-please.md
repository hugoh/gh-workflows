# `.github/workflows/release-please.yml`

`workflow_call` wrapper around
[`googleapis/release-please-action`](https://github.com/googleapis/release-please-action)
for repos that must bump a version file in a release PR (for example Obsidian
plugins, which read `manifest.json` from the default branch) instead of using
the tag-only [`release.yml`](release.md).

It mints a GitHub App token, runs release-please, then enables squash
auto-merge on the open release PR, so the release lands as soon as the required
checks pass. If the PR has fallen behind the default branch, it is updated with
[`automerge-keep-fresh`](../../automerge-keep-fresh/README.md), since required
up-to-date branches would otherwise leave it stuck. The App token matters
twice: the release PR it opens triggers the required checks, and merging it
triggers the caller's push workflow, which `GITHUB_TOKEN` would not.

The caller keeps its own `publish` job: build and attestation steps differ per
repo. Gate it on `release_created`.

## Usage

```yaml
release-please:
  needs: ci-gate
  if: github.event_name == 'push'
  permissions: {}
  uses: hugoh/gh-workflows/.github/workflows/release-please.yml@<pinned-sha>
  with:
    client-id: ${{ vars.RELEASE_APP_CLIENT_ID }}
  secrets:
    RELEASE_APP_PRIVATE_KEY: ${{ secrets.RELEASE_APP_PRIVATE_KEY }}

publish:
  needs: release-please
  if: needs.release-please.outputs.release_created == 'true'
  # Build and attest, then undraft the release named by
  # needs.release-please.outputs.tag_name.
```

Per repo, outside this workflow: enable "Allow auto-merge", allow squash
merges, require `ci-gate` on the default branch, and give the App
`contents: write` and `pull-requests: write`. A required approving review would
block the App unless it can bypass it.

## Inputs

| Input | Required | Description |
|---|---|---|
| `client-id` | yes | Client ID of the GitHub App (`vars.RELEASE_APP_CLIENT_ID`) |

## Secrets

| Secret | Required | Description |
|---|---|---|
| `RELEASE_APP_PRIVATE_KEY` | yes | Private key of the GitHub App |

## Outputs

| Output | Description |
|---|---|
| `release_created` | `'true'` when release-please tagged a release on this run |
| `tag_name` | The tag it created, or empty |

# `.github/workflows/hk.yml`

`workflow_call` wrapper around [`setup`](../../setup/) + [`hk-check`](../../hk-check/)
for repos in a cluster that all run the exact same lint job. Repos that need an
extra step interleaved between mise setup and `hk check` should compose the two
actions directly instead — see
[Why two actions instead of one reusable workflow](../../README.md#why-two-actions-instead-of-one-reusable-workflow).

`secret-scan: true` runs the [`secret-scan`](secret-scan.md) TruffleHog check as
a step of the lint job, so a private repo is not billed a second rounded-up job.
It forces full history. A scheduled full-history sweep still needs
`secret-scan.yml`.

`pre-hk` runs after mise setup, before `hk check`. `apt-packages` are installed
(and cached) first. `extra-cache-key-cmd` / `extra-cache-paths` behave as in
[`setup`](../../setup/).

## Usage

```yaml
jobs:
  hk:
    uses: hugoh/gh-workflows/.github/workflows/hk.yml@<pinned-sha>
    permissions:
      contents: read
      packages: read
      statuses: write
```

## Inputs

<!-- AUTO-DOC-INPUT:START - Do not remove or modify this section -->

|        INPUT        | REQUIRED | DEFAULT |                                          DESCRIPTION                                           |
|---------------------|----------|---------|------------------------------------------------------------------------------------------------|
|    apt-packages     |  false   |         |                    Space-separated apt packages the lint job needs (cached)                    |
| extra-cache-key-cmd |  false   |         |         Shell command whose stdout determines an extra cache key. Leave empty to skip.         |
|  extra-cache-paths  |  false   |         |                        Newline-separated paths to cache under that key.                        |
|     fetch-depth     |  false   |  `"1"`  |            Commits to fetch (0 = full history, for cog/conventional-commit checks)             |
|       pre-hk        |  false   |         |            Shell command to run after mise setup, before `hk check` (e.g. a build)             |
|     secret-scan     |  false   | `false` | Also run the TruffleHog verified-secret scan, as a step of the lint job (fetches full history) |

<!-- AUTO-DOC-INPUT:END -->

## Outputs

<!-- AUTO-DOC-OUTPUT:START - Do not remove or modify this section -->
No outputs.
<!-- AUTO-DOC-OUTPUT:END -->

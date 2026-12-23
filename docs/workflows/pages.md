# `.github/workflows/pages.yml`

`workflow_call` GitHub Pages publish: [`setup`](../../setup/), then
`mise run pages-build`, then deploy. Each repo only provides the `pages-build`
task, whatever generator it uses. On pull requests the site is built but not
deployed. A site without an `index.html` in `path` fails the build.

To deploy only once a `ci-gate` passes, use
[`pages-build.yml`](pages-build.md) and [`pages-deploy.yml`](pages-deploy.md)
instead. This one suits a deploy that follows a release (`ref`).

The repo's Pages source must be set to "GitHub Actions".

## Usage

```yaml
name: pages
on:
  push:
    branches: [main]
  pull_request:
  workflow_dispatch:
permissions: {}
concurrency:
  group: >-
    ${{ github.workflow }}-caller-${{ github.event.pull_request.number ||
    github.ref }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}
jobs:
  pages:
    uses: hugoh/gh-workflows/.github/workflows/pages.yml@<pinned-sha>
    permissions:
      contents: read
      pages: write
      id-token: write
```

## Inputs

<!-- AUTO-DOC-INPUT:START - Do not remove or modify this section -->

| INPUT | REQUIRED | DEFAULT  |                                    DESCRIPTION                                    |
|-------|----------|----------|-----------------------------------------------------------------------------------|
| path  |  false   | `"site"` |                Directory `mise run pages-build` writes the site to                |
|  ref  |  false   |          | Branch, tag or SHA to build, e.g. a release tag (default = the triggering commit) |

<!-- AUTO-DOC-INPUT:END -->

## Outputs

<!-- AUTO-DOC-OUTPUT:START - Do not remove or modify this section -->
No outputs.
<!-- AUTO-DOC-OUTPUT:END -->

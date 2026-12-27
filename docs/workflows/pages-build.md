# `.github/workflows/pages-build.yml`

`workflow_call` GitHub Pages build: [`setup`](../../setup/), then
`mise run pages-build`, then upload the result as the run's Pages artifact. On
pull requests the site is built but not uploaded. Each repo only provides the
`pages-build` task, whatever generator it uses. A site without an `index.html`
in `path` fails the build.

Put it behind the caller's `ci-gate`, and deploy with
[`pages-deploy.yml`](pages-deploy.md) after the gate: a broken site then fails
the pull request, and what goes live is the artifact the gate passed.

## Usage

```yaml
jobs:
  site:
    uses: hugoh/gh-workflows/.github/workflows/pages-build.yml@<pinned-sha>
    permissions:
      contents: read

  ci-gate:
    if: always()
    needs: [hk, site]
    # ...

  pages:
    needs: ci-gate
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    uses: hugoh/gh-workflows/.github/workflows/pages-deploy.yml@<pinned-sha>
    permissions:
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

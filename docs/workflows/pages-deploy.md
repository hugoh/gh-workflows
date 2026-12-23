# `.github/workflows/pages-deploy.yml`

`workflow_call` GitHub Pages deploy of the artifact that
[`pages-build.yml`](pages-build.md) uploaded earlier in the same run. See there
for how to wire the two around a `ci-gate`.

The repo's Pages source must be set to "GitHub Actions". The artifact is kept
for one day: to redeploy later, re-run all jobs, not only this one.

## Inputs

<!-- AUTO-DOC-INPUT:START - Do not remove or modify this section -->
No inputs.
<!-- AUTO-DOC-INPUT:END -->

## Outputs

<!-- AUTO-DOC-OUTPUT:START - Do not remove or modify this section -->
No outputs.
<!-- AUTO-DOC-OUTPUT:END -->

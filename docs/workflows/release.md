# `.github/workflows/release.yml`

`workflow_call` tag + GitHub Release via
[`hugoh/cog-bump`](https://github.com/hugoh/cog-bump). With no `tag` input it
runs `cog bump` to compute and push the next tag, then cuts the Release; pass an
existing `tag` to skip the bump and just create the Release. `bump`
(`patch`/`minor`/`major`) forces the level instead of deriving it from the
commits — use it to cut a release from history that `cog bump --auto` considers
unreleasable (e.g. `ci:`/`chore:`-only).

`package-command` runs after the release is cut with `$TAG` (e.g. `v1.2.3`) and
`$VERSION` (without the leading `v`) exported and the repo's mise tools on
`PATH`; the files it produces (`package-artifacts` glob) get a build provenance
attestation and are uploaded to the Release. The command runs in a job with
read-only access.

With `package-command`, the Release is a draft until its files are uploaded, so
that it works with [immutable
releases](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases).
If packaging or publishing fails, the draft stays: re-run the failed jobs.

A run that fails after pushing the tag can simply be re-run: a version tag on
the commit whose Release is missing or still a draft is picked up again, with
GitHub's auto-generated notes if the Release wasn't created yet. Once a newer
commit has been released instead, pass the old tag as `tag` to finish it.

Check a download with:

```sh
gh attestation verify <file> --repo <owner>/<repo> \
  --signer-repo hugoh/gh-workflows
```

`major-tag: true` also force-moves the `vN` major tag — for Marketplace actions.

The `tag` output is the released tag, or empty when there was nothing to
release.

## Usage

```yaml
jobs:
  release:
    uses: hugoh/gh-workflows/.github/workflows/release.yml@<pinned-sha>
    permissions:
      contents: write
      id-token: write
      attestations: write
```

All three permissions are required, even without `package-command`: GitHub
checks them before it evaluates any job's `if:`.

## Inputs

<!-- AUTO-DOC-INPUT:START - Do not remove or modify this section -->

|       INPUT       | REQUIRED |      DEFAULT      |                                                                                                DESCRIPTION                                                                                                 |
|-------------------|----------|-------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
|       bump        |  false   |     `"auto"`      |                               Force the bump level instead of deriving it from the commits since the last tag: auto (default), patch, minor, major. Ignored when tag is set.                               |
|     major-tag     |  false   |      `false`      |                                                               Also force-move the vN major tag to the new release (for Marketplace actions)                                                                |
|       notes       |  false   |                   |                                                       Release notes body (default: cog changelog notes, falling back to GitHub auto-generated notes)                                                       |
| package-artifacts |  false   |                   |                                            Glob(s) of files produced by package-command to attach to the GitHub Release. Required when package-command is set.                                             |
|  package-command  |  false   |                   | Shell command that builds release artifacts, run after checkout with the repo's mise tools on PATH and with $TAG (e.g. v1.2.3) and $VERSION (the same without the leading v) exported. Skipped when empty. |
|      runs-on      |  false   | `"ubuntu-latest"` |                                                   Runner label for the job that runs package-command. Use macos-latest to package a native macOS binary.                                                   |
|        tag        |  false   |                   |                                                                        Existing tag to create a GitHub Release for; skips the bump                                                                         |

<!-- AUTO-DOC-INPUT:END -->

## Outputs

<!-- AUTO-DOC-OUTPUT:START - Do not remove or modify this section -->

| OUTPUT |                              DESCRIPTION                              |
|--------|-----------------------------------------------------------------------|
|  tag   | The tag that was released, or empty when there was nothing to release |

<!-- AUTO-DOC-OUTPUT:END -->

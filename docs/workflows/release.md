# `.github/workflows/release.yml`

`workflow_call` tag + GitHub Release via
[`hugoh/cog-bump`](https://github.com/hugoh/cog-bump). With no `tag` input it
runs `cog bump` to compute and push the next tag, then cuts the Release; pass an
existing `tag` to skip the bump and just create the Release. `bump`
(`patch`/`minor`/`major`) forces the level instead of deriving it from the
commits — use it to cut a release from history that `cog bump --auto` considers
unreleasable (e.g. `ci:`/`chore:`-only).

`cog bump --auto` never goes from `0.x` to `1.0.0`. To release a major version
once, without changing the caller, put this on a line of its own in a commit
message, and keep it in the message of a squash merge:

```text
Release-Bump: major
```

`package-command` runs after the release is cut with `$TAG` (e.g. `v1.2.3`) and
`$VERSION` (without the leading `v`) exported and the repo's mise tools on
`PATH`; the files it produces (`package-artifacts` glob) get a build provenance
attestation and are uploaded to the Release. The command runs in a job with
read-only access.

With `package-command`, the Release is a draft until its files are uploaded, so
that it works with [immutable
releases](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases).
If packaging or publishing fails, the draft stays: re-run the failed jobs.

Check a download with:

```sh
gh attestation verify <file> --repo <owner>/<repo> \
  --signer-repo hugoh/gh-workflows
```

If creating the Release fails after the tag was pushed, re-run the failed jobs:
the re-run creates the missing Release for that tag, with GitHub's
auto-generated notes unless `notes` is set.

`major-tag: true` also force-moves the `vN` major tag — for Marketplace actions.

The `tag` output is the released tag, or empty when there was nothing to
release.

## Pre-releases

`version` releases exactly that version instead of a bump. With a suffix, such
as `5.0.0-rc.1`, it is a pre-release: it can be cut from any branch, is marked
as a pre-release on GitHub, and never moves the major tag. Renovate doesn't
offer pre-releases to repos on a stable version. Without a suffix, it must run
on the default branch. The next `auto` release after an `-rc.1` on the same
history is the stable version.

GitHub may refuse to let a workflow's token tag a commit whose
`.github/workflows` differs from the default branch. In that case push the tag
yourself, then pass it as `tag` in a run from the default branch.

Expose it, and `dry-run`, through the caller's `workflow_dispatch`:

```yaml
on:
  workflow_dispatch:
    inputs:
      version: { type: string, default: "" }
      dry_run: { type: boolean, default: false }
```

`dry-run` works out the version and builds the artifacts, but pushes no tag,
creates no Release and attests nothing.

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
|      dry-run      |  false   |      `false`      |                                                Work out the version and build the artifacts without pushing a tag, creating a release or attesting anything                                                |
|     major-tag     |  false   |      `false`      |                                                               Also force-move the vN major tag to the new release (for Marketplace actions)                                                                |
|       notes       |  false   |                   |                                                       Release notes body (default: cog changelog notes, falling back to GitHub auto-generated notes)                                                       |
| package-artifacts |  false   |                   |                                            Glob(s) of files produced by package-command to attach to the GitHub Release. Required when package-command is set.                                             |
|  package-command  |  false   |                   | Shell command that builds release artifacts, run after checkout with the repo's mise tools on PATH and with $TAG (e.g. v1.2.3) and $VERSION (the same without the leading v) exported. Skipped when empty. |
|      runs-on      |  false   | `"ubuntu-latest"` |                                                   Runner label for the job that runs package-command. Use macos-latest to package a native macOS binary.                                                   |
|        tag        |  false   |                   |                                                                        Existing tag to create a GitHub Release for; skips the bump                                                                         |
|      version      |  false   |                   |                      Release exactly this version, such as 5.0.0-rc.1, instead of a bump. A suffix makes it a pre-release, which may be cut from any branch. Ignored when tag is set.                      |

<!-- AUTO-DOC-INPUT:END -->

## Outputs

<!-- AUTO-DOC-OUTPUT:START - Do not remove or modify this section -->

| OUTPUT |                              DESCRIPTION                              |
|--------|-----------------------------------------------------------------------|
|  tag   | The tag that was released, or empty when there was nothing to release |

<!-- AUTO-DOC-OUTPUT:END -->

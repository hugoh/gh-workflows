# hk-check

Runs `hk check --profile ci --no-fail-fast` through
[`jdx/hk-action`](https://github.com/jdx/hk-action) — every check runs even
after one fails, so all failures surface in one pass. Findings from steps that
report diagnostics also appear as inline annotations and a job summary. Expects
`hk` (and the repo's tools) already on `PATH`; run [`setup`](../setup/) first.
The hk version is the one `mise.toml` pins: the action installs nothing.

`PINACT_GITHUB_TOKEN` defaults to the job's `github.token`, so pinact doesn't hit
the anonymous API rate limit. To use another token, set it in the step's `env`.

`files` is `all` (the default) to check every file, `changed` for the files that
differ from the base (the pull request's base, or the commit before a push), or
`none` to select nothing.

`changed` still checks every file when the change could affect the others:

- a mise config file that `mise config ls` reports, wherever it is (such as
  `.config/mise/conf.d/lint.toml`), or one that was deleted
- a mise lockfile, `hk.pkl`, `.config/hk.pkl` or a file in `.github/workflows/`
- there is no base commit, or mise can't list its config files

The log says which. The linters' own config files, such as `.typos.toml`, don't
count, so check every file on the default branch:

```yaml
- uses: hugoh/gh-workflows/hk-check@<pinned-sha>
  with:
    files: ${{ github.event_name == 'pull_request' && 'changed' || 'all' }}
```

Which files each step then sees is still down to its own `glob` in `hk.pkl`.

`extra-profile` enables one more hk profile besides `ci`, for steps that only
some runs need. A dependency audit is one: a new advisory should not fail a
change that touches no dependency. Give the step `profiles = List("audit")` in
`hk.pkl`, and enable it when a `changes` job says so:

```yaml
- uses: hugoh/gh-workflows/hk-check@<pinned-sha>
  with:
    extra-profile: ${{ needs.changes.outputs.deps == 'true' && 'audit' || '' }}
```

It takes a single name: hk reads `a,b` as one unknown profile and silently skips
the steps of both.

## Usage

```yaml
steps:
  - uses: hugoh/gh-workflows/setup@<pinned-sha>
  - run: npm ci && npm run build   # optional extra steps
  - uses: hugoh/gh-workflows/hk-check@<pinned-sha>
```

## Inputs

<!-- AUTO-DOC-INPUT:START - Do not remove or modify this section -->

|     INPUT     | REQUIRED | DEFAULT |                                                   DESCRIPTION                                                   |
|---------------|----------|---------|-----------------------------------------------------------------------------------------------------------------|
| extra-profile |  false   |         |        One hk profile to enable besides `ci`, for steps that only some runs need. Leave empty for none.         |
|     files     |  false   | `"all"` | Which files to check: `all`, `changed` (all of them if the lint tools or their configuration changed) or `none` |

<!-- AUTO-DOC-INPUT:END -->

## Outputs

<!-- AUTO-DOC-OUTPUT:START - Do not remove or modify this section -->
No outputs.
<!-- AUTO-DOC-OUTPUT:END -->

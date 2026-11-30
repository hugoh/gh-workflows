# trufflehog

Runs the [TruffleHog](https://github.com/trufflesecurity/trufflehog) OSS scan,
reporting only secrets the provider confirms are live (`--results=verified`).
A thin wrapper so the pinned `trufflesecurity/trufflehog` action SHA lives in
one place for the fleet instead of being copied into every repo's `ci.yml`.

Expects a checkout with enough history for the scan: run
[`setup`](../setup/) with `fetch-depth: "0"` first. Pair it with `!cancelled()`
so it still reports when an earlier step fails.

## Usage

```yaml
steps:
  - uses: hugoh/gh-workflows/setup@<pinned-sha>
    with:
      fetch-depth: "0"
  - uses: hugoh/gh-workflows/hk-check@<pinned-sha>
  - uses: hugoh/gh-workflows/trufflehog@<pinned-sha>
    if: ${{ !cancelled() }}
```

## Inputs

<!-- AUTO-DOC-INPUT:START - Do not remove or modify this section -->

|   INPUT    | REQUIRED |        DEFAULT         |                                 DESCRIPTION                                  |
|------------|----------|------------------------|------------------------------------------------------------------------------|
| extra-args |  false   | `"--results=verified"` | Extra arguments passed to trufflehog (default reports only verified secrets) |

<!-- AUTO-DOC-INPUT:END -->

## Outputs

<!-- AUTO-DOC-OUTPUT:START - Do not remove or modify this section -->
No outputs.
<!-- AUTO-DOC-OUTPUT:END -->

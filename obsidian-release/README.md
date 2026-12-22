# obsidian-release

Releases an Obsidian plugin from its default branch: works out the next version
with
[`hugoh/cog-bump`](https://github.com/hugoh/cog-bump), writes it to `manifest.json` and `package.json`,
then commits, tags and pushes it. The tag is unprefixed, as Obsidian requires.

Call it without `version` (full history checked out) to get the next one, and
with `version` to write it. Keep `push-token` in a job that runs no repository
code, using an app that may push to the default branch.

## Inputs

<!-- AUTO-DOC-INPUT:START - Do not remove or modify this section -->

|   INPUT    | REQUIRED | DEFAULT |                                    DESCRIPTION                                     |
|------------|----------|---------|------------------------------------------------------------------------------------|
| push-token |  false   |         |   Token to commit, tag and push the version with (empty = only write the files)    |
|  version   |  false   |         | Version to write to manifest.json and package.json (empty = work out the next one) |

<!-- AUTO-DOC-INPUT:END -->

## Outputs

<!-- AUTO-DOC-OUTPUT:START - Do not remove or modify this section -->

| OUTPUT  |                      DESCRIPTION                       |
|---------|--------------------------------------------------------|
| version | The version, or empty when there is nothing to release |

<!-- AUTO-DOC-OUTPUT:END -->

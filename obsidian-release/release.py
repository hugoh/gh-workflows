#!/usr/bin/env python3
"""Release an Obsidian plugin from its default branch.

With no VERSION, outputs the next version cocogitto derives from the commits
(empty when there is nothing to release). With VERSION, writes it to
manifest.json and package.json and, when PUSH_TOKEN is set, commits, tags and
pushes it.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

_VERSION = re.compile(r"\d+\.\d+\.\d+")
_FILES = ("manifest.json", "package.json")
_BOT = "obsidian-release[bot]"


def run(*cmd: str) -> str:
    return subprocess.run(cmd, check=True, text=True, stdout=subprocess.PIPE).stdout


def next_version() -> str:
    # cog proposes another bump when HEAD is itself the latest release
    if run("git", "tag", "--points-at", "HEAD").strip():
        return ""
    config = str(Path(__file__).with_name("cog.toml"))
    out = run("cog", "--config", config, "bump", "--auto", "--dry-run").strip()
    return out if _VERSION.fullmatch(out) else ""


def apply(version: str) -> None:
    if not _VERSION.fullmatch(version):
        raise ValueError(f"not a version: {version!r}")
    for name in _FILES:
        path = Path(name)
        text, count = re.subn(
            r'("version"\s*:\s*")[^"]*(")',
            rf"\g<1>{version}\g<2>",
            path.read_text(encoding="utf-8"),
            count=1,
        )
        if not count:
            raise ValueError(f"no version field in {name}")
        path.write_text(text, encoding="utf-8")


def push(version: str, token: str, repository: str, branch: str) -> None:
    run("git", "add", *_FILES)
    run(
        "git",
        "-c",
        f"user.name={_BOT}",
        "-c",
        f"user.email={_BOT}@users.noreply.github.com",
        "commit",
        "-m",
        f"chore(release): {version} [skip ci]",
    )
    run("git", "tag", version)
    # Atomic: if the branch moved, no tag is left behind and the next run releases.
    run(
        "git",
        "push",
        "--atomic",
        f"https://x-access-token:{token}@github.com/{repository}",
        f"HEAD:refs/heads/{branch}",
        f"refs/tags/{version}",
    )


def main() -> None:
    version = os.environ.get("VERSION", "")
    if not version:
        version = next_version()
        print(f"::notice title=obsidian-release::{version or 'nothing to release'}")
    else:
        apply(version)
        if token := os.environ.get("PUSH_TOKEN"):
            env = os.environ
            push(version, token, env["GITHUB_REPOSITORY"], env["GITHUB_REF_NAME"])
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as out:
        out.write(f"version={version}\n")


if __name__ == "__main__":
    main()

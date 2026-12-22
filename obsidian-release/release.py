#!/usr/bin/env python3
"""Write VERSION to manifest.json and package.json and, when PUSH_TOKEN is set,
commit, tag and push it.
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


def summarize(version: str) -> None:
    env = os.environ
    url = (
        f"{env['GITHUB_SERVER_URL']}/{env['GITHUB_REPOSITORY']}/releases/tag/{version}"
    )
    line = (
        f"## ✅ obsidian-release: tagged [{version}]({url}) on {env['GITHUB_REF_NAME']}"
    )
    with Path(env["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as summary:
        print(line, file=summary)


def main() -> None:
    env = os.environ
    version = env["VERSION"]
    apply(version)
    if token := env.get("PUSH_TOKEN"):
        push(version, token, env["GITHUB_REPOSITORY"], env["GITHUB_REF_NAME"])
        summarize(version)


if __name__ == "__main__":
    main()
